"""Build a source-preserving, offline F1 atlas from the pinned F1DB CSV release.

Python 3.10+, standard library only. No external service is contacted when the
verified archive is already cached, unless --assets is explicitly requested.
"""
from __future__ import annotations

import argparse
import csv
import gzip
import hashlib
import io
import json
import shutil
import sqlite3
import time
import urllib.request
import zipfile
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal
from pathlib import Path

from release_config import RELEASE, VERSION, CUTOFF, VERIFIED_AT, SHA256, SOURCE, LATEST_EVENT
DOWNLOAD = f"https://github.com/f1db/f1db/releases/download/v{VERSION}/f1db-csv.zip"
LICENSE = "CC BY 4.0"
STATUS = "F1DB 导入；未经逐条人工及官方档案全面复核"


def integer(value):
    return int(value) if value not in (None, "") else None


def number(value):
    if value in (None, ""):
        return 0
    value = Decimal(str(value))
    return int(value) if value == value.to_integral() else float(value)


def total(values):
    return number(sum((Decimal(str(v or 0)) for v in values), Decimal(0)))


def truth(value):
    return value == "true"


def write_json(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def read_tables(archive):
    with zipfile.ZipFile(archive) as package:
        result = {}
        headers = {}
        for name in sorted(package.namelist()):
            if not name.endswith(".csv"):
                continue
            with package.open(name) as handle:
                reader = csv.DictReader(io.TextIOWrapper(handle, encoding="utf-8-sig", newline=""))
                key = Path(name).stem.removeprefix("f1db-")
                headers[key] = reader.fieldnames
                result[key] = list(reader)
    return result, headers


def download_file(url, target):
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_suffix(target.suffix + ".part")
    request = urllib.request.Request(url, headers={"User-Agent": "GrandPrixAtlas/1.0 (source-preserving historical archive)"})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(request, timeout=90) as response, temporary.open("wb") as handle:
                shutil.copyfileobj(response, handle)
            temporary.replace(target)
            return
        except OSError:
            if attempt == 2:
                raise
            time.sleep(attempt + 1)


def verify_archive(path):
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    if actual != SHA256:
        raise ValueError(f"F1DB archive SHA-256 mismatch: expected {SHA256}, got {actual}")
    with zipfile.ZipFile(path) as package:
        bad = package.testzip()
        if bad:
            raise ValueError(f"Corrupt CSV member: {bad}")
    return actual


def group(rows, key):
    result = defaultdict(list)
    for row in rows:
        result[row[key]].append(row)
    return result


def standings(rows, identity):
    return [{identity: r[identity], "points": number(r["points"]), "pointsText": r["points"],
             "position": integer(r["positionNumber"]), "positionText": r["positionText"],
             "championshipWon": truth(r["championshipWon"]),
             **({"engineManufacturerId": r["engineManufacturerId"]} if "engineManufacturerId" in r else {})}
            for r in rows]


def race_summary(race):
    return {key: race.get(key) for key in ("id", "year", "round", "name", "date", "circuitId", "layoutId", "winnerIds", "constructorId", "engineManufacturerId", "isIndianapolis")}


def csv_text(rows):
    if not rows:
        return ""
    fields = list(dict.fromkeys(key for row in rows for key in row))
    handle = io.StringIO(newline="")
    writer = csv.DictWriter(handle, fields, lineterminator="\n")
    writer.writeheader()
    for row in rows:
        writer.writerow({key: json.dumps(v, ensure_ascii=False) if isinstance(v, (list, dict)) else v for key, v in row.items()})
    return handle.getvalue()


def pack_csv(path, datasets, notes):
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as package:
        for name, value in sorted(datasets.items()):
            info = zipfile.ZipInfo(name + ".csv", (2026, 10, 16, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            package.writestr(info, "\ufeff" + csv_text(value))
        package.writestr("README.txt", notes)


def save_sqlite(path, tables, headers, ledger, year_team, manifest):
    temporary = path.with_suffix(".sqlite.part")
    if temporary.exists():
        temporary.unlink()
    connection = sqlite3.connect(temporary)
    try:
        for key, rows in tables.items():
            table = "raw_" + key.replace("-", "_")
            columns = headers[key]
            quoted = ",".join('"' + column + '" TEXT' for column in columns)
            connection.execute(f'CREATE TABLE "{table}" (_source_row INTEGER PRIMARY KEY,{quoted})')
            placeholders = ",".join("?" for _ in range(len(columns) + 1))
            connection.executemany(f'INSERT INTO "{table}" VALUES ({placeholders})',
                                   [(index, *[row.get(c, "") for c in columns]) for index, row in enumerate(rows, 1)])
            for field in ("raceId", "driverId", "constructorId", "year"):
                if field in columns:
                    connection.execute(f'CREATE INDEX "{table}_{field}" ON "{table}" ("{field}")')
        connection.execute("CREATE TABLE source_manifest (key TEXT PRIMARY KEY, value TEXT NOT NULL)")
        connection.executemany("INSERT INTO source_manifest VALUES (?,?)", [(key, json.dumps(value, ensure_ascii=False)) for key, value in manifest.items()])
        connection.execute("CREATE TABLE points_ledger (year INTEGER, race_id INTEGER, session TEXT, driver_id TEXT, constructor_id TEXT, engine_manufacturer_id TEXT, points_text TEXT, source_file TEXT, source_row INTEGER)")
        connection.executemany("INSERT INTO points_ledger VALUES (?,?,?,?,?,?,?,?,?)", [
            (r["year"], r["raceId"], r["session"], r["driverId"], r["constructorId"], r["engineManufacturerId"], r["pointsText"], r["sourceFile"], r["sourceRow"]) for r in ledger])
        connection.execute("CREATE INDEX ledger_driver ON points_ledger(driver_id, year)")
        connection.execute("CREATE INDEX ledger_constructor ON points_ledger(constructor_id, year)")
        connection.execute("CREATE TABLE driver_year_team_points (year INTEGER, driver_id TEXT, constructor_id TEXT, points_text TEXT, race_count INTEGER, PRIMARY KEY(year,driver_id,constructor_id))")
        connection.executemany("INSERT INTO driver_year_team_points VALUES (?,?,?,?,?)", [
            (r["year"],r["driverId"],r["constructorId"],str(r["points"]),r["races"]) for r in year_team])
        connection.execute("CREATE VIEW completed_races AS SELECT * FROM raw_races WHERE id IN (SELECT DISTINCT race_id FROM points_ledger WHERE session='race')")
        connection.commit()
        check = connection.execute("PRAGMA integrity_check").fetchone()[0]
        if check != "ok":
            raise ValueError(f"SQLite integrity check failed: {check}")
    finally:
        connection.close()
    temporary.replace(path)


def fetch_assets(root, layouts):
    def fetch(row):
        target = root / "public" / "circuits" / (row["id"] + ".svg")
        url = f'https://raw.githubusercontent.com/f1db/f1db/v{VERSION}/src/assets/circuits/white/{row["id"]}.svg'
        try:
            if not target.exists():
                download_file(url, target)
            content = target.read_text(encoding="utf-8")
            if "<svg" not in content:
                raise ValueError("not an SVG")
            return {"layoutId": row["id"], "url": url, "sha256": hashlib.sha256(target.read_bytes()).hexdigest(), "license": LICENSE}
        except Exception as error:
            return {"layoutId": row["id"], "url": url, "error": str(error)}
    with ThreadPoolExecutor(max_workers=6) as executor:
        return list(executor.map(fetch, layouts))


def build(root, assets=False):
    upstream = root / "research" / "upstream"
    archive = upstream / f"f1db-v{VERSION}-csv.zip"
    if not archive.exists():
        download_file(DOWNLOAD, archive)
    verify_archive(archive)
    tables, headers = read_tables(archive)
    output = root / "public" / "data"
    downloads = root / "public" / "downloads"
    output.mkdir(parents=True, exist_ok=True)
    downloads.mkdir(parents=True, exist_ok=True)
    raw_races = {int(r["id"]): r for r in tables["races"]}
    result_race_ids = {int(r["raceId"]) for r in tables["races-race-results"]}
    race_ids = {identifier for identifier in result_race_ids if raw_races[identifier]["date"] <= CUTOFF}
    countries = {r["id"]: r for r in tables["countries"]}
    entrants = {r["id"]: r["name"] for r in tables["entrants"]}
    grand_prix = {r["id"]: r for r in tables["grands-prix"]}
    entrant_map = defaultdict(set)
    participant_years = defaultdict(set)
    for row in tables["seasons-entrants-drivers"]:
        if int(row["year"]) > 2026:
            continue
        participant_years[row["driverId"]].add(int(row["year"]))
        for rnd in row["rounds"].split(";"):
            if rnd:
                entrant_map[(int(row["year"]),int(rnd),row["driverId"],row["constructorId"],row["engineManufacturerId"])].add(row["entrantId"])
    result_groups = {}
    ledger = []
    for session, key in (("race", "races-race-results"), ("sprint", "races-sprint-race-results")):
        result_groups[session] = defaultdict(list)
        for index, row in enumerate(tables[key], 1):
            race_id = int(row["raceId"])
            if race_id not in race_ids:
                continue
            team_entrants = sorted(entrant_map[(int(row["year"]),int(row["round"]),row["driverId"],row["constructorId"],row["engineManufacturerId"])])
            normalized = {
                "driverId": row["driverId"], "driverNumber": row["driverNumber"], "constructorId": row["constructorId"],
                "engineManufacturerId": row["engineManufacturerId"], "tyreManufacturerId": row["tyreManufacturerId"],
                "entrant": " / ".join(entrants[x] for x in team_entrants) or None, "entrantIds": team_entrants,
                "entrantResolution": "season-round mapping" if len(team_entrants)==1 else "ambiguous" if team_entrants else "not available",
                "position": integer(row["positionNumber"]), "positionText": row["positionText"],
                "grid": integer(row["gridPositionNumber"]), "gridText": row["gridPositionText"], "laps": integer(row["laps"]),
                "status": row["reasonRetired"] or ("Finished" if row["positionNumber"] else row["positionText"]),
                "points": number(row["points"]), "pointsText": row["points"], "sharedCar": truth(row["sharedCar"]),
                "time": row["time"] or None, "gap": row["gap"] or None, "fastestLap": truth(row["fastestLap"]),
                "sourceFile": "f1db-"+key+".csv", "sourceRow": index,
            }
            result_groups[session][race_id].append(normalized)
            ledger.append({"year":int(row["year"]), "raceId":race_id, "session":session, **normalized})
    # F1DB flags the additional shared-driver row, not necessarily the original
    # driver. Preserve sharedCar verbatim and expose an explicit derived group.
    shared_flags={}
    for session,race_groups in result_groups.items():
        for result_rows in race_groups.values():
            car_groups=defaultdict(list)
            for result in result_rows:
                car_groups[(result["constructorId"],result["driverNumber"])].append(result)
            for car_rows in car_groups.values():
                is_shared=any(r["sharedCar"] for r in car_rows)
                drivers_sharing=list(dict.fromkeys(r["driverId"] for r in car_rows))
                for result in car_rows:
                    result["sharedDrive"]=is_shared
                    result["sharedDriverIds"]=drivers_sharing if is_shared else []
                    shared_flags[(session,result["sourceRow"])]=(is_shared,result["sharedDriverIds"])
    for result in ledger:
        result["sharedDrive"],result["sharedDriverIds"]=shared_flags[(result["session"],result["sourceRow"])]
    pit_groups = defaultdict(list)
    for index, row in enumerate(tables["races-pit-stops"], 1):
        if int(row["raceId"]) in race_ids:
            pit_groups[int(row["raceId"])].append({"driverId":row["driverId"], "constructorId":row["constructorId"],
                "lap":integer(row["lap"]), "stop":integer(row["stop"]),
                "duration":float(Decimal(row["timeMillis"])/1000) if row["timeMillis"] else None,
                "durationText":row["time"], "stationary":None, "kind":"source-unspecified",
                "sourceFile":"f1db-races-pit-stops.csv", "sourceRow":index})
    # Detailed weekend tables are explicitly enabled per release; retain each CSV row's provenance.
    from release_config import RELEASE
    weekend_groups=defaultdict(dict)
    for session,key in [("qualifyingResults","races-qualifying-results"),("fastestLapResults","races-fastest-laps"),
                        *[(f"practice{i}Results",f"races-free-practice-{i}-results") for i in (1,2,3)]]:
        for source_row,row in enumerate(tables[key],1):
            rid=int(row["raceId"])
            if rid not in race_ids or rid not in RELEASE["weekendDetailRaceIds"]:continue
            normalized={field:row.get(field) or None for field in ("driverId","driverNumber","constructorId","engineManufacturerId","positionText","time","gap","q1","q2","q3")}
            normalized.update({"position":integer(row["positionNumber"]),"laps":integer(row.get("laps","")),"lap":integer(row.get("lap","")),
                               "sourceFile":"f1db-"+key+".csv","sourceRow":source_row})
            weekend_groups[rid].setdefault(session,[]).append(normalized)
    all_races=[]
    for race_id in sorted(race_ids):
        row=raw_races[race_id]
        results=result_groups["race"][race_id]
        winners=[r for r in results if r["position"]==1]
        all_races.append({"id":race_id,"year":int(row["year"]),"round":int(row["round"]),
            "name":grand_prix[row["grandPrixId"]]["fullName"],"officialName":row["officialName"],"date":row["date"],
            "time":row["time"] or None,"timeBasis":"upstream field; timezone not independently verified",
            "circuitId":row["circuitId"],"layoutId":row["circuitLayoutId"],"length":number(row["courseLength"]),
            "laps":integer(row["laps"]),"winnerIds":list(dict.fromkeys(r["driverId"] for r in winners)),
            "constructorId":winners[0]["constructorId"] if winners else None,
            "engineManufacturerId":winners[0]["engineManufacturerId"] if winners else None,
            "isIndianapolis":row["grandPrixId"]=="indianapolis", "competition":"world-championship",
            "results":results,"sprintResults":result_groups["sprint"].get(race_id,[]),"pitStops":pit_groups.get(race_id,[]),
            **weekend_groups.get(race_id,{}),"verificationStatus":STATUS})
    race_map={r["id"]:r for r in all_races}
    season_races=group(all_races,"year")
    driver_stands=group(tables["seasons-driver-standings"],"year")
    constructor_stands=group(tables["seasons-constructor-standings"],"year")
    round_drivers=group(tables["races-driver-standings"],"raceId")
    round_constructors=group(tables["races-constructor-standings"],"raceId")
    seasons=[]
    for year,races in sorted(season_races.items()):
        ds=standings(driver_stands[str(year)],"driverId")
        cs=standings(constructor_stands[str(year)],"constructorId")
        champion=next((r["driverId"] for r in ds if r["championshipWon"]),None)
        constructor_champion=next((r["constructorId"] for r in cs if r["championshipWon"]),None)
        summary={"year":year,"races":len(races),"championId":champion,"constructorChampionId":constructor_champion,
                 "leaderId":ds[0]["driverId"] if ds else None,"constructorLeaderId":cs[0]["constructorId"] if cs else None,
                 "driverStandings":ds,"constructorStandings":cs,"status":"in-progress" if year==2026 and LATEST_EVENT["round"]<23 else "complete"}
        seasons.append(summary)
        write_json(output/"seasons"/f"{year}.json",{**summary,"races":races,"roundStandings":[
            {"raceId":r["id"],"round":r["round"],"driverStandings":standings(round_drivers[str(r["id"])],"driverId"),
             "constructorStandings":standings(round_constructors[str(r["id"])],"constructorId")} for r in races]})
    by_driver=group(ledger,"driverId")
    by_constructor=group(ledger,"constructorId")
    year_team_groups=defaultdict(list)
    for row in ledger:
        year_team_groups[(row["year"],row["driverId"],row["constructorId"])].append(row)
    year_team=[{"year":year,"driverId":driver,"constructorId":team,"points":total(r["pointsText"] for r in rows),
                "races":len({r["raceId"] for r in rows if r["session"]=="race"}),
                "sprintPoints":total(r["pointsText"] for r in rows if r["session"]=="sprint")} for (year,driver,team),rows in sorted(year_team_groups.items())]
    year_team_driver=group(year_team,"driverId")
    year_team_constructor=group(year_team,"constructorId")
    family=group(tables["drivers-family-relationships"],"parentDriverId")
    drivers=[]
    def flattened_result(row):
        race=race_map[row["raceId"]]
        return {"year":row["year"],"raceId":row["raceId"],"raceName":race["name"],"date":race["date"],"circuitId":race["circuitId"],**row}
    for row in tables["drivers"]:
        records=by_driver[row["id"]]
        race_records=[r for r in records if r["session"]=="race"]
        years=sorted({r["year"] for r in race_records})
        dates=sorted(race_map[r["raceId"]]["date"] for r in race_records)
        summary={"id":row["id"],"name":row["name"],"nationality":countries[row["nationalityCountryId"]]["demonym"],
            "countryId":row["nationalityCountryId"],"dateOfBirth":row["dateOfBirth"] or None,"dateOfDeath":row["dateOfDeath"] or None,
            "placeOfBirth":row["placeOfBirth"],"years":years,"participationYears":sorted(participant_years[row["id"]]),
            "starts":integer(row["totalRaceStarts"]) or 0,"entries":integer(row["totalRaceEntries"]) or 0,
            "wins":integer(row["totalRaceWins"]) or 0,"podiums":integer(row["totalPodiums"]) or 0,
            "points":number(row["totalPoints"]),"championshipPoints":number(row["totalChampionshipPoints"]),
            "championships":integer(row["totalChampionshipWins"]) or 0,"firstDate":dates[0] if dates else None,"lastDate":dates[-1] if dates else None,
            "activeSeasons":len(years),"pointsBasis":"upstream career total; raw historical points, includes sprint"}
        drivers.append(summary)
        segments=[]
        for r in sorted(race_records,key=lambda x:(x["raceId"],x["sourceRow"])):
            date=race_map[r["raceId"]]["date"]
            if not segments or segments[-1]["constructorId"]!=r["constructorId"]:
                segments.append({"constructorId":r["constructorId"],"from":date,"to":date,"years":[],"raceIds":set(),"pointRows":[]})
            segment=segments[-1]
            segment["to"]=date
            segment["years"].append(r["year"])
            segment["raceIds"].add(r["raceId"])
            segment["pointRows"].append(r["pointsText"])
        for r in records:
            if r["session"]=="sprint":
                match=next((s for s in segments if s["constructorId"]==r["constructorId"] and r["raceId"] in s["raceIds"]),None)
                if match:
                    match["pointRows"].append(r["pointsText"])
        stints=[{"constructorId":s["constructorId"],"from":s["from"],"to":s["to"],"years":sorted(set(s["years"])),
                 "points":total(s["pointRows"]),"races":len(s["raceIds"]),"basis":"observed race entries; not employment contract dates"} for s in segments]
        champions=[s["year"] for s in seasons if s["championId"]==row["id"]]
        write_json(output/"drivers"/(row["id"]+".json"),{**summary,"results":[flattened_result(r) for r in records],"stints":stints,
            "yearTeamPoints":year_team_driver[row["id"]],"championYears":champions,"familyRelationships":family[row["id"]],"verificationStatus":STATUS})
    chronology=group(tables["constructors-chronology"],"parentConstructorId")
    constructor_seasons=group(tables["seasons-constructors"],"constructorId")
    constructors=[]
    for row in tables["constructors"]:
        records=by_constructor[row["id"]]
        observed=[r for r in records if r["session"]=="race"]
        years=sorted({r["year"] for r in observed})
        source_years=constructor_seasons[row["id"]]
        summary={"id":row["id"],"name":row["name"],"countryId":row["countryId"],"years":years,
            "starts":sum(int(r["totalRaceStarts"]) for r in source_years if int(r["year"])<=2026),
            "wins":integer(row["totalRaceWins"]) or 0,"points":number(row["totalPoints"]),"championships":integer(row["totalChampionshipWins"]) or 0,
            "pointsBasis":"upstream constructor total; not sum of driver career totals"}
        constructors.append(summary)
        write_json(output/"constructors"/(row["id"]+".json"),{**summary,"results":[flattened_result(r) for r in records],
            "driverContributions":year_team_constructor[row["id"]],"yearTeamPoints":[{"year":int(r["year"]),"points":number(r["totalPoints"]),"wins":int(r["totalRaceWins"]),"starts":int(r["totalRaceStarts"])} for r in source_years],
            "chronology":chronology[row["id"]],"chronologyNote":"F1DB source associations; branding, legal identity and ownership must be researched separately.","verificationStatus":STATUS})
    layouts_by_circuit=group(tables["circuits-layouts"],"circuitId")
    asset_manifest_path=upstream/"circuit-assets-manifest.json"
    asset_rows=json.loads(asset_manifest_path.read_text(encoding="utf-8")) if asset_manifest_path.exists() else []
    if assets:
        observed_layouts={r["layoutId"] for r in all_races}
        asset_rows=fetch_assets(root,[r for r in tables["circuits-layouts"] if r["id"] in observed_layouts])
        write_json(asset_manifest_path,asset_rows)
    if asset_rows:
        write_json(downloads/"circuit-assets-manifest.json",asset_rows)
    circuits=[]
    for row in tables["circuits"]:
        races=[r for r in all_races if r["circuitId"]==row["id"]]
        years=sorted({r["year"] for r in races})
        dates=sorted(r["date"] for r in races)
        layouts=[]
        for layout in layouts_by_circuit[row["id"]]:
            matching=[r for r in races if r["layoutId"]==layout["id"]]
            item={"id":layout["id"],"length":number(layout["length"]),"turns":integer(layout["turns"]),"effective":truth(layout["effective"]),"years":sorted({r["year"] for r in matching})}
            if (root/"public"/"circuits"/(layout["id"]+".svg")).exists():
                item["svgUrl"]="/circuits/"+layout["id"]+".svg"
            layouts.append(item)
        summary={"id":row["id"],"name":row["name"],"fullName":row["fullName"],"country":countries[row["countryId"]]["name"],"countryId":row["countryId"],
            "locality":row["placeName"],"years":years,"races":len(races),"firstDate":dates[0] if dates else None,"lastDate":dates[-1] if dates else None,
            "layouts":layouts,"latitude":float(row["latitude"]),"longitude":float(row["longitude"]),"type":row["type"]}
        current=next((r for r in reversed(layouts) if r.get("svgUrl") and r["years"]),None)
        if current:
            summary["svgUrl"]=current["svgUrl"]
        circuits.append(summary)
        write_json(output/"circuits"/(row["id"]+".json"),{**summary,"races":[race_summary(r) for r in races],"verificationStatus":STATUS})
    coverage={"status":"structured-source-import", "scope":f"1950–{LATEST_EVENT['year']} {LATEST_EVENT['shortNameZh']}世界锦标赛（含 1950–1960 Indy 500）；非锦标赛与前史另列研究目录。",
        "cutoff":CUTOFF,"includedYears":[1950,2026],"completeOfficialAudit":False,
        "racesWithResults":len(all_races),"raceResultRows":len([r for r in ledger if r["session"]=="race"]),
        "sprintResultRows":len([r for r in ledger if r["session"]=="sprint"]),"pitStopRows":sum(len(v) for v in pit_groups.values()),
        "pitStopFirstYear":min(int(r["year"]) for r in tables["races-pit-stops"]),
        "pitStopTimeDefinition":"F1DB time 字段未在本次导入核实为静止或维修区总用时；禁止当作纯换胎时间比较。",
        "historicalPointsPrecision":"保留来源 pointsText；源数据含 0.01 精度的小数，未将显示四舍五入值伪造为精确分数。",
        "excludedFutureCalendarEntries":len(raw_races)-len(all_races),
        "yearly":[{"year":y,"races":len(rs),"withRaceResults":sum(bool(r["results"]) for r in rs),"withPitStops":sum(bool(r["pitStops"]) for r in rs),"sprints":sum(bool(r["sprintResults"]) for r in rs),"wccExists":y>=1958} for y,rs in sorted(season_races.items())],
        "gaps":["前史、非锦标赛、地方 F1 未包含于此 F1DB 主数据集，需使用独立目录与覆盖审计。","每年注资、完整员工/策略/换胎组名册与家庭经济背景未由结构化底库覆盖。","未进行逐场 FIA 原始文件全面复核；所有导入数据均标明来源核验状态。",f"1950–1957 没有 WCC；2026 为截至{LATEST_EVENT['shortNameZh']}的积分榜；已确认的冠军与未决冠军分别标注。","跨年代原始积分不宜直接作为车手能力比较；逐队车手积分不保证等于当年 WCC。"]}
    counts={"seasons":len(seasons),"races":len(all_races),"drivers":len(drivers),"raceDrivers":sum(bool(r["years"]) for r in drivers),"constructors":len(constructors),"raceConstructors":sum(bool(r["years"]) for r in constructors),"circuits":sum(bool(r["years"]) for r in circuits),"layouts":len({r["layoutId"] for r in all_races})}
    manifest={"version":VERSION,"cutoff":CUTOFF,"verifiedAt":VERIFIED_AT,"source":SOURCE,"downloadUrl":DOWNLOAD,"license":LICENSE,"latestEvent":LATEST_EVENT,"historicalAuditBaseline":RELEASE['historicalAuditBaseline'],
        "licenseUrl":"https://creativecommons.org/licenses/by/4.0/","attribution":"F1DB by Marcel Overdijk and contributors; circuit SVG assets by Jules Roy. Adapted by Grand Prix Atlas.",
        "sha256":SHA256,"verificationStatus":STATUS,"counts":counts,"coverage":coverage,
        "circuitAssets":{"downloaded":sum("sha256" in r for r in asset_rows),"failures":sum("error" in r for r in asset_rows),"manifestUrl":"/downloads/circuit-assets-manifest.json","sourceTag":"v"+VERSION},
        "builtAt":datetime.now(timezone.utc).isoformat(),"rawTables":{key:len(value) for key,value in tables.items()}}
    write_json(output/"index.json",{"meta":manifest,"seasons":seasons,"drivers":drivers,"constructors":constructors,"circuits":[c for c in circuits if c["years"]]})
    write_json(output/"coverage.json",coverage)
    write_json(upstream/"manifest.json",manifest)
    dictionary={"version":VERSION,"source":SOURCE,"license":LICENSE,"verificationStatus":STATUS,
        "conventions":{"date":"YYYY-MM-DD; race date retained from F1DB; do not convert to Beijing date.","points":"Number for charts; pointsText retains original decimal spelling and blank values. Blank points become 0 only for aggregation.",
            "seasons":"Distinct observed race-entry years, not elapsed inclusive career span.","stints":"Consecutive observed constructor affiliations; event appearance bounds, not employment dates.",
            "constructors":"Constructor ids kept separate from entrants, engines and company lineage.","standings":"Official-style source standings; never reconstructed by naively summing race points.",
            "championId":"Only source championshipWon=true; null if not clinched or championship does not exist.",
            "pitStops.duration":"Source timeMillis / 1000; duration definition unverified. stationary is null.",
            "sharedCar":"Verbatim F1DB boolean, typically marks the additional driver's row. sharedDrive/sharedDriverIds derive all rows sharing the same constructor and car number. Keep every result row; a race may have several winners.",
            "sourceRow":"1-based CSV data row number, excluding header; sourceFile identifies original archive member.",
            "rawSqlite":"47 source CSV tables imported losslessly as TEXT; _source_row preserves data order. Future calendar rows remain in raw tables; completed_races view is the atlas scope."},
        "files":{"index.json":"Navigation summaries, season standings, entity ids and provenance.","seasons/{year}.json":"All race classifications, sprint results, source pit stops and round standings.","drivers/{id}.json":"Career summary, all observed result rows, per-team/year points and affiliation segments.","constructors/{id}.json":"Constructor summary, race results, driver contributions and upstream chronology.","circuits/{id}.json":"Distinct hosting seasons, race dates, layout versions and optional SVGs."},
        "rawTables":[{"table":"raw_"+key.replace("-","_"),"sourceFile":"f1db-"+key+".csv","rowCount":len(tables[key]),"columns":[{"name":column,"storageType":"TEXT","missing":"empty string retained"} for column in headers[key]]} for key in tables]}
    write_json(output/"dictionary.json",dictionary)
    for filename,value in (("source-manifest.json",manifest),("data-dictionary.json",dictionary),("coverage.json",coverage)):
        write_json(downloads/filename,value)
    notes=f"Grand Prix Atlas | F1DB v{VERSION} | cutoff {CUTOFF}\nSource: {SOURCE}\nLicense: CC BY 4.0 https://creativecommons.org/licenses/by/4.0/\nAttribution: {manifest['attribution']}\nStatus: {STATUS}\nPoints retain period scoring systems; standings and raw earned points are different concepts.\nPit-stop duration definition is unverified, never label it pure tyre-change time.\nNon-championship/prehistory coverage is a separate research register.\nRaw archive SHA256: {SHA256}\n"
    pack_csv(downloads/"grand-prix-atlas-csv.zip",{"races":[race_summary(r) for r in all_races],"race-results":[flattened_result(r) for r in ledger],"driver-year-team-points":year_team,"drivers":drivers,"constructors":constructors,"circuits":circuits,
        "driver-standings":[{"year":s["year"],**r} for s in seasons for r in s["driverStandings"]],"constructor-standings":[{"year":s["year"],**r} for s in seasons for r in s["constructorStandings"]]},notes)
    shutil.copyfile(archive,downloads/archive.name)
    (downloads/"ATTRIBUTION.txt").write_text(notes,encoding="utf-8")
    db=root/"research"/"archive.sqlite"
    save_sqlite(db,tables,headers,ledger,year_team,manifest)
    with db.open("rb") as source,gzip.open(downloads/"archive.sqlite.gz","wb",compresslevel=9) as destination:
        shutil.copyfileobj(source,destination)
    print(json.dumps({"version":VERSION,"counts":counts,"pitStopRows":coverage["pitStopRows"],"sqlite":str(db),"assetsDownloaded":sum("sha256" in a for a in asset_rows),"assetFailures":sum("error" in a for a in asset_rows)},ensure_ascii=False))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root",type=Path,default=Path(__file__).resolve().parents[1])
    parser.add_argument("--assets",action="store_true",help="Fetch SVGs for every observed layout from the pinned source tag.")
    arguments=parser.parse_args()
    build(arguments.root.resolve(),arguments.assets)

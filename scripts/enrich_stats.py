"""Enrich existing atlas slices without rebuilding or discarding other metadata.

Statistics use only completed championship races present in the public atlas,
bounded by the pinned release's the pinned result cutoff. Pole attribution uses
F1DB's historical polePosition flag, independently of qualifying/grid P1.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import zipfile
from collections import Counter,defaultdict
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
DATA=ROOT/"public/data"
from release_config import VERSION, SHA256 as EXPECTED_SHA256, CUTOFF, SOURCE
POLE_2021_SOURCE="https://www.formula1.com/en/results/2021/awards/pole-positions"
BAHRAIN_RECORD_SOURCE="https://www.formula1.com/en/information/bahrain-international-circuit.2CaIdaOTCgQ3Yfnb37NmSS"


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def save(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,separators=(",",":")),encoding="utf-8")


def read_source():
    path=ROOT/"research/upstream"/f"f1db-v{VERSION}-csv.zip"
    if hashlib.sha256(path.read_bytes()).hexdigest()!=EXPECTED_SHA256:
        raise ValueError("Pinned F1DB CSV checksum mismatch")
    required=("races","races-race-results","races-sprint-race-results","races-starting-grid-positions","races-qualifying-results","races-fastest-laps")
    with zipfile.ZipFile(path) as package:
        tables={}
        for key in required:
            with package.open("f1db-"+key+".csv") as file:
                tables[key]=list(csv.DictReader(io.TextIOWrapper(file,encoding="utf-8-sig")))
    return tables


def by_race(rows):
    groups=defaultdict(list)
    for row in rows:groups[int(row["raceId"])].append(row)
    return groups


def unique(values):
    return list(dict.fromkeys(values))


def enrichment_fields(circuit,races,source_races,fastest_laps,driver_names):
    """Return explicit per-layout records; never compare layouts for one record."""
    if not races:
        return {"lengthKm":None,"raceLapRecord":None,"mostWinsDriverIds":[],"mostWins":0,"winsByDriver":[],"allLayoutRecords":[]}
    latest=max(races,key=lambda row:(row["year"],row["round"],row["id"]))
    current_layout=latest.get("layoutId") or source_races[latest["id"]]["circuitLayoutId"]
    layout_groups=defaultdict(list)
    win_counts=Counter()
    for race in races:
        layout_groups[race.get("layoutId") or source_races[race["id"]]["circuitLayoutId"]].append(race)
        for driver in unique(race.get("winnerIds",[])):win_counts[driver]+=1
    layout_records=[]
    for layout_id,matching_races in layout_groups.items():
        candidates=[]
        exclusions=[]
        for race in matching_races:
            # F1DB's layout identifier merges the original 2004 Bahrain
            # geometry into bahrain-1. The official current-layout record
            # explicitly begins with the revised 2005 configuration.
            if circuit["id"]=="bahrain" and layout_id=="bahrain-1" and race["year"]==2004:
                exclusions.append({"raceId":race["id"],"reason":"Original 2004 geometry is not compatible with the post-2004 current lap-record configuration; source layoutId does not distinguish it.","source":BAHRAIN_RECORD_SOURCE})
                continue
            for lap in fastest_laps[race["id"]]:
                if lap["timeMillis"] and int(lap["timeMillis"])>0:
                    candidates.append((int(lap["timeMillis"]),race,lap))
        record=None
        if candidates:
            candidates.sort(key=lambda item:(item[0],item[1]["id"],item[2]["driverId"]))
            minimum,race,lap=candidates[0]
            tied=[item for item in candidates if item[0]==minimum]
            record={"time":lap["time"],"timeMillis":minimum,"driverId":lap["driverId"],"date":race["date"],"raceId":race["id"],
                "layoutId":layout_id,"scope":"race","competition":"world-championship",
                "equalTimeDriverIds":unique(item[2]["driverId"] for item in tied),
                "sourceFile":"f1db-races-fastest-laps.csv","source":SOURCE,
                "verificationStatus":"Derived from pinned F1DB race timing; not an independently exhaustive circuit authority record"}
        final=max(matching_races,key=lambda race:race["id"])
        layout_records.append({"layoutId":layout_id,"lengthKm":float(source_races[final["id"]]["courseLength"]),
            "years":sorted({race["year"] for race in matching_races}),"record":record,"recordExclusions":exclusions})
    layout_records.sort(key=lambda row:row["years"][0])
    latest_record=next(row["record"] for row in layout_records if row["layoutId"]==current_layout)
    wins_by_driver=[{"driverId":driver,"wins":count} for driver,count in sorted(win_counts.items(),key=lambda pair:(-pair[1],driver_names.get(pair[0],pair[0]),pair[0]))]
    maximum=wins_by_driver[0]["wins"] if wins_by_driver else 0
    return {"lengthKm":float(source_races[latest["id"]]["courseLength"]),"currentLayoutId":current_layout,
        "raceLapRecord":latest_record,"mostWinsDriverIds":[row["driverId"] for row in wins_by_driver if row["wins"]==maximum],
        "mostWins":maximum,"winsByDriver":wins_by_driver,"allLayoutRecords":layout_records,
        "recordExclusions":next(row["recordExclusions"] for row in layout_records if row["layoutId"]==current_layout),
        "statisticsScope":{"record":"Minimum positive race timeMillis for the latest actually used layoutId only, with explicitly documented historical compatibility exclusions; qualifying, sprint and other layouts excluded.",
            "wins":"World Championship race wins at this venue through the cutoff; each shared winning driver receives one win, sprints excluded.",
            "indianapolisNote":"1950–1960 Indianapolis 500 rounds are included in championship venue statistics despite American technical rules. Oval and road-course lap records are separated by layoutId." if circuit["id"]=="indianapolis" else None}}


def run():
    tables=read_source()
    index=load(DATA/"index.json")
    source_races={int(row["id"]):row for row in tables["races"]}
    source_results=by_race(tables["races-race-results"])
    source_sprints=by_race(tables["races-sprint-race-results"])
    source_grids=by_race(tables["races-starting-grid-positions"])
    source_qualifying=by_race(tables["races-qualifying-results"])
    fastest_laps=by_race(tables["races-fastest-laps"])
    all_races=[];pole_counts=Counter();sprint_counts=Counter();year_poles=Counter();year_sprints=Counter();podiums=defaultdict(list)
    changed_seasons=[]
    for summary in index["seasons"]:
        path=DATA/"seasons"/f'{summary["year"]}.json'
        season=load(path)
        for race in season["races"]:
            race_id=int(race["id"])
            if race_id not in source_races or source_races[race_id]["date"]>CUTOFF:
                continue
            pole_ids=unique(row["driverId"] for row in source_results[race_id] if row["polePosition"]=="true")
            grid_ids=unique(row["driverId"] for row in source_grids[race_id] if row["positionNumber"]=="1")
            if not grid_ids:
                grid_ids=unique(row["driverId"] for row in source_results[race_id] if row["gridPositionNumber"]=="1")
            qualifying_ids=unique(row["driverId"] for row in source_qualifying[race_id] if row["positionNumber"]=="1")
            sprint_winners=unique(row["driverId"] for row in source_sprints[race_id] if row["positionNumber"]=="1")
            race["poleDriverId"]=pole_ids[0] if len(pole_ids)==1 else None
            race["poleDriverIds"]=pole_ids
            race["gridPoleDriverId"]=grid_ids[0] if len(grid_ids)==1 else None
            race["sprintWinnerIds"]=sprint_winners
            race["poleAttribution"]={"basis":"F1DB race-result polePosition=true; no inference from qualifying winner or sprint winner",
                "qualifyingLeaderId":qualifying_ids[0] if len(qualifying_ids)==1 else None,
                "note":"2021 sprint weekends use historical official pole attribution. Monza 2021 is credited to Verstappen, although Bottas won the sprint and Friday qualifying; penalties affected the starting grid." if race["year"]==2021 and sprint_winners else "Recorded pole attribution is distinct from final-grid P1; qualifying penalties and sprint-era rules may make them differ.",
                "source":SOURCE,"official2021Reference":POLE_2021_SOURCE if race["year"]==2021 else None}
            for driver in pole_ids:
                pole_counts[driver]+=1;year_poles[(race["year"],driver)]+=1
            for driver in sprint_winners:
                sprint_counts[driver]+=1;year_sprints[(race["year"],driver)]+=1
            for result in race["results"]:
                if result.get("position") in (1,2,3):
                    podiums[result["driverId"]].append({"raceId":race_id,"raceName":race["name"],"year":race["year"],"date":race["date"],"circuitId":race["circuitId"],"position":result["position"],"constructorId":result["constructorId"]})
            all_races.append(race)
        for standing in season["driverStandings"]:
            standing.update({"poles":year_poles[(season["year"],standing["driverId"])],"sprintWins":year_sprints[(season["year"],standing["driverId"]) ]})
        for standing in summary["driverStandings"]:
            standing.update({"poles":year_poles[(summary["year"],standing["driverId"])],"sprintWins":year_sprints[(summary["year"],standing["driverId"]) ]})
        save(path,season);changed_seasons.append(season["year"])
    races_by_circuit=defaultdict(list)
    for race in all_races:races_by_circuit[race["circuitId"]].append(race)
    driver_names={driver["id"]:driver["name"] for driver in index["drivers"]}
    for driver in index["drivers"]:
        driver.update({"poles":pole_counts[driver["id"]],"sprintWins":sprint_counts[driver["id"]]})
        path=DATA/"drivers"/(driver["id"]+".json")
        detail=load(path)
        detail.update({"poles":driver["poles"],"sprintWins":driver["sprintWins"],"podiumResults":podiums[driver["id"]],
            "podiumResultsNote":"World Championship race podium result rows only; sprint podiums excluded. Historical shared drives and multiple cars can give one driver multiple podium result rows in one race."})
        save(path,detail)
    record_count=0
    for circuit in index["circuits"]:
        fields=enrichment_fields(circuit,races_by_circuit[circuit["id"]],source_races,fastest_laps,driver_names)
        circuit.update({key:value for key,value in fields.items() if key!="allLayoutRecords"})
        path=DATA/"circuits"/(circuit["id"]+".json")
        detail=load(path);detail.update(fields)
        # Existing circuit races are summaries; enrich their session references
        # while retaining every field added by other preparation steps.
        for race in detail.get("races",[]):
            actual=next((item for item in races_by_circuit[circuit["id"]] if item["id"]==race["id"]),None)
            if actual:
                race.update({key:actual[key] for key in ("poleDriverId","gridPoleDriverId","sprintWinnerIds")})
        save(path,detail)
        record_count+=fields["raceLapRecord"] is not None
    index["meta"]["statisticsEnrichment"]={"source":SOURCE,"cutoff":CUTOFF,"license":"CC BY 4.0","poleBasis":"Historical F1DB race-result polePosition flag; final-grid P1 and sprint winner stored separately.",
        "pole2021OfficialReference":POLE_2021_SOURCE,"raceLapRecordScope":"Latest actually used layout only, World Championship races; no qualifying or sprint laps.",
        "seasons":len(changed_seasons),"races":len(all_races),"creditedPoles":sum(pole_counts.values()),"sprintWins":sum(sprint_counts.values()),"circuitsWithCurrentLayoutRecord":record_count,
        "verificationStatus":"Derived from pinned F1DB; 2021 sprint-pole attribution checked against F1 official annual award list. Other derived timing is not a full independent official audit."}
    save(DATA/"index.json",index)
    print(json.dumps({"enriched":True,"seasons":len(changed_seasons),"races":len(all_races),"poles":sum(pole_counts.values()),"sprintWins":sum(sprint_counts.values()),"circuitsWithCurrentLayoutRecord":record_count,"poles2026":{driver:count for (year,driver),count in year_poles.items() if year==2026}},ensure_ascii=True))


if __name__=="__main__":
    run()

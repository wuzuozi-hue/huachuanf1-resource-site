"""Integrate research, documented local-date corrections and reproducible exports.

Run after build_data.py. Does not alter source CSV files or the pinned ZIP.
OpenF1 remains a separately licensed download, not merged into F1DB's CC BY CSV.
"""
from __future__ import annotations
import csv
import gzip
import io
import json
import shutil
import sqlite3
import zipfile
from collections import defaultdict
from pathlib import Path
from research_batches import merge_research_batches, entity_research_coverage
from release_config import VERSION, CUTOFF, VERIFIED_AT, LATEST_EVENT

ROOT = Path(__file__).resolve().parents[1]
PUBLIC = ROOT / "public"
DATA = PUBLIC / "data"
RESEARCH = ROOT / "research"
DOWNLOADS = PUBLIC / "downloads"

def read(path):
    return json.loads(path.read_text(encoding="utf-8"))

def write(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")

def serialize(value):
    if isinstance(value, (dict, list)):
        return json.dumps(value, ensure_ascii=False, separators=(",", ":"))
    return value

def csv_bytes(rows):
    keys = list(dict.fromkeys(key for row in rows for key in row))
    stream = io.StringIO(newline="")
    writer = csv.DictWriter(stream, fieldnames=keys)
    writer.writeheader()
    writer.writerows({k: serialize(v) for k, v in r.items()} for r in rows)
    return ("\ufeff" + stream.getvalue()).encode("utf-8")

def add_table(conn, name, rows):
    keys = list(dict.fromkeys(key for row in rows for key in row))
    conn.execute(f'DROP TABLE IF EXISTS "{name}"')
    if not keys:
        conn.execute(f'CREATE TABLE "{name}" (id TEXT)')
        return
    types = {}
    for key in keys:
        values = [row.get(key) for row in rows if row.get(key) is not None]
        types[key] = "INTEGER" if values and all(isinstance(v, (int, bool)) for v in values) else "REAL" if values and all(isinstance(v, (int, float)) for v in values) else "TEXT"
    schema = ",".join(f'"{key}" {types[key]}' for key in keys)
    conn.execute(f'CREATE TABLE "{name}" ({schema})')
    names = ",".join(f'"{key}"' for key in keys)
    placeholders = ",".join("?" for _ in keys)
    conn.executemany(f'INSERT INTO "{name}" ({names}) VALUES ({placeholders})',
                     [[serialize(row.get(key)) for key in keys] for row in rows])
    for key in ("id", "raceId", "driverId", "constructorId", "year"):
        if key in keys:
            conn.execute(f'CREATE INDEX "{name}_{key}" ON "{name}" ("{key}")')

def integrate():
    index, editorial, history = read(DATA / "index.json"), read(RESEARCH / "editorial.json"), read(RESEARCH / "history.json")
    supplements = read(RESEARCH / "champion-supplements.json")
    for p in supplements["profiles"]:
        sid = "bio-" + p["id"]
        if not any(s["id"] == sid for s in editorial["sources"]):
            editorial["sources"].append({"id": sid, "title": index["drivers"][next(i for i,d in enumerate(index["drivers"]) if d["id"] == p["id"])]["name"] + " — Formula 1 Hall of Fame", "url": p["url"], "publisher": "Formula 1", "accessed": "2026-10-16", "license": "版权所有；原文链接与简短事实转述"})
        if not any(x["entityId"] == p["id"] for x in editorial["profiles"]):
            editorial["profiles"].append({"id": "profile-" + p["id"], "entityType": "driver", "entityId": p["id"], "title": p["title"], "summary": p["summary"], "family": p["family"], "sections": p["sections"], "sourceIds": [sid], "researchStatus": "official-biography-paraphrase"})
    editorial['sources'] = [s for s in editorial['sources'] if s['id'] != 'f1db']
    editorial["sources"].append({"id": "f1db", "title": f"F1DB v{VERSION} — 历史统计与赛车型号", "url": index["meta"]["source"], "publisher": "F1DB", "license": "CC BY 4.0", "accessed": VERIFIED_AT})
    for kind in ("drivers", "constructors"):
        for e in index[kind]:
            if e.get("championships", 0) > 0 and not any(p["entityId"] == e["id"] and p["entityType"] == ("driver" if kind == "drivers" else "constructor") for p in editorial["profiles"]):
                data = read(DATA / kind / (e["id"] + ".json"))
                winner_years = "、".join(str(y) for y in data.get("championYears", []))
                best_drivers = defaultdict(float)
                for row in data.get("driverContributions", []):
                    best_drivers[row["driverId"]] += row.get("points", 0)
                top = sorted(best_drivers, key=best_drivers.get, reverse=True)[:3]
                driver_names = {d["id"]:d["name"] for d in index["drivers"]}
                editorial["profiles"].append({"id":"profile-constructor-"+e["id"], "entityType":"constructor", "entityId":e["id"], "title":"冠军制造商：年度成绩与阵容", "summary":e["name"]+"在"+winner_years+"获得制造商冠军。以下为固定底库计算的统计档案，组织、财务与人物背景另按来源核验。", "sections":[{"title":"冠军与参赛期间", "text":"冠军次数："+str(e["championships"])+"；实际参赛赛季数："+str(len(e["years"]))+"。主表保留历史身份，不与名称相近的后继队自动合并。"},{"title":"车手贡献", "text":"按逐站取得积分累计靠前的车手："+ "、".join(driver_names.get(d,d) for d in top)+"。跨时代积分制度不同，这不是统一条件下的驾驶水平排名。"}], "sourceIds":["f1db"], "researchStatus":"statistics-only"})
    editorial, history, research_batches = merge_research_batches(editorial, history, index)
    documents = read(RESEARCH / 'regulation-documents.json') if (RESEARCH / 'regulation-documents.json').exists() else {'documents': [], 'sources': []}
    editorial['sources'].extend(s for s in documents['sources'] if s['id'] not in {r['id'] for r in editorial['sources']})
    research_updated = max((r['verifiedAt'] for r in research_batches), default='2026-10-16')
    editorial['researchUpdatedAt'] = research_updated
    corrections = read(RESEARCH / "date-corrections.json")
    date_map = {c["sourceDate"]: c for c in corrections["corrections"]}
    def correct(value):
        if isinstance(value, list):
            for v in value:
                correct(v)
        elif isinstance(value, dict):
            for key in ("date", "firstDate", "lastDate", "from", "to"):
                if value.get(key) in date_map:
                    c = date_map[value[key]]
                    value.setdefault("source" + key[0].upper() + key[1:], value[key])
                    value[key] = c["localDate"]
                    if key == "date":
                        value["dateBasis"] = "venue-local-date"
                        value["dateSourceUrl"] = c["sourceUrl"]
                        value["timeZone"] = c["timeZone"]
            for v in list(value.values()):
                if isinstance(v, (dict, list)):
                    correct(v)
    for path in [DATA / "index.json", *[p for folder in ("seasons", "drivers", "constructors", "circuits") for p in (DATA / folder).glob("*.json")]]:
        data = read(path)
        correct(data)
        write(path, data)
    index = read(DATA / "index.json")
    # A source annual standings table may omit unclassified/non-scoring entrants.
    # Keep them visible without inventing a formal championship position.
    for season_summary in index["seasons"]:
        path=DATA/"seasons"/(str(season_summary["year"])+".json")
        season=read(path)
        for race in season["races"]:
            if race["id"]==1167:
                from usgp_review import load_review
                review=load_review()
                race["officialReview"]={key:review[key] for key in ("verifiedAt","sources","qualifications","penaltiesAndDecisions","fastestLap","sourceConflicts")}
        for field,id_key,records_key in (("driverStandings","driverId","results"),("constructorStandings","constructorId","results")):
            if id_key=="constructorId" and season["year"]<1958:
                continue
            standings=season[field]
            listed={r[id_key] for r in standings}
            observed=defaultdict(list)
            for race in season["races"]:
                for row in race.get("results",[])+race.get("sprintResults",[]):
                    observed[row[id_key]].append(row)
            for entity_id, rows in observed.items():
                if entity_id in listed:
                    continue
                raw_points=sum(float(r.get("points") or 0) for r in rows)
                standings.append({id_key:entity_id,"position":None,"positionText":"未列名","points":0 if id_key=="driverId" and raw_points==0 else None,"pointsText":"0" if id_key=="driverId" and raw_points==0 else None,"rawEarnedPoints":raw_points,"championshipWon":False,"standingStatus":"source-annual-table-unlisted","note":"有逐场记录但原年度榜未列名；不推造正式年度名次或参赛资格。"})
            season_summary[field]=standings
        write(path,season)
    index["meta"]["dateBasis"] = "举办地当地比赛日期；三场Las Vegas夜赛保留sourceDate及官方修订依据"
    index["meta"]["dateCorrections"] = corrections["corrections"]
    write(DATA / "index.json", index)
    write(DATA / "date-corrections.json", corrections)

    # Seasonal chassis / engine / tyre records are preserved as combinations,
    # rather than asserting that every listed engine was fitted to every chassis.
    zip_path = RESEARCH / "upstream" / f"f1db-v{VERSION}-csv.zip"
    with zipfile.ZipFile(zip_path) as archive:
        def table(name):
            with archive.open("f1db-" + name + ".csv") as f:
                return list(csv.DictReader(io.TextIOWrapper(f, encoding="utf-8-sig", newline="")))
        chassis = {r["id"]:r for r in table("chassis")}
        engines = {r["id"]:r for r in table("engines")}
        entrants = {r["id"]:r["name"] for r in table("entrants")}
        car_records = defaultdict(lambda: defaultdict(lambda: {"chassis": [], "engines": [], "tyres": [], "entrants": []}))
        for suffix,field,lookup in (("chassis","chassisId",chassis),("engines","engineId",engines),("tyre-manufacturers","tyreManufacturerId",None)):
            for row in table("seasons-entrants-"+suffix):
                cid, year = row["constructorId"], int(row["year"])
                if year>2026:
                    continue
                bucket=car_records[cid][year]
                record=lookup.get(row[field], {"id":row[field]}) if lookup else row[field]
                target="tyres" if suffix=="tyre-manufacturers" else suffix
                if record not in bucket[target]:
                    bucket[target].append(record)
                entrant=entrants.get(row["entrantId"],row["entrantId"])
                if entrant not in bucket["entrants"]:
                    bucket["entrants"].append(entrant)
        for cid, years in car_records.items():
            path=DATA/"constructors"/(cid+".json")
            if not path.exists():
                continue
            constructor=read(path)
            constructor["cars"]=[{"year":year,**record,"sourceId":"f1db","basis":"season-entry-record; combinations not individual chassis fitment"} for year,record in sorted(years.items()) if year in constructor["years"]]
            write(path, constructor)

    for event in history['events']:
        if event['id']=='sgp-2026':
            event['title']='2026新加坡站：赛季第17轮'
    for coverage in history['coverage']:
        if coverage.get('category')=='events':
            coverage['notes']=coverage['notes'].replace('截止2026新加坡站。','专题为选编；统计成绩截点另见版本说明。')
    write(DATA / "editorial.json", editorial)
    write(DATA / 'history.json', history)
    for target in (DATA, DOWNLOADS):
        write(target / 'regulation-documents.json', documents)
        write(target / 'research-updates.json', {'updatedAt': research_updated, 'resultCutoff': CUTOFF, 'batches': research_batches, 'status': 'in-progress-research'})
    research_content={"editorial":editorial,"history":history,"regulationDocuments":documents,"dateCorrections":corrections,"cutoff":CUTOFF,"verifiedAt":VERIFIED_AT,"researchUpdatedAt":research_updated,"licenseNote":"各来源分别署名；引用原文、媒体与补充数据不自动适用F1DB许可。"}
    write(DOWNLOADS / "research-content.json", research_content)
    write(DATA / "research-content.json", research_content)
    sources=list({s["id"]:s for s in editorial["sources"]+history["sources"]}.values())
    expected_drivers=[d for d in index["drivers"] if d.get("championships",0)>0 or len(d.get("years",[]))>=5]
    expected_teams=[t for t in index["constructors"] if t.get("championships",0)>0 or len(t.get("years",[]))>=5]
    def dossier_coverage(items, kind):
        profiles={p["entityId"]:p for p in editorial["profiles"] if p["entityType"]==kind}
        return {"expected":len(items),"profiled":sum(e["id"] in profiles for e in items),"narrativeProfiled":sum(e["id"] in profiles and profiles[e["id"]].get("researchStatus")!="statistics-only" for e in items),"pending":[{"id":e["id"],"name":e["name"],"reason":"尚未完成背景资料检索，不能据此断言未公开"} for e in items if e["id"] not in profiles or profiles[e["id"]].get("researchStatus")=="statistics-only"]}
    research_coverage={"status":"in-progress-research","scope":f"公开非商业；1906前史、国际非锦标赛、1950世锦赛至{LATEST_EVENT['year']}{LATEST_EVENT['shortNameZh']}","counts":{"historicalRaces":len(history["races"]),"rules":len(editorial["rules"]),"profiles":len(editorial["profiles"]),"personnel":len(editorial["personnel"]),"finances":len(editorial["finances"]),"events":len(history["events"]),"quotes":len(history["quotes"]),"media":len(history["media"])},"driverDossiers":dossier_coverage(expected_drivers,"driver"),"constructorDossiers":dossier_coverage(expected_teams,"constructor"),"ruleYears":[{"year":y,"documentedChangeNodes":sum(r["year"]==y for r in editorial["rules"]),"fullContemporaryTextVerified":False,"status":"主要变化已整理；年度全文与版本适用性待逐项补齐"} for y in range(1950,2027)],"financialYears":"仅已检索到的独立记录；未逐队逐年完成检索，不将空白称为未披露。","historicalCompleteness":"选定来源目录收录；尚无穷尽性证明。","pitstopCoverage":"/downloads/openf1-coverage.json"}
    entity_coverage, finance_years = entity_research_coverage(index, editorial)
    for row in research_coverage['ruleYears']:
        registered = [d for d in documents['documents'] if d['year'] == row['year']]
        row.update(indexedDocuments=len(registered), pdfCoversChecked=sum(d['verification'] == 'official-pdf-cover-checked' for d in registered))
    research_coverage.update(researchUpdatedAt=research_updated, regulationDocuments=len(documents['documents']), historicalPitstopReports=len(editorial.get('pitstopReports', [])), entities=entity_coverage, financialYearCoverage=finance_years, definitions={'narrativeProfiled': '已有来源的背景摘要数量，不等于全套深档完成。', 'deepDossierComplete': '仅对明确完成全部指定研究项目的档案置true；摘要不自动升级。', 'pending-research': '尚待检索核验，不能解释为未公开。'}, researchBatches=research_batches)
    write(DATA / "research-coverage.json", research_coverage)
    write(DOWNLOADS / "research-coverage.json", research_coverage)
    seasons=[read(p) for p in sorted((DATA / "seasons").glob("*.json"))]
    races=[{"year":s["year"],**{k:v for k,v in r.items() if k not in ("results","sprintResults","pitStops")}} for s in seasons for r in s["races"]]
    results=[{"year":s["year"],"raceId":r["id"],"date":r["date"],"session":session,**row} for s in seasons for r in s["races"] for key,session in (("results","race"),("sprintResults","sprint")) for row in r.get(key,[])]
    frames={"archive_races":races,"archive_results":results,"archive_sources":sources,"archive_date_corrections":corrections["corrections"]}
    frames["archive_weekend_results"]=[{"year":s["year"],"raceId":r["id"],"session":key,**row} for s in seasons for r in s["races"] for key in ("qualifyingResults","practice1Results","practice2Results","practice3Results","fastestLapResults") for row in r.get(key,[])]
    frames.update({"research_"+key:editorial[key] for key in ("rules","profiles","personnel","finances","lineages")})
    frames.update({'research_pitstop_reports': editorial.get('pitstopReports', []), 'research_regulation_documents': documents['documents'], 'research_entity_coverage': entity_coverage, 'research_financial_year_coverage': finance_years, 'research_batches': research_batches})
    frames.update({"history_"+key:history[key] for key in ("races","events","quotes","media","coverage")})
    conn=sqlite3.connect(RESEARCH/"archive.sqlite")
    for name, rows in frames.items():
        add_table(conn,name,rows)
    conn.commit()
    conn.close()
    with (RESEARCH/"archive.sqlite").open("rb") as source,gzip.open(DOWNLOADS/"archive.sqlite.gz","wb",compresslevel=9) as target:
        shutil.copyfileobj(source,target)
    with zipfile.ZipFile(DOWNLOADS/"research-tables-csv.zip","w",compression=zipfile.ZIP_DEFLATED,compresslevel=9) as archive:
        for name,rows in frames.items():
            archive.writestr(name+".csv",csv_bytes(rows))
        archive.writestr("README.txt","事实整理及短引用按各来源使用。F1DB派生统计CC BY 4.0；媒体按逐图许可。OpenF1数据另包CC BY-NC-SA 4.0。此包不含原始文章或照片。")
    manifest=read(DOWNLOADS/"source-manifest.json")
    manifest["dateCorrections"]=corrections["corrections"]
    manifest["researchCoverage"]="/data/research-coverage.json"
    manifest["researchSources"]=sources
    manifest['researchUpdatedAt'] = research_updated
    manifest['researchBatches'] = research_batches
    manifest['regulationDocuments'] = '/downloads/regulation-documents.json'
    manifest["databaseNote"]="原始F1DB表保留原始版本（可含已公布的未来赛历），archive_前缀为截至截点的本网站规范表，research_/history_为专题事实；原始来源保真不等于所有字段已独立复核。"
    write(DOWNLOADS/"source-manifest.json",manifest)
    dictionary=read(DOWNLOADS/"data-dictionary.json")
    dictionary["websiteCanonicalTables"]={name:{"rows":len(rows),"columns":list(dict.fromkeys(k for r in rows for k in r))} for name,rows in frames.items()}
    dictionary["dateSemantics"]="date=举办地比赛日；sourceDate保留日期修订前的F1DB值；archive_date_corrections保存证据。"
    write(DOWNLOADS/"data-dictionary.json",dictionary)
    print(json.dumps({"counts":research_coverage["counts"],"driverDossiers":{k:v for k,v in research_coverage["driverDossiers"].items() if k!="pending"},"constructorDossiers":{k:v for k,v in research_coverage["constructorDossiers"].items() if k!="pending"},"dateCorrections":len(corrections["corrections"]),"canonicalRaces":len(races),"canonicalResultRows":len(results)},ensure_ascii=True))

if __name__=="__main__":
    integrate()

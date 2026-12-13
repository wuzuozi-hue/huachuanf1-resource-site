"""Import a separately licensed OpenF1 pit-lane/stationary-time supplement.

Never edits F1DB files. Historical data is fetched without credentials. All
session/race/driver matches must be unique; unmatched records remain audited.
"""
from __future__ import annotations
import argparse
import csv
import hashlib
import io
import json
import time
import urllib.request
import zipfile
from collections import defaultdict
from datetime import datetime,timedelta,timezone
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
CACHE=ROOT/"research/upstream/openf1"
OUT=ROOT/"public/data/pitstops"
DOWNLOADS=ROOT/"public/downloads"
LICENSE="CC BY-NC-SA 4.0"
DOCS="https://openf1.org/docs/"
LICENSE_URL="https://github.com/br-g/openf1/blob/main/LICENSE"
STARTS={2024:"2024-10-20",2025:"2025-01-01",2026:"2026-01-01"}
from release_config import CUTOFF


def json_file(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,separators=(",",":")),encoding="utf8")


def get(url,name):
    path=CACHE/name
    if path.exists():return json.loads(path.read_text(encoding="utf8"))
    for attempt in range(3):
        try:
            request=urllib.request.Request(url,headers={"User-Agent":"GrandPrixAtlas/1.0 public historical research"})
            with urllib.request.urlopen(request,timeout=45) as response:raw=response.read()
            parsed=json.loads(raw)
            if not isinstance(parsed,list):raise ValueError("OpenF1 returned a non-list response")
            path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
            # Stay well below the public API's request rate limits.
            time.sleep(0.6)
            return parsed
        except OSError:
            if attempt==2:raise
            time.sleep(2+attempt*2)


def local_date(session):
    offset=session.get("gmt_offset") or "00:00:00"
    sign=-1 if offset.startswith("-") else 1
    pieces=offset.lstrip("+-").split(":")
    seconds=sum(int(value)*factor for value,factor in zip(pieces,(3600,60,1)))
    return (datetime.fromisoformat(session["date_start"])+timedelta(seconds=sign*seconds)).date().isoformat()


def load_year(year):
    return json.loads((ROOT/f"public/data/seasons/{year}.json").read_text(encoding="utf8"))


def import_year(year):
    season=load_year(year)
    races=[r for r in season["races"] if STARTS[year]<=r["date"]<=CUTOFF]
    sessions_url=f"https://api.openf1.org/v1/sessions?year={year}&session_name=Race"
    upper=(datetime.fromisoformat(CUTOFF)+timedelta(days=1)).date().isoformat() if year==2026 else f"{year+1}-01-01"
    suffix=f"-{year}-through-{CUTOFF}" if year==2026 else f"-{year}"
    session_cache=f"sessions{suffix}.json"
    pit_cache=f"pit{suffix}.json"
    pits_url=f"https://api.openf1.org/v1/pit?date>={STARTS[year]}&date<{upper}"
    result={"year":year,"source":"OpenF1","sourceUrl":DOCS,"license":LICENSE,"licenseUrl":LICENSE_URL,"cutoff":CUTOFF,
        "attribution":"OpenF1 contributors. Race/driver identifiers mapped to F1DB CC BY 4.0; OpenF1 supplement remains separately licensed CC BY-NC-SA 4.0.",
        "definitions":{"duration":"Seconds spent in the pit lane (lane_duration; deprecated pit_duration is documented as equivalent).","stationary":"Seconds stationary in the pit stop (stop_duration), available in the API schema from the 2024 US GP; null remains missing.","stop":"Sequence inferred by sorting the driver's pit events in one race; not supplied by OpenF1.","date":"Race-local calendar date computed from OpenF1 UTC session start and gmt_offset. f1dbDate preserves the original F1DB calendar field, which is UTC-based for Las Vegas."},
        "requests":[sessions_url,pits_url],"rows":[],"unmapped":[],"sessions":[],"status":"pending"}
    try:
        sessions=get(sessions_url,session_cache)
        pits=get(pits_url,pit_cache)
        by_date=defaultdict(list)
        for race in races:by_date[race["date"]].append(race)
        session_map={}
        session_metadata={}
        race_session_keys={s["session_key"] for s in sessions}
        excluded_other_sessions=0
        for session in sessions:
            date=local_date(session)
            if session.get("is_cancelled") or not STARTS[year]<=date<=CUTOFF:continue
            candidates=by_date[date]
            basis="local-calendar-date"
            if not candidates:
                utc_date=datetime.fromisoformat(session["date_start"]).date().isoformat()
                # The source CSV uses UTC dates at Las Vegas; require a venue
                # match as well, never match a nearby race just by shifting days.
                candidates=[r for r in races if r["date"]==utc_date and r["circuitId"]=="las-vegas" and session.get("circuit_short_name")=="Las Vegas"]
                basis="utc-calendar-date-and-las-vegas-venue"
            if len(candidates)!=1:
                result["unmapped"].append({"type":"session","sessionKey":session["session_key"],"localDate":date,"reason":"No unique date match in completed F1DB races"});continue
            session_map[session["session_key"]]=candidates[0]
            session_metadata[session["session_key"]]={"date":date,"f1dbDate":candidates[0]["date"],"matchBasis":basis}
            result["sessions"].append({"sessionKey":session["session_key"],"raceId":candidates[0]["id"],"raceName":candidates[0]["name"],"date":date,"f1dbDate":candidates[0]["date"],"matchBasis":basis,"country":session.get("country_name")})
        for pit in sorted(pits,key=lambda r:(r["session_key"],r.get("date", ""),r["driver_number"])):
            race=session_map.get(pit["session_key"])
            if race is None:
                if pit["session_key"] not in race_session_keys:
                    excluded_other_sessions+=1
                    continue
                result["unmapped"].append({"type":"pit","sessionKey":pit["session_key"],"driverNumber":pit["driver_number"],"timestamp":pit.get("date"),"reason":"No matched completed-race session"});continue
            candidates=[row for row in race["results"] if row["driverNumber"] and int(row["driverNumber"])==pit["driver_number"]]
            identities={(r["driverId"],r["constructorId"]) for r in candidates}
            if len(identities)!=1:
                result["unmapped"].append({"type":"driver","raceId":race["id"],"driverNumber":pit["driver_number"],"timestamp":pit.get("date"),"reason":"No unique race driver-number match"});continue
            driver,constructor=next(iter(identities))
            result["rows"].append({"raceId":race["id"],"raceName":race["name"],**session_metadata[pit["session_key"]],"circuitId":race["circuitId"],
                "driverId":driver,"constructorId":constructor,"driverNumber":pit["driver_number"],"lap":pit.get("lap_number"),"stop":None,
                "timestamp":pit.get("date"),"duration":pit.get("lane_duration",pit.get("pit_duration")),"stationary":pit.get("stop_duration"),
                "kind":"lane-duration","sessionKey":pit["session_key"],"sourceUrl":pits_url,
                "sessionSourceUrl":f'https://api.openf1.org/v1/pit?session_key={pit["session_key"]}'})
        counts=defaultdict(int)
        for row in result["rows"]:
            counts[(row["raceId"],row["driverId"])]+=1;row["stop"]=counts[(row["raceId"],row["driverId"])];row["stopDerived"]=True
        actual={r["raceId"] for r in result["rows"]}
        dates_by_race={race["id"]:session_metadata[key]["date"] for key,race in session_map.items()}
        result["coverage"]={"expectedRaces":len(races),"mappedSessions":len(session_map),"racesWithPitRows":len(actual),"rows":len(result["rows"]),
            "stationaryRows":sum(r["stationary"] is not None for r in result["rows"]),"laneDurationRows":sum(r["duration"] is not None for r in result["rows"]),
            "unmappedRows":len(result["unmapped"]),"excludedNonRaceSessionRows":excluded_other_sessions,"missingRaceIds":[r["id"] for r in races if r["id"] not in actual],
            "perRace":[{"raceId":r["id"],"raceName":r["name"],"date":dates_by_race.get(r["id"],r["date"]),"f1dbDate":r["date"],"rows":sum(x["raceId"]==r["id"] for x in result["rows"]),
                "stationaryRows":sum(x["raceId"]==r["id"] and x["stationary"] is not None for x in result["rows"])} for r in races]}
        result["status"]="imported" if not result["unmapped"] else "imported-with-unmapped"
        result["rawCache"]=[{"file":str((CACHE/name).relative_to(ROOT)).replace("\\","/"),"sha256":hashlib.sha256((CACHE/name).read_bytes()).hexdigest()} for name in (session_cache,pit_cache)]
    except Exception as error:
        raise RuntimeError(f"OpenF1 {year} refresh failed; preserve published data: {error}") from error
    json_file(OUT/f"{year}.json",result)
    print(json.dumps({"year":year,"status":result["status"],"coverage":{k:v for k,v in result["coverage"].items() if k!="perRace"},**({"error":result["error"]} if "error" in result else {})}),flush=True)
    return result


def validate(results):
    for year in results:
        for row in year["rows"]:
            if row["date"]>CUTOFF:raise ValueError("Future pit event imported")
            if row["duration"] is not None and row["duration"]<0:raise ValueError("Negative lane duration")
            if row["stationary"] is not None and row["stationary"]<0:raise ValueError("Negative stationary duration")
            if row["kind"]!="lane-duration":raise ValueError("Ambiguous timing definition")
            if not row["driverId"] or not row["constructorId"]:raise ValueError("Unmapped driver in normalized rows")
            if row["date"]<STARTS[year["year"]]:raise ValueError("Outside declared year range")
        identities=[(r["sessionKey"],r["driverId"],r["timestamp"]) for r in year["rows"]]
        if len(set(identities))!=len(identities):raise ValueError("Duplicate source pit event identity")
    return True


def run(years):
    results=[import_year(y) for y in years]
    validate(results)
    index={"source":"OpenF1","sourceUrl":DOCS,"license":LICENSE,"licenseUrl":LICENSE_URL,"cutoff":CUTOFF,
        "verifiedAt":datetime.now(timezone.utc).isoformat(),"note":"Distinct supplement: CC BY-NC-SA 4.0, not part of the CC BY F1DB package. Race sessions only; sprints/practice excluded. Missing stationary durations remain null.",
        "years":[{"year":r["year"],"status":r["status"],"coverage":r["coverage"],"dataUrl":f'/data/pitstops/{r["year"]}.json'} for r in results],
        "counts":{"rows":sum(len(r["rows"]) for r in results),"stationaryRows":sum(sum(row["stationary"] is not None for row in r["rows"]) for r in results)}}
    json_file(OUT/"index.json",index);json_file(DOWNLOADS/"openf1-coverage.json",index)
    all_rows=[{"year":r["year"],**row} for r in results for row in r["rows"]]
    output=io.StringIO(newline="")
    if all_rows:
        writer=csv.DictWriter(output,list(all_rows[0]));writer.writeheader();writer.writerows(all_rows)
    notes=f"OpenF1 modern pit-stop supplement\nLicense: {LICENSE}\n{LICENSE_URL}\nDefinitions: {DOCS}\nLane duration and stationary duration are separate metrics. Blank stationary values mean unavailable.\nMapping: unique F1DB race-local dates and race-specific driver numbers.\nDo not relabel this supplement CC BY.\nAttribution: OpenF1 contributors and F1DB contributors.\n"
    with zipfile.ZipFile(DOWNLOADS/"openf1-pitstops-csv.zip","w",zipfile.ZIP_DEFLATED) as package:
        package.writestr("openf1-pitstops.csv","\ufeff"+output.getvalue());package.writestr("ATTRIBUTION.txt",notes)
        package.writestr("coverage.json",json.dumps(index,ensure_ascii=False))
    print(json.dumps({"validation":"passed","counts":index["counts"]},ensure_ascii=False))


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--years",nargs="+",type=int,default=[2026,2025,2024]);args=parser.parse_args();run(args.years)

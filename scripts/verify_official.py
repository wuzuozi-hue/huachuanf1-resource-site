"""Audit available published F1 annual standings; never promote missing rows to verified.

Downloads are cached under research/upstream/official. The source-preserving
F1DB archive is not rewritten. An audit pass means the extracted published rows
match, not that every non-scoring entrant or historical decision was verified.
"""
from __future__ import annotations
import argparse
import hashlib
import json
import re
import time
import unicodedata
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
from html.parser import HTMLParser
from pathlib import Path

from build_data import read_tables, VERSION

ROOT=Path(__file__).resolve().parents[1]
CACHE=ROOT/"research"/"upstream"/"official"
USER_AGENT="Mozilla/5.0 (compatible; GrandPrixAtlas/1.0; historical data verification)"
FIA_POINTS="https://api.fia.com/system/files/decision-document/2026_singapore_grand_prix_-_championship_points.pdf"
FIA_RESULT="https://api.fia.com/system/files/decision-document/2026_singapore_grand_prix_-_final_race_classification.pdf"
DRIVER_ALIASES={"princebira":"birabongsebhanudej","toulodegraffenried":"emmanueldegraffenried","jyrkijarvilehto":"jjlehto","alessandrozanardi":"alexzanardi","carlossainz":"carlossainzjr"}


def norm(value):
    return re.sub(r"[^a-z0-9]","",unicodedata.normalize("NFKD",value).encode("ascii","ignore").decode().lower())


def canonical_team(value):
    value=norm(value)
    for token in ("scuderia","racing","f1team","formulaoneteam","aramco"):
        value=value.replace(token,"")
    value=value.replace("rbr","redbull").replace("str","tororosso").replace("mf1","midland").replace("mrt","manor")
    value=value.replace("sauberbmw","bmwsauber").replace("frankwilliamscarswilliams","frankwilliamscars").replace("forceindiasahara","forceindia")
    return value


def entrant_pattern(value):
    value=re.sub(r"Formula\s+(?:One|1)","__FORMULA__",value,flags=re.I)
    return r"\s+".join(r"(?:F1|Formula\s+(?:One|1))" if token.upper() in ("F1","__FORMULA__") else re.escape(token) for token in value.split())


def download(url,path):
    if path.exists():
        return path.read_bytes()
    request=urllib.request.Request(url,headers={"User-Agent":USER_AGENT})
    for attempt in range(2):
        try:
            with urllib.request.urlopen(request,timeout=30) as response:
                data=response.read()
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(data)
            return data
        except OSError:
            if attempt:
                raise
            time.sleep(0.8)


class StandingsTable(HTMLParser):
    def __init__(self):
        super().__init__()
        self.depth=0;self.row=[];self.cell=None;self.rows=[]
    def handle_starttag(self,tag,attributes):
        if tag=="table":self.depth+=1
        if self.depth and tag=="tr":self.row=[]
        if self.depth and tag in ("td","th"):self.cell={"text":"","hrefs":[]}
        if self.cell is not None and tag=="a":self.cell["hrefs"].append(dict(attributes).get("href",""))
    def handle_data(self,data):
        if self.cell is not None:self.cell["text"]+=data+" "
    def handle_endtag(self,tag):
        if tag in ("td","th") and self.cell is not None:
            self.cell["text"]=" ".join(self.cell["text"].split());self.row.append(self.cell);self.cell=None
        if self.depth and tag=="tr":self.rows.append(self.row)
        if tag=="table":self.depth-=1


def audit_html(year,kind,index,engines):
    url=f"https://www.formula1.com/en/results/{year}/"+("drivers" if kind=="drivers" else "team")
    cache=CACHE/f"{year}-{kind}.html"
    result={"year":year,"kind":kind,"sourceUrl":url,"cacheFile":str(cache.relative_to(ROOT)).replace("\\","/"),"status":"access-failed","rows":[],"conflicts":[],"unresolved":[],"notPublished":[]}
    try:
        raw=download(url,cache)
        result["sha256"]=hashlib.sha256(raw).hexdigest()
        parser=StandingsTable();parser.feed(raw.decode("utf-8"))
        parsed=[]
        for cells in parser.rows:
            if len(cells)<3 or not re.fullmatch(r"\d+|DSQ|DQ|EX",cells[0]["text"]):continue
            try:score=Decimal(cells[-1]["text"].replace(",",""))
            except InvalidOperation:continue
            parsed.append({"positionText":cells[0]["text"],"name":cells[1]["text"],"links":cells[1]["hrefs"],"pointsText":str(score)})
        result["publishedRows"]=len(parsed)
        if not parsed:
            result["status"]="parse-unavailable";result["error"]="No extractable standings table rows";return result
        season=next(s for s in index["seasons"] if s["year"]==year)
        expected=season["driverStandings" if kind=="drivers" else "constructorStandings"]
        identity="driverId" if kind=="drivers" else "constructorId"
        lookup={d["id"]:d for d in index["drivers" if kind=="drivers" else "constructors"]}
        matched=set()
        for row in parsed:
            candidate_keys=[norm(link.rstrip("/").split("/")[-1]) for link in row["links"]]
            candidate_keys.append(norm(row["name"]))
            candidate_keys.extend(DRIVER_ALIASES[key] for key in list(candidate_keys) if key in DRIVER_ALIASES)
            if kind=="drivers" and year>=2008 and "nelsonpiquet" in candidate_keys:candidate_keys.append("nelsonpiquetjr")
            candidates=[]
            for position,expected_row in enumerate(expected):
                entity=lookup[expected_row[identity]]
                if kind=="drivers":
                    aliases={norm(entity["id"]),norm(entity["name"])}
                    # Official display cells append a three-letter broadcast code.
                    display=norm(row["name"])
                    exact=bool(aliases.intersection(candidate_keys)) or any(display==alias+display[-3:] for alias in aliases if len(display)==len(alias)+3)
                else:
                    engine=engines.get(expected_row.get("engineManufacturerId"),expected_row.get("engineManufacturerId",""))
                    aliases={norm(entity["name"]),norm(entity["id"]),norm(entity["name"]+" "+engine),norm(entity["id"]+" "+engine)}
                    exact=bool(aliases.intersection(candidate_keys))
                if exact:candidates.append(position)
            if not candidates and kind!="drivers":
                for position,expected_row in enumerate(expected):
                    entity=lookup[expected_row[identity]]
                    engine=engines.get(expected_row.get("engineManufacturerId"),expected_row.get("engineManufacturerId",""))
                    aliases={canonical_team(entity["name"]),canonical_team(entity["name"]+" "+engine)}
                    if aliases.intersection(canonical_team(key) for key in candidate_keys):candidates.append(position)
            candidates=[position for position in candidates if position not in matched]
            if len(candidates)>1:
                status_matches=[position for position in candidates if expected[position]["positionText"]==row["positionText"]]
                if len(status_matches)==1:candidates=status_matches
            if len(candidates)!=1:
                result["unresolved"].append({**row,"candidateCount":len(candidates)});continue
            position=candidates[0];matched.add(position);expected_row=expected[position]
            expected_position=expected_row["positionText"]
            actual_position=row["positionText"]
            position_matches=actual_position==expected_position or ({actual_position,expected_position}<= {"DSQ","DQ","EX"})
            points_match=Decimal(row["pointsText"])==Decimal(expected_row["pointsText"])
            comparison={identity:expected_row[identity],"name":row["name"],"publishedPosition":actual_position,"publishedPoints":row["pointsText"],"importedPosition":expected_position,"importedPoints":expected_row["pointsText"],"status":"pass" if points_match and position_matches else "conflict"}
            differences=[]
            if not position_matches:differences.append("published-rank-disagreement")
            if not points_match:
                published=Decimal(row["pointsText"])
                differences.append("display-rounding-or-precision" if Decimal(expected_row["pointsText"]).quantize(Decimal(1).scaleb(published.as_tuple().exponent))==published else "points-disagreement")
            comparison["differenceTypes"]=differences
            if "engineManufacturerId" in expected_row:comparison["engineManufacturerId"]=expected_row["engineManufacturerId"]
            result["rows"].append(comparison)
            if comparison["status"]=="conflict":result["conflicts"].append(comparison)
        result["notPublished"]=[{identity:r[identity],"points":r["points"],"position":r["positionText"]} for position,r in enumerate(expected) if position not in matched]
        result["verifiedRows"]=sum(r["status"]=="pass" for r in result["rows"])
        result["status"]="conflict" if result["conflicts"] else "partial-unresolved" if result["unresolved"] else "pass-published-rows"
        result["coverageNote"]="Only rows actually published and parsed on this official page; notPublished entries remain unverified."
    except Exception as error:
        result["error"]=type(error).__name__+": "+str(error)
    return result


def audit_fia(index):
    results=[]
    try:
        from pypdf import PdfReader
    except ImportError as error:
        return [{"year":2026,"kind":"fia-documents","status":"parse-unavailable","error":str(error)}]
    season=json.loads((ROOT/"public/data/seasons/2026.json").read_text(encoding="utf8"))
    # These archived documents describe Singapore, not whichever round is latest.
    singapore=next(r for r in season["races"] if r["id"]==1166)
    singapore_standings=next(r for r in season["roundStandings"] if r["raceId"]==1166)
    drivers={r["id"]:r for r in index["drivers"]}
    entrant_constructor={r["entrant"]:r["constructorId"] for race in season["races"] for r in race["results"] if r.get("entrant")}
    for url,label in ((FIA_POINTS,"doc91-championship-points"),(FIA_RESULT,"doc90-final-race-classification")):
        path=CACHE/("2026-singapore-"+label+".pdf")
        entry={"year":2026,"kind":label,"sourceUrl":url,"cacheFile":str(path.relative_to(ROOT)).replace("\\","/"),"rows":[],"unresolved":[],"conflicts":[]}
        try:
            raw=download(url,path);entry["sha256"]=hashlib.sha256(raw).hexdigest()
            reader=PdfReader(path)
            page_texts=[page.extract_text() for page in reader.pages]
            (path.with_suffix(".txt")).write_text("\n\n".join(page_texts),encoding="utf8")
            if label.startswith("doc91"):
                for page_number,text in enumerate(page_texts,1):
                    extracted=[]
                    if "DRIVER TOTAL" in text:
                        extracted=[("drivers",m.group(1),m.group(2),m.group(3)) for m in re.finditer(r"(?m)^\s*(\d{1,2})\s+([A-Z]\.\s+[A-Z][A-Z -]+?)\s+(\d+(?:\.\d+)?)(?:\s|$)",text)]
                    elif "ENTRANT TOTAL" in text:
                        for entrant in entrant_constructor:
                            pattern=r"(?m)^\s*(\d{1,2})\s+"+entrant_pattern(entrant)+r"\s+(\d+(?:\.\d+)?)"
                            for match in re.finditer(pattern,text,re.I):extracted.append(("constructors",match.group(1),entrant,match.group(2)))
                    for kind,position,name,score in extracted:
                        position=int(position)
                        expected=singapore_standings["driverStandings" if kind=="drivers" else "constructorStandings"]
                        if kind=="drivers":
                            candidates=[r for r in expected if norm(name.split(".",1)[-1])==norm(drivers[r["driverId"]]["name"].split(" ",1)[-1])]
                            # Family names with particles, and known full abbreviated names.
                            if not candidates:candidates=[r for r in expected if norm(drivers[r["driverId"]]["name"]).removesuffix("jr").endswith(norm(name.split(".",1)[-1]))]
                        else:
                            team=entrant_constructor.get(name)
                            if not team:
                                team=next((value for entrant,value in entrant_constructor.items() if norm(entrant)==norm(name)),None)
                            candidates=[r for r in expected if r["constructorId"]==team]
                        if len(candidates)!=1:entry["unresolved"].append({"position":position,"name":name,"points":score,"page":page_number});continue
                        imported=candidates[0];identity="driverId" if kind=="drivers" else "constructorId"
                        passed=imported["position"]==position and Decimal(imported["pointsText"])==Decimal(score)
                        row={"kind":kind,identity:imported[identity],"name":name,"publishedPosition":position,"publishedPoints":score,"importedPosition":imported["position"],"importedPoints":imported["pointsText"],"page":page_number,"status":"pass" if passed else "conflict"}
                        entry["rows"].append(row)
                        if not passed:entry["conflicts"].append(row)
                entry["expectedRows"]=len(singapore_standings["driverStandings"])+len(singapore_standings["constructorStandings"])
                entry["status"]="conflict" if entry["conflicts"] else "pass" if len(entry["rows"])==entry["expectedRows"] and not entry["unresolved"] else "partial-unresolved"
                entry["notice"]="Document includes a note about Audi notice of intention to appeal against Italian GP Stewards' Document 69; classification is as published on 2026-10-11."
            else:
                race=singapore
                cars={int(r["driverNumber"]):r for r in race["results"]}
                text=page_texts[-1].split("FASTEST LAP")[0]
                in_nc=False;lines=text.splitlines()
                for line_number,line in enumerate(lines):
                    if "NOT CLASSIFIED" in line:in_nc=True;continue
                    pattern=r"^\s*(\d+)\s+([A-Za-z][A-Za-z ]+)\s*$" if in_nc else r"^\s*(\d+)\s+(\d+)\s+([A-Za-z][A-Za-z ]+)\s*$"
                    match=re.match(pattern,line)
                    if not match:continue
                    if in_nc:car,name=match.groups();position=None
                    else:position,car,name=match.groups();position=int(position)
                    car=int(car);imported=cars.get(car)
                    if imported is None:entry["unresolved"].append({"carNumber":car,"name":name});continue
                    body=lines[line_number+1].strip() if line_number+1<len(lines) else ""
                    entrant=imported["entrant"] or ""
                    detail=re.match(entrant_pattern(entrant)+r"\s+(\d+)\s+(.+)",body,re.I)
                    if not detail:entry["unresolved"].append({"carNumber":car,"name":name,"reason":"Entrant/laps line not parsed"});continue
                    laps=int(detail.group(1));score=detail.group(2).split()[-1] if position is not None and position<=10 else "0"
                    passed=position==imported["position"] and laps==imported["laps"] and Decimal(score)==Decimal(imported["pointsText"] or "0")
                    comparison={"driverId":imported["driverId"],"name":name,"publishedPosition":position,"publishedPoints":score,"publishedLaps":laps,"importedPosition":imported["position"],"importedPoints":imported["pointsText"],"importedLaps":imported["laps"],"status":"pass" if passed else "conflict"}
                    entry["rows"].append(comparison)
                    if not passed:entry["conflicts"].append(comparison)
                entry["expectedRows"]=len(race["results"])
                entry["status"]="conflict" if entry["conflicts"] else "pass" if len(entry["rows"])==entry["expectedRows"] and not entry["unresolved"] else "partial-unresolved"
                entry["note"]="Final race positions, car identities, lap counts and awarded points compared. Grid, gaps and all steward decisions are outside this check."
        except Exception as error:
            entry["status"]="access-or-parse-failed";entry["error"]=type(error).__name__+": "+str(error)
        results.append(entry)
    return results


def audit_usgp_2026():
    """Compare independently transcribed FIA documents, preserving their hashes and scope."""
    directory=ROOT/"research/usgp-2026"
    from usgp_review import load_review
    review=load_review()
    season=json.loads((ROOT/"public/data/seasons/2026.json").read_text(encoding="utf8"))
    race=next(r for r in season["races"] if r["id"]==1167)
    standing=next(r for r in season["roundStandings"] if r["raceId"]==1167)
    sources={s["id"]:s for s in review["sources"]}
    entries=[]
    groups=[("fia-doc57","final-race-classification","美国站 · 正赛最终分类",review["raceResults"],race["results"],"driverId",[("position","position"),("laps","laps"),("points","points"),("constructorId","constructorId")]),
            ("fia-doc43","qualifying","美国站 · 排位最终分类",review["qualifying"],race["qualifyingResults"],"driverId",[("position","position"),("q1","q1"),("q2","q2"),("q3","q3")]),
            ("fia-doc50","starting-grid","美国站 · 正式发车位",review["startingGrid"],race["results"],"driverId",[("position","grid")]),
            ("fia-doc58","wdc","美国站后 · WDC",review["driverStandings"],standing["driverStandings"],"driverId",[("position","position"),("points","points")]),
            ("fia-doc58","wcc","美国站后 · WCC",review["constructorStandings"],standing["constructorStandings"],"constructorId",[("position","position"),("points","points")])]
    for source_id,kind,title,published,imported,identity,fields in groups:
        source=sources[source_id]
        path=directory/source["cachedFile"]
        assert hashlib.sha256(path.read_bytes()).hexdigest()==source["sha256"],f"Changed official document: {path}"
        entry={"year":2026,"raceId":1167,"cutoff":"2026-10-25","kind":"usgp-2026-"+kind,"title":title,"sourceUrl":source["url"],"sha256":source["sha256"],"documentNumber":source["documentNumber"],"pages":source["dataPages"],"expectedRows":len(published),"rows":[],"conflicts":[],"unresolved":[],"notice":"FIA Doc58 retains Audi's Italian GP Doc69 appeal-intention qualification; no appeal outcome is inferred."}
        by_id={r[identity]:r for r in imported}
        for expected in published:
            actual=by_id.get(expected[identity])
            if actual is None:
                entry["unresolved"].append(expected);continue
            differences=[]
            for key,target in fields:
                lhs,rhs=expected.get(key),actual.get(target)
                if kind=="starting-grid" and expected.get("startType")=="pit_lane":
                    agrees=actual.get("gridText") in ("PL","PIT","PIT LANE")
                else:
                    agrees=(lhs or None)==(rhs or None)
                if not agrees:differences.append({"field":key,"published":lhs,"imported":rhs})
            row={identity:expected[identity],"name":expected.get("driverName",expected[identity]),"publishedPosition":expected["position"],"importedPosition":actual.get("grid" if kind=="starting-grid" else "position"),"publishedPoints":expected.get("points"),"importedPoints":actual.get("points"),"differences":differences,"status":"conflict" if differences else "pass"}
            entry["rows"].append(row)
            if differences:entry["conflicts"].append(row)
        entry["status"]="conflict" if entry["conflicts"] else "partial-unresolved" if entry["unresolved"] else "pass"
        entries.append(entry)
    return entries


def run(start=1950,end=2025):
    index=json.loads((ROOT/"public/data/index.json").read_text(encoding="utf8"))
    tables,_=read_tables(ROOT/"research/upstream"/f"f1db-v{VERSION}-csv.zip")
    engines={r["id"]:r["name"] for r in tables["engine-manufacturers"]}
    jobs=[(year,kind) for year in range(start,end+1) for kind in ("drivers","constructors") if kind=="drivers" or year>=1958]
    with ThreadPoolExecutor(max_workers=2) as pool:
        entries=list(pool.map(lambda job:audit_html(*job,index,engines),jobs))
    entries.extend(audit_fia(index))
    entries.extend(audit_usgp_2026())
    statuses={status:sum(e["status"]==status for e in entries) for status in sorted({e["status"] for e in entries})}
    categories={category:sum(category in row.get("differenceTypes",[]) for entry in entries for row in entry["conflicts"]) for category in ("published-rank-disagreement","display-rounding-or-precision","points-disagreement")}
    report={"sourceVersion":"F1DB v"+VERSION,"verifiedAt":datetime.now(timezone.utc).isoformat(),"method":"Compare every extractable official annual standings row by identity, published position and decimal points. Source pages may omit non-scoring or excluded entrants. No imported base data is overwritten.","scope":{"annualWDC":[start,end],"annualWCC":[max(1958,start),end],"2026":"FIA Singapore Doc91 standings and Doc90 race positions/laps/points"},"summary":{"pages":len(entries),"statuses":statuses,"passedRows":sum(sum(r["status"]=="pass" for r in e["rows"]) for e in entries),"conflictRows":sum(len(e["conflicts"]) for e in entries),"unresolvedRows":sum(len(e["unresolved"]) for e in entries),"differenceTypes":categories,"notPublishedRows":sum(len(e.get("notPublished",[])) for e in entries)},
        "interpretationNotes":["A source disagreement is not automatically an error in either source. Historical ties, eligibility and rounding need era-specific interpretation.","1953 Fangio: official annual web table publishes 27.5; pinned F1DB publishes 28. Preserved as a substantive point disagreement requiring historical rule verification.","1979 Brabham: official annual web table labels its 7-point entry Brabham Ford; F1DB assigns that standing to Brabham/Alfa Romeo. Identity/engine label remains unresolved.","1998: official web table includes six zero-point drivers missing from F1DB's annual standing table. Their individual race results still exist in the base archive.","FIA 2026 Singapore Doc91 includes an Audi appeal-intention note concerning Italian GP Document 69; the audit reflects the published 11 October classification."],
        "identityAliases":DRIVER_ALIASES,"entries":entries,"licenseNote":"Official pages/PDFs are verification sources with their own terms, not included in the CC BY F1DB export."}
    report["scope"]["2026"]="Archived Singapore Doc90/91 plus United States Doc57 race, Doc43 qualifying, Doc50 grid and Doc58 championship points; each compared to its own round."
    report["interpretationNotes"].append("US GP Doc58 standings retain Audi's Italian GP Doc69 appeal-intention note. WDC and WCC are not yet confirmed. Other rounds are not independently audited by this check.")
    for path in (ROOT/"research/official-audit.json",ROOT/"public/data/official-audit.json"):
        path.write_text(json.dumps(report,ensure_ascii=False,separators=(",",":")),encoding="utf8")
    print(json.dumps(report["summary"],ensure_ascii=False),flush=True)


if __name__=="__main__":
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument("--start",type=int,default=1950);parser.add_argument("--end",type=int,default=2025)
    args=parser.parse_args();run(args.start,args.end)

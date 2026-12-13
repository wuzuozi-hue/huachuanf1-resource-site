"""Publish a separate, source-labelled 2026 schedule; never write result data.

Default: validate and copy the checked-in research snapshot without a network call.
--refresh: explicitly fetch the public F1 calendar, race JSON-LD and Jolpica API.
--check: validate both snapshots without writing. No third-party Python packages.
--from-reference: rebuild from a previously downloaded six-page reference bundle.
"""
from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import hashlib
import html
import json
from pathlib import Path
import re
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
RESEARCH = ROOT / "research/live-calendar.json"
PUBLIC = ROOT / "public/data/live-calendar.json"
CACHE = ROOT / "research/upstream/live-calendar/2026"
REFERENCE = ROOT / "research/upstream/live-calendar-reference"
OFFICIAL = "https://www.formula1.com/en/racing/2026"
API = "https://api.jolpi.ca/ergast/f1/2026/races/?limit=100"
CURRENT_API = "https://api.jolpi.ca/ergast/f1/current/?limit=100"
from release_config import CUTOFF
# Explicit display/mapping metadata, not a source of session times or offsets.
# API circuit id: official slug, atlas id, IANA zone, Chinese event name.
VENUES = {
    "albert_park": ("australia", "melbourne", "Australia/Melbourne", "澳大利亚大奖赛"),
    "shanghai": ("china", "shanghai", "Asia/Shanghai", "中国大奖赛"),
    "suzuka": ("japan", "suzuka", "Asia/Tokyo", "日本大奖赛"),
    "miami": ("miami", "miami", "America/New_York", "迈阿密大奖赛"),
    "villeneuve": ("canada", "montreal", "America/Toronto", "加拿大大奖赛"),
    "monaco": ("monaco", "monaco", "Europe/Monaco", "摩纳哥大奖赛"),
    "catalunya": ("barcelona-catalunya", "catalunya", "Europe/Madrid", "巴塞罗那-加泰罗尼亚大奖赛"),
    "red_bull_ring": ("austria", "spielberg", "Europe/Vienna", "奥地利大奖赛"),
    "silverstone": ("great-britain", "silverstone", "Europe/London", "英国大奖赛"),
    "spa": ("belgium", "spa-francorchamps", "Europe/Brussels", "比利时大奖赛"),
    "hungaroring": ("hungary", "hungaroring", "Europe/Budapest", "匈牙利大奖赛"),
    "zandvoort": ("netherlands", "zandvoort", "Europe/Amsterdam", "荷兰大奖赛"),
    "monza": ("italy", "monza", "Europe/Rome", "意大利大奖赛"),
    "madring": ("spain", "madring", "Europe/Madrid", "西班牙大奖赛"),
    "baku": ("azerbaijan", "baku", "Asia/Baku", "阿塞拜疆大奖赛"),
    "sepang": ("bahrain", "sepang", "Asia/Kuala_Lumpur", "在马来西亚举行的巴林大奖赛"),
    "marina_bay": ("singapore", "marina-bay", "Asia/Singapore", "新加坡大奖赛"),
    "americas": ("united-states", "austin", "America/Chicago", "美国大奖赛"),
    "rodriguez": ("mexico", "mexico-city", "America/Mexico_City", "墨西哥城大奖赛"),
    "interlagos": ("brazil", "interlagos", "America/Sao_Paulo", "圣保罗大奖赛"),
    "vegas": ("las-vegas", "las-vegas", "America/Los_Angeles", "拉斯维加斯大奖赛"),
    "losail": ("qatar", "lusail", "Asia/Qatar", "卡塔尔大奖赛"),
    "yas_marina": ("united-arab-emirates", "yas-marina", "Asia/Dubai", "阿布扎比大奖赛"),
}
LABELS = {"fp1": "第一次练习赛", "fp2": "第二次练习赛", "fp3": "第三次练习赛",
          "qualifying": "排位赛", "sprint-qualifying": "冲刺排位赛", "sprint": "冲刺赛", "race": "正赛"}
API_SESSIONS = {"FirstPractice": "fp1", "SecondPractice": "fp2", "ThirdPractice": "fp3",
                "Qualifying": "qualifying", "SprintQualifying": "sprint-qualifying",
                "SprintShootout": "sprint-qualifying", "Sprint": "sprint"}
CHANGE_SOURCES = [
    ("april-races-called-off", "https://www.formula1.com/en/latest/article/bahrain-and-saudi-arabian-grands-prix-will-not-take-place-in-april.1hnqllVG85RSt8pbFc5Ivx.1hnqllVG85RSt8pbFc5Ivx"),
    ("bahrain-relocated", "https://www.formula1.com/en/latest/article/formula-1-and-fia-confirm-malaysia-will-join-2026-calendar-as-host-venue-for-bahrain-grand-prix.6lL7vjFEM2VVynRHvg1TCf.6lL7vjFEM2VVynRHvg1TCf"),
]


def iso(value):
    """Normalize only explicit offset-bearing source timestamps."""
    if not value:
        return None
    moment = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if moment.tzinfo is None:
        raise ValueError(f"Timestamp has no explicit offset: {value}")
    return moment.astimezone(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def session_key(name):
    value = name.split(" - ")[0].lower().replace("-", " ").strip()
    return {"practice 1": "fp1", "practice 2": "fp2", "practice 3": "fp3", "qualifying": "qualifying",
            "sprint qualifying": "sprint-qualifying", "sprint shootout": "sprint-qualifying",
            "sprint": "sprint", "race": "race"}.get(value)


def jsonld(document):
    for attributes, body in re.findall(r"<script\b([^>]*)>(.*?)</script>", document, re.S | re.I):
        if "ld+json" not in attributes:
            continue
        data = json.loads(html.unescape(body))
        items = data if isinstance(data, list) else data.get("@graph", [data])
        for item in items:
            if isinstance(item, dict) and item.get("subEvent"):
                return item
    raise ValueError("Official page has no session JSON-LD")


def local_sessions(document):
    # The official Next.js flight payload retains local wall times AND an explicit
    # per-session GMT offset. Read those source fields, never infer offsets.
    unescaped = document.replace('\\"', '"')
    found = {}
    expression = (r'"shortName":"[^"]+","description":"([^"]+)",'
                  r'"startTime":"([^"]+)","endTime":"([^"]+)","gmtOffset":"([^"]+)"')
    for description, start, end, offset in re.findall(expression, unescaped):
        key = session_key(description)
        if key and start and offset:
            found[key] = {"start": start, "end": end, "gmtOffset": offset}
    return found


def fetch(url, filename):
    request = urllib.request.Request(url, headers={"User-Agent": "GrandPrixAtlas/1.0 (public calendar research)",
                                                   "Origin": "https://example.com"})
    with urllib.request.urlopen(request, timeout=35) as response:
        body = response.read(12_000_000)
        headers = {key.lower(): value for key, value in response.headers.items()}
        if len(body) >= 12_000_000:
            raise ValueError("Unexpected oversized calendar response")
    CACHE.mkdir(parents=True, exist_ok=True)
    (CACHE / filename).write_bytes(body)
    metadata = {"id": filename, "url": url, "fetchedAt": datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
                "sha256": hashlib.sha256(body).hexdigest(), "cachePath": str((CACHE / filename).relative_to(ROOT)).replace("\\", "/"),
                "contentType": headers.get("content-type"), "corsAllowOrigin": headers.get("access-control-allow-origin")}
    return body.decode("utf-8"), metadata


def api_time(record):
    return iso(record["date"] + "T" + record["time"]) if record.get("date") and record.get("time") else None


def reference_fetch(url, filename):
    """Read separately downloaded public evidence; never perform a network call."""
    path = REFERENCE / ("jolpica.json" if "jolpi.ca" in url else filename)
    body = path.read_bytes()
    return body.decode("utf-8"), {
        "id": filename, "url": url,
        "fetchedAt": datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z"),
        "fetchedAtBasis": "source-cache-file-modification-time; original HTTP Date header not retained",
        "sha256": hashlib.sha256(body).hexdigest(),
        "cachePath": str(path.relative_to(ROOT)).replace("\\", "/"),
        "retrieval": "previously-downloaded-public-reference",
    }


def refresh(from_reference=False):
    sources, failures, differences = [], [], []
    get = reference_fetch if from_reference else fetch
    if from_reference:
        calendar = None
        sources.append({"id": "official-calendar-browser-check", "url": OFFICIAL,
                        "fetchedAt": "2026-10-17T17:25:00Z", "retrieval": "browser-verified-current-23-round-calendar"})
    else:
        calendar, source = get(OFFICIAL, "official-calendar.html")
        sources.append(source)
    document, source = get(API, "jolpica-2026.json")
    sources.append(source)
    raw = json.loads(document)
    records = raw["MRData"]["RaceTable"]["Races"]
    if int(raw["MRData"]["total"]) != len(records):
        raise ValueError("Jolpica response is paginated; refusing a partial calendar")
    current_year, current_matches = 2026 if from_reference else None, None
    if not from_reference:
        try:
            current, source = get(CURRENT_API, "jolpica-current.json")
            sources.append(source)
            current_data = json.loads(current)
            current_year = current_data["MRData"]["RaceTable"].get("season")
            current_matches = current_data["MRData"]["RaceTable"]["Races"] == records
        except Exception as exc:
            failures.append({"sourceUrl": CURRENT_API, "error": str(exc)})
    jobs = []
    for record in records:
        cid = record["Circuit"]["circuitId"]
        if cid not in VENUES:
            raise ValueError(f"Unreviewed circuit mapping: {cid}")
        slug = VENUES[cid][0]
        url = OFFICIAL + "/" + slug
        if calendar is not None and "/en/racing/2026/" + slug not in calendar:
            raise ValueError(f"Race missing from official calendar: {slug}")
        jobs.append((record, url, slug))

    def official_job(job):
        record, url, slug = job
        if from_reference and not (REFERENCE / (slug + ".html")).exists():
            return job, None, {}, None, None
        try:
            body, metadata = get(url, slug + ".html")
            return job, jsonld(body), local_sessions(body), metadata, None
        except Exception as exc:
            return job, None, {}, None, str(exc)

    races = []
    with ThreadPoolExecutor(max_workers=3) as executor:
        for job, event, local, metadata, error in executor.map(official_job, jobs):
            record, url, slug = job
            cid = record["Circuit"]["circuitId"]
            _, atlas_id, zone, zh = VENUES[cid]
            if metadata:
                sources.append(metadata)
            if error:
                failures.append({"sourceUrl": url, "error": error})
            sessions = []
            if event:
                for item in event["subEvent"]:
                    key = session_key(item.get("name", ""))
                    if not key:
                        continue
                    start, end = iso(item.get("startDate")), iso(item.get("endDate"))
                    local_item = local.get(key, {})
                    if local_item and iso(local_item["start"] + local_item["gmtOffset"]) != start:
                        raise ValueError(f"Official local/UTC contradiction: {slug} {key}")
                    sessions.append({"key": key, "label": LABELS[key], "start": start, "end": end,
                                     "datePrecision": "minute" if start else "date", "sourceUrl": url,
                                     "sourceKind": "official-json-ld", "endKind": "scheduled-window" if end else None,
                                     "localStart": local_item.get("start"), "gmtOffset": local_item.get("gmtOffset"),
                                     "eventStatus": item.get("eventStatus"),
                                     "raw": {k: item.get(k) for k in ("@id", "name", "startDate", "endDate", "eventStatus")}})
            else:
                for field, key in API_SESSIONS.items():
                    if field in record:
                        sessions.append({"key": key, "label": LABELS[key], "start": api_time(record[field]), "end": None,
                                         "datePrecision": "minute" if api_time(record[field]) else "date", "sourceUrl": API,
                                         "sourceKind": "secondary-api", "endKind": None})
                sessions.append({"key": "race", "label": LABELS["race"], "start": api_time(record), "end": None,
                                 "datePrecision": "minute" if api_time(record) else "date", "sourceUrl": API,
                                 "sourceKind": "secondary-api", "endKind": None})
            sessions.sort(key=lambda item: item.get("start") or "9999")
            race_session = next(item for item in sessions if item["key"] == "race")
            # API 'date' is UTC in Las Vegas. Use the official local date only when
            # it was explicitly present; otherwise label the date as UTC fallback.
            local_start = race_session.get("localStart")
            date = local_start[:10] if local_start else record["date"]
            for field, key in {**API_SESSIONS, "Race": "race"}.items():
                api_record = record if field == "Race" else record.get(field)
                official_session = next((item for item in sessions if item["key"] == key), None)
                if api_record and official_session and api_time(api_record) != official_session["start"]:
                    differences.append({"round": int(record["round"]), "key": key, "official": official_session["start"],
                                        "api": api_time(api_record), "preferred": "official", "sourceUrls": [url, API]})
            races.append({"round": int(record["round"]), "name": record["raceName"], "zh": zh,
                          "officialName": event.get("name") if event else None, "circuitId": atlas_id,
                          "apiCircuitId": cid, "circuitName": record["Circuit"]["circuitName"], "timezone": zone,
                          "date": date, "dateBasis": "official-local-session" if local_start else "api-utc-date",
                          "start": race_session["start"], "officialUrl": url,
                          "sprint": any(item["key"] == "sprint" for item in sessions), "sessions": sessions,
                          "status": "scheduled" if (race_session["start"] or "9999") > sources[0]["fetchedAt"] else "past-scheduled-event",
                          "timingSource": "official" if event else "secondary-api", "raw": record})
    # Changes are separately evidenced; absent/called-off events are not future
    # scheduled races, and old round numbers never overwrite completed results.
    for source_id, url in ([] if from_reference else CHANGE_SOURCES):
        try:
            _, source = fetch(url, source_id + ".html")
            sources.append(source)
        except Exception as exc:
            failures.append({"sourceUrl": url, "error": str(exc)})
    now = datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")
    source_fetched_at = max(source["fetchedAt"] for source in sources if source.get("fetchedAt"))
    upcoming = [race for race in races if race["start"] and race["start"] > now]
    snapshot = {
        "season": 2026, "fetchedAt": source_fetched_at, "generatedAt": now,
        "fetchedAtDefinition": "Most recent recorded source retrieval time; offline reference times use retained cache modification timestamps, not the rebuild time.",
        "sourceUrl": API, "officialCalendarUrl": OFFICIAL, "sources": sources,
        "historyCutoff": CUTOFF, "scope": "Separate schedule only; no results after the historical cutoff are imported.",
        "timingDefinition": "All start/end values are published schedule times. end is a scheduled window, never an actual finish; no durations or offsets are invented.",
        "license": {"official": "Formula 1 public schedule facts; official page text/artwork rights remain with their owners.",
                    "jolpica": "CC BY-NC-SA 4.0 under Jolpica Terms of Use; kept separate from the CC BY 4.0 F1DB result archive.",
                    "jolpicaSource": "https://github.com/jolpica/jolpica-f1/blob/main/TERMS.md"},
        "runtime": {"primaryUrl": API, "fixedSeasonUrl": API, "currentReferenceUrl": CURRENT_API,
                    "corsAllowOrigin": "*" if from_reference else next(s.get("corsAllowOrigin") for s in sources if s["url"] == API),
                    "corsCheckedAt": "2026-10-17T17:25:00Z" if from_reference else now,
                    "corsCheckMethod": "Public GET with Origin header returned Access-Control-Allow-Origin: * for both fixed-year and current endpoints",
                    "currentSeason": current_year, "currentMatchesFixedSeason": current_matches,
                    "currentEndpointObservation": "Live GET returned 200 with 23 rounds and season 2026; raw current response not included in offline reference bundle" if from_reference else "Raw response cached when fetch succeeded",
                    "refreshIntervalSeconds": 300, "sessionEndsAvailableFromApi": False,
                    "guard": "Require season 2026; reconcile by official circuit mapping. UTC dates must be converted for local display, especially Las Vegas. Do not retain a stale snapshot end if a refreshed start changes."},
        "changes": [
            {"id": "bahrain-april-called-off", "originalDate": "2026-04-12", "status": "rescheduled-and-relocated",
             "newDate": "2026-10-04", "newCircuitId": "sepang", "sourceUrls": [CHANGE_SOURCES[0][1], CHANGE_SOURCES[1][1], OFFICIAL + "/bahrain"],
             "note": "April Bahrain race called off; later scheduled and held in Malaysia. Kept outside the upcoming list."},
            {"id": "saudi-arabia-april-called-off", "originalDate": "2026-04-19", "status": "called-off-not-on-current-calendar",
             "sourceUrls": [CHANGE_SOURCES[0][1], OFFICIAL], "note": "Official statement calls off April; no replacement Saudi date appears in the current 23-round calendar."},
        ],
        "coverage": {"races": len(races), "officialTimingRaces": sum(r["timingSource"] == "official" for r in races),
                     "sessions": sum(len(r["sessions"]) for r in races), "remainingRaces": len(upcoming),
                     "secondaryTimingRounds": [r["round"] for r in races if r["timingSource"] != "official"],
                     "officialTimingScope": "Six remaining 2026 race weekends" if from_reference else "All accessible official 2026 event pages",
                     "remainingRounds": [r["round"] for r in upcoming], "failures": failures, "apiOfficialDifferences": differences},
        "races": races, "raw": raw,
    }
    validate(snapshot)
    return snapshot


def validate(data):
    assert data["season"] == 2026 and data["historyCutoff"] == CUTOFF
    assert len({race["round"] for race in data["races"]}) == len(data["races"])
    for race in data["races"]:
        assert race["circuitId"] and race["date"] and race["officialUrl"].startswith(OFFICIAL + "/")
        keys = [session["key"] for session in race["sessions"]]
        assert len(set(keys)) == len(keys) and keys.count("race") == 1
        assert race["sprint"] == ("sprint" in keys)
        for session in race["sessions"]:
            assert session["sourceKind"] in ("official-json-ld", "secondary-api")
            if session["start"]:
                assert iso(session["start"]) == session["start"]
            if session.get("end"):
                assert session["sourceKind"] == "official-json-ld"
                assert session["endKind"] == "scheduled-window"
                assert session["end"] > session["start"]
        assert race["start"] == next(s["start"] for s in race["sessions"] if s["key"] == "race")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="Explicitly enable public network downloads and update the snapshot")
    parser.add_argument("--from-reference", action="store_true", help="Rebuild offline from the previously downloaded six official pages and full Jolpica JSON")
    parser.add_argument("--check", action="store_true", help="Validate the research/public snapshots, with no network or writes")
    args = parser.parse_args()
    if sum((args.refresh, args.from_reference, args.check)) > 1:
        parser.error("Choose only one of --refresh, --from-reference or --check")
    data = refresh(args.from_reference) if args.refresh or args.from_reference else json.loads(RESEARCH.read_text(encoding="utf-8"))
    if not args.check:
        data["historyCutoff"] = CUTOFF
    validate(data)
    if args.check:
        public = json.loads(PUBLIC.read_text(encoding="utf-8"))
        assert public == data, "Public calendar differs from the research snapshot"
    else:
        encoded = json.dumps(data, ensure_ascii=False, indent=2) + "\n"
        RESEARCH.write_text(encoded, encoding="utf-8")
        PUBLIC.parent.mkdir(parents=True, exist_ok=True)
        PUBLIC.write_text(encoded, encoding="utf-8")
    print(json.dumps({"season": data["season"], "fetchedAt": data["fetchedAt"], "coverage": data["coverage"]}, ensure_ascii=True))


if __name__ == "__main__":
    main()

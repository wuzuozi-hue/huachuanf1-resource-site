"""Prepare location-based race identities and source-provided country flag SVGs.

Flags retain their original vector artwork; the race colour treatments and
short Chinese captions are original editorial design, not official branding.
"""
from __future__ import annotations

import hashlib
import json
import urllib.request
import xml.etree.ElementTree as ET
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
AS_OF = "2026-10-22"
ROWS = [
    ("melbourne", "au", "AUS", "澳大利亚", "墨尔本", "MELBOURNE", "Australian Grand Prix", "#D5AE67", "#12242C", "coastal", "公园绿意，南半球启程"),
    ("shanghai", "cn", "CHN", "中国", "上海", "SHANGHAI", "Chinese Grand Prix", "#D94A43", "#201A24", "city-grid", "申城天际，速度新章"),
    ("suzuka", "jp", "JPN", "日本", "铃鹿", "SUZUKA", "Japanese Grand Prix", "#E45A64", "#231D2B", "classic", "八字交错，匠心赛道"),
    ("miami", "us", "USA", "美国", "迈阿密", "MIAMI", "Miami Grand Prix", "#64C9C2", "#122730", "coastal", "海岸光影，热带节拍"),
    ("montreal", "ca", "CAN", "加拿大", "蒙特利尔", "MONTREAL", "Canadian Grand Prix", "#DA525C", "#20212B", "harbor", "河岛之间，枫叶飞驰"),
    ("monaco", "mc", "MCO", "摩纳哥", "蒙特卡洛", "MONTE CARLO", "Monaco Grand Prix", "#C6AE7E", "#182631", "harbor", "港湾曲线，城中传奇"),
    ("catalunya", "es", "ESP", "西班牙", "蒙特梅洛", "BARCELONA", "Barcelona-Catalunya Grand Prix", "#D9AD64", "#29252A", "coastal", "地中海岸，竞速回响"),
    ("spielberg", "at", "AUT", "奥地利", "施皮尔贝格", "SPIELBERG", "Austrian Grand Prix", "#D95C62", "#172927", "alpine", "山峦起伏，红牛主场"),
    ("silverstone", "gb", "GBR", "英国", "银石", "SILVERSTONE", "British Grand Prix", "#95A6C9", "#172131", "classic", "英伦极速，赛车原乡"),
    ("spa-francorchamps", "be", "BEL", "比利时", "斯帕弗朗科尔尚", "SPA-FRANCORCHAMPS", "Belgian Grand Prix", "#D3B878", "#172724", "alpine", "阿登森林，弯道史诗"),
    ("hungaroring", "hu", "HUN", "匈牙利", "莫焦罗德", "BUDAPEST", "Hungarian Grand Prix", "#BCA479", "#24272A", "classic", "盛夏山谷，弯道连绵"),
    ("zandvoort", "nl", "NLD", "荷兰", "赞德沃特", "ZANDVOORT", "Dutch Grand Prix", "#E49C58", "#23252B", "coastal", "北海沙丘，橙色浪潮"),
    ("monza", "it", "ITA", "意大利", "蒙扎", "MONZA", "Italian Grand Prix", "#D95557", "#231C22", "tricolor", "速度圣殿，跃马热土"),
    ("madring", "es", "ESP", "西班牙", "马德里", "MADRID", "Spanish Grand Prix", "#CFA968", "#29232A", "city-grid", "马德里，都市新节奏"),
    ("baku", "az", "AZE", "阿塞拜疆", "巴库", "BAKU", "Azerbaijan Grand Prix", "#72B8C7", "#172837", "city-grid", "古城与海，长直道回响"),
    ("sepang", "my", "MYS", "马来西亚", "雪邦", "SEPANG", "Bahrain Grand Prix in Malaysia", "#D5B471", "#202632", "coastal", "热带赛道，再赴雪邦"),
    ("marina-bay", "sg", "SGP", "新加坡", "新加坡", "SINGAPORE", "Singapore Grand Prix", "#E76D6C", "#192232", "night", "滨海夜色，狮城竞速"),
    ("austin", "us", "USA", "美国", "奥斯汀", "AUSTIN", "United States Grand Prix", "#DD5C5A", "#152235", "lone-star", "孤星之州，美式竞速"),
    ("mexico-city", "mx", "MEX", "墨西哥", "墨西哥城", "MEXICO CITY", "Mexico City Grand Prix", "#6EC49A", "#17292B", "tricolor", "高原之上，三色热浪"),
    ("interlagos", "br", "BRA", "巴西", "圣保罗", "SAO PAULO", "São Paulo Grand Prix", "#D7C368", "#182A27", "tricolor", "英特拉格斯，绿金律动"),
    ("las-vegas", "us", "USA", "美国", "拉斯维加斯", "LAS VEGAS", "Las Vegas Grand Prix", "#B2A2D7", "#211A32", "night", "长街流光，沙漠不夜城"),
    ("lusail", "qa", "QAT", "卡塔尔", "卢赛尔", "LUSAIL", "Qatar Grand Prix", "#CA8D9F", "#301E2B", "desert", "沙漠暮色，灯下极速"),
    ("yas-marina", "ae", "ARE", "阿联酋", "阿布扎比", "ABU DHABI", "Abu Dhabi Grand Prix", "#74C4C6", "#132C32", "harbor", "亚斯港湾，暮色终章"),
]


def main() -> None:
    calendar = json.loads((ROOT / "public/data/live-calendar.json").read_text("utf-8"))
    circuits = {c["id"]: c for c in json.loads((ROOT / "public/data/index.json").read_text("utf-8"))["circuits"]}
    official = {r["circuitId"]: r["officialUrl"] for r in calendar["races"]}
    previous_identity_path = ROOT / "src/race-identity.json"
    previous_identities = json.loads(previous_identity_path.read_text("utf-8")) if previous_identity_path.exists() else {}
    identities = {}
    for circuit, iso2, iso3, country, city, display, title, accent, dark, motif, tagline in ROWS:
        assert circuit in official and len(tagline) <= 18
        identities[circuit] = {
            "countryId": circuits[circuit]["countryId"], "iso2": iso2.upper(), "iso3": iso3,
            "countryZh": country, "cityZh": city, "displayCity": display,
            "titleEn": title, "accent": accent, "dark": dark, "motif": motif,
            "tagline": tagline, "flagUrl": f"/media/flags/{iso2}.svg", "sourceUrl": official[circuit],
        }
        for field in ("logoUrl", "logoSourceUrl", "logoCaption"):
            if field in previous_identities.get(circuit, {}):
                identities[circuit][field] = previous_identities[circuit][field]
    assert set(identities) == set(official)
    target = ROOT / "public/media/flags"
    target.mkdir(parents=True, exist_ok=True)
    flags = []
    for code in sorted({r[1] for r in ROWS}):
        path = target / f"{code}.svg"
        source = f"https://flagcdn.com/{code}.svg"
        if not path.exists():
            req = urllib.request.Request(source, headers={"User-Agent": "Mozilla/5.0 GrandPrixAtlas/1.0 (non-commercial research archive)"})
            with urllib.request.urlopen(req, timeout=30) as response:
                data = response.read()
            root = ET.fromstring(data)
            assert root.tag.endswith("svg"), (code, root.tag)
            assert not any(e.tag.split("}")[-1] in ("script", "foreignObject") for e in root.iter())
            path.write_bytes(data)
        data = path.read_bytes()
        ET.fromstring(data)
        flags.append({
            "iso2": code.upper(), "url": f"/media/flags/{code}.svg", "assetSourceUrl": source,
            "sourceUrl": "https://flagpedia.net/download/api", "licenseName": "Public domain (Flagpedia declaration)",
            "licenseUrl": "https://flagpedia.net/download", "creator": "Country flag artwork; distributed by Flagpedia / FlagCDN from Wikimedia Commons vectors",
            "creditline": "国旗：Flagpedia.net / FlagCDN（公共领域）", "modified": False,
            "accessedAt": AS_OF, "fileSha256": hashlib.sha256(data).hexdigest(), "bytes": len(data),
        })
    existing_path = ROOT / "research/race-identity-sources.json"
    previous = json.loads(existing_path.read_text("utf-8")) if existing_path.exists() else {}
    manifest = {
        "asOf": AS_OF, "scope": "2026 published calendar; identity follows circuit location, never event title alone",
        "calendarSourceUrl": "https://www.formula1.com/en/racing/2026", "coverage": {"circuits": len(identities), "flags": len(flags), "eventMarks": len(previous.get("eventMarks", []))},
        "designNote": "Colours, abstract motifs and short Chinese captions are original editorial treatments; no sponsor or official event partnership is implied.",
        "locationException": {"circuitId": "sepang", "event": "Bahrain Grand Prix in Malaysia", "countryId": "malaysia", "sourceUrl": official["sepang"]},
        "flags": flags, "eventMarks": previous.get("eventMarks", []),
        "eventMarkGaps": previous.get("eventMarkGaps", []),
        "events": [{"circuitId": k, "sourceUrl": v["sourceUrl"], "countryId": v["countryId"]} for k, v in identities.items()],
    }
    (ROOT / "src/race-identity.json").write_text(json.dumps(identities, ensure_ascii=False, indent=2) + "\n", "utf-8")
    existing_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", "utf-8")
    print(json.dumps(manifest["coverage"]))


if __name__ == "__main__":
    main()

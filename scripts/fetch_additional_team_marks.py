"""Download source-identified historical badges/cars into an independent manifest.

Only exact reviewed Commons file titles. Never generate artwork or substitute a
successor team's mark. Downloads are incremental, with no retry on 403/429.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import time
import urllib.parse

from fetch_historical_team_marks import clean, fetch, infos

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "research/additional-historical-team-marks.json"
DEST = ROOT / "public/media/teams-history-extra"
ACCESSED = "2026-10-19"
# id: (verified file title, kind, identity article, precise interpretation)
FILES = {
    "tecno": ("Tecno badge.jpg", "badge", "Tecno", "Tecno赛车制造商实物徽章照片；不是现代同名电子品牌，标志首用年份未核定。"),
    "parnelli": ("Vel's Parnelli Jones car badge.jpg", "badge", "Vel's Parnelli Jones Racing", "Vel's Parnelli Jones Racing实物车徽；来源文字活动年份与EXIF年份有差异，不将摄影日期作为车队标志年份。"),
    "scirocco": ("Scirocco logo, Goodwood Revival 2014.jpg", "badge", "Scirocco-Powell", "历史Scirocco赛车实物标识，2014年Goodwood Revival拍摄；不是大众Scirocco车型标志。"),
    "emw": ("EMW badge.jpg", "badge", "Eisenacher Motorenwerk", "Eisenacher Motorenwerk制造商品牌实物徽章；用于1953年EMW制造商档案，不宣称是专属F1队徽。"),
    "connew": ("Connew PC1 2.JPG", "period-car-photo", "Connew", "1972年Connew PC1历史车型，2010年拍摄；真实赛车档案照片，不是队徽。"),
    "maki": ("Maki F101 at Goodwood 2014 002.jpg", "period-car-photo", "Maki (Formula One team)", "1974年Maki F101历史赛车在2014年Goodwood的照片；不是队徽。"),
    "bugatti": ("Bugatti 251 1.JPG", "period-car-photo", "Bugatti Type 251", "1955–1956年Bugatti Type 251历史F1赛车，2013年拍摄；不用复兴品牌现用标志代替1956年实体。"),
    "frazer-nash": ("Frazer-Nash badge (9460157776).jpg", "badge", "Frazer Nash", "Frazer Nash制造商品牌实物徽章；来源车型为Le Mans Replica，明确不是1952年F2赛车专属队徽。"),
    "amon": ("Amon F101 at Silverstone Classic 2011.jpg", "period-car-photo", "Amon (Formula One team)", "1974年Amon AF101赛车，2011年Silverstone Classic照片；不是队徽。"),
    "eifelland": ("Team Eifelland Caravans.svg", "logo", "Eifelland", "历史Team Eifelland Caravans识别标志，来源为历史品牌资料的矢量化文件；不是本项目重绘。"),
    "lancia": ("1954 Lancia D50 (48954161196).jpg", "period-car-photo", "Lancia D50", "1954年Lancia D50历史车型档案照；保留文件出处与实际摄影日期，不把Ferrari接手后的品牌当作Lancia队徽。"),
    "adams": ("B. Levrett in Adams Offenhauser Palmer Special, 1950-05-30 Indianapolis 500.jpg", "period-car-photo", "Adams (constructor)", "1950年印第500中Bayliss Levrett驾驶的Adams-Offenhauser Palmer Special；历史赛事照片，不是队徽。"),
    "apollon": ("Apollon logo.gif", "logo", "Apollon (Formula One)", "1977年Apollon制造商历史识别标志；保留原文件的品牌权利状态。"),
    "arzani-volpini": ("Arzani-Volpini (Italy) 1955.png", "logo", "Arzani-Volpini", "Arzani-Volpini历史制造商标志；精确首用日期未核定。"),
    "aston-butterworth": ("Aston Butterworth NB42 at Crystal Palace 2015.jpg", "period-car-photo", "Aston Butterworth", "Aston Butterworth NB42历史赛车，2015年Crystal Palace拍摄；不是Aston Martin队标。"),
    "bellasi": ("Bellasi (Italy).png", "logo", "Bellasi", "意大利Bellasi制造商历史标志；首用日期未核定。"),
    "bmw": ("BMW Formel 2 - Hubert Hahne 1970-05-01.jpg", "period-car-photo", "BMW 269", "Hubert Hahne驾驶的BMW方程式赛车，1970年5月1日照片；与1969年BMW制造商记录关联，不把拍摄年作为F1参赛年。"),
    "boro": ("Boro logo.png", "logo", "Boro (Formula One)", "1976–1977年Boro历史F1车队标志；不是同名其他品牌。"),
    "brp": ("British Racing Partnership team logo.jpg", "logo", "British Racing Partnership", "British Racing Partnership历史车队标志。"),
    "cisitalia": ("Emblem Cisitalia.JPG", "badge", "Cisitalia", "Cisitalia制造商品牌实物徽章；不冒称1952年F2专属队徽。"),
    "de-tomaso": ("Paris - Retromobile 2012 - De Tomaso 505 - 1970 - 001.jpg", "period-car-photo", "De Tomaso 505/38", "1970年De Tomaso 505历史F1赛车，2012年Retromobile拍摄。"),
    "deidt": ("Indy500winningcar1949.JPG", "period-car-photo", "Emil Diedt", "1949年印第500获胜的Blue Crown Special Deidt赛车档案图；展示制造商历史赛车，不把1949赛事算作F1世锦赛。"),
    "derrington-francis": ("Derrington Francis-ATS, BRM Celebration Day, Bourne, Lincolnshire, 2012.jpg", "period-car-photo", "Derrington-Francis", "Derrington-Francis-ATS历史赛车，2012年Bourne历史活动拍摄。"),
    "emeryson": ("Emeryson car badge.jpg", "badge", "Emeryson", "Emeryson历史赛车制造商实物徽章。"),
    "era": ("ERA E-type Donington 2007.jpg", "period-car-photo", "English Racing Automobiles", "ERA E-type历史大奖赛车，2007年Donington拍摄；不使用战前B-type冒充1950年赛车。"),
    "ferguson": ("Ferguson P99 - Flickr - andrewbasterfield (1).jpg", "period-car-photo", "Ferguson P99", "1961年Ferguson P99四轮驱动F1历史车型档案照。"),
    "frank-williams-racing-cars": ("Frank Williams Racing Cars Historical logo.jpg", "logo", "Frank Williams Racing Cars", "Frank Williams Racing Cars历史车队标志；与1977年后的Williams Grand Prix Engineering分列。"),
    "jbw": ("JBW Type 1 at Goodwood Revival 2012.jpg", "period-car-photo", "JBW", "JBW Type 1历史赛车，2012年Goodwood Revival照片。"),
    "lds": ("LDS (car logo).png", "logo", "LDS (automobile)", "南非LDS赛车制造商历史标志。"),
    "lec": ("LEC CRP1 Donington Grand Prix Collection in 2007.jpg", "period-car-photo", "LEC Refrigeration Racing", "1977年LEC CRP1历史F1赛车，2007年Donington照片。"),
    "leyton-house": ("Leyton house logo.png", "logo", "Leyton House Racing", "1990–1991年Leyton House Racing历史F1标志。"),
    "lyncar": ("Lyncar F1 Ford Cosworht (1977). (55078840707).jpg", "period-car-photo", "Lyncar", "Lyncar历史方程式赛车档案照；原文件车型年份标注1977，不把此标注当作1974–1975年制造商的新参赛年。"),
    "maserati": ("Maserati works team Aintree 1957.jpg", "period-car-photo", "Maserati 250F", "1957年Aintree的Maserati厂队赛车历史照片。"),
    "merzario": ("Merzario A2 2015 Oldtimer Grand Prix Nürburgring.jpg", "period-car-photo", "Merzario", "Merzario A2历史F1赛车，2015年纽博格林Oldtimer Grand Prix拍摄。"),
    "modena": ("Lambo 291 V12 (22527014528).jpg", "period-car-photo", "Modena (racing team)", "1991年Modena Team使用的Lambo 291历史赛车；不是Lamborghini另一个F1参赛实体。"),
    "osca": ("OSCA badge - Flickr - exfordy.jpg", "badge", "O.S.C.A.", "O.S.C.A.制造商品牌实物徽章；不冒称某单一赛季的车队组合标。"),
    "porsche": ("Porsche 804 front-left Porsche Museum.jpg", "period-car-photo", "Porsche 804", "Porsche 804历史F1赛车的博物馆档案照。"),
    "simca-gordini": ("Simca-Gordini T15.jpg", "period-car-photo", "Simca-Gordini T15", "Simca-Gordini T15历史大奖赛车档案图；与独立Gordini制造商身份分列。"),
    "tec-mec": ("Tec-Mec badge.jpg", "badge", "Tec-Mec", "Tec-Mec历史赛车实物徽章。"),
    "theodore": ("Theodore logo.png", "logo", "Theodore Racing", "Theodore Racing历史F1车队标志；与后来澳门赛事赞助身份分列。"),
    "token": ("Token F1 Logo.png", "logo", "Token Racing", "1974年Token Racing历史F1标志。"),
    "venturi": ("Venturi Larrousse Lamborghini LC 92 (1992).jpg", "period-car-photo", "Venturi LC92", "1992年Venturi-Larrousse LC92历史F1赛车档案照。"),
    "veritas": ("Veritas logo.png", "logo", "Veritas (automobile)", "Veritas历史赛车制造商品牌标志；不是同名软件企业。"),
    "wolf-williams": ("Wolf-Williams FW05 at Goodwood 2010 crop.jpg", "period-car-photo", "Hesketh 308C", "1976年Wolf-Williams FW05历史车型，2010年Goodwood拍摄；与1977年Walter Wolf Racing分列。"),
    "hill": ("1975 Belgian GP Tony Brise Color.png", "period-car-photo", "Embassy Hill", "Tony Brise在1975年比利时大奖赛驾驶Hill GH1的历史照片；不使用Lola或未参赛GH2车型冒充。"),
    "kuzma": ("Kuzma-Offenhauser 1952 Indy 500 Winner - Troy Ruttman.jpg", "period-car-photo", "Eddie Kuzma", "Troy Ruttman的1952年印第500获胜Kuzma-Offenhauser历史赛车；1952年该赛事计入世锦赛。"),
    "watson": ("Indianapolis Motor Speedway Museum May 2026 45 (Rodger Ward's 1962 Leader Card 500 Roadster Special Watson).jpg", "period-car-photo", "A. J. Watson", "Watson制造商1962年Leader Card 500历史赛车原车，2026年博物馆照片；车型晚于本档案1950–1960年Indy世锦赛范围，不追加1962年世锦赛成绩。"),
    "trevis": ("Bignotti-Bowes Racing Associates Trevis Special 1961 Indy 500 Winner - A.J. Foyt.jpg", "period-car-photo", "Trevis", "Trevis制造商1961年印第500获胜历史赛车原车的博物馆照片；1961年Indy赛事不计入F1世锦赛，本图只用于制造商档案识别。"),
    "wetteroth": ("Indy500winningcar1932.JPG", "period-car-photo", "Wetteroth", "Wetteroth制造商1932年印第500获胜历史赛车的博物馆档案图；本图早于1950年世锦赛，不把该场胜利计入F1。"),
    "iso-marlboro": ("Van Lennep at 1974 Dutch Grand Prix (3).jpg", "period-car-photo", "Frank Williams Racing Cars", "Gijs van Lennep在1974年荷兰大奖赛驾驶Iso-Marlboro赛车的历史照片；与后来的Williams实体分列。"),
    "trojan": ("Trojan 103 Brands Hatch.jpg", "period-car-photo", "Trojan–Tauranac Racing", "Trojan 103历史F1车型在Brands Hatch的档案照片；不是同名汽车企业的其他车型。"),
    "gilby": ("Gilby-Climax from 1961 at the Goodwood Revival, 2014.jpg", "period-car-photo", "Gilby Engineering", "1961年Gilby-Climax历史大奖赛车，2014年Goodwood Revival拍摄；不是同名歌手或现代品牌。"),
}


def write(data):
    data["teams"] = dict(sorted(data["teams"].items()))
    data["sources"] = [{"id": "additional-historical-mark-" + ident, "title": item["fileName"],
                        "url": item["sourceUrl"], "publisher": "Wikimedia Commons / credited photographer",
                        "accessed": ACCESSED} for ident, item in data["teams"].items()]
    data["coverage"]["available"] = len(data["teams"])
    data["coverage"]["countsByImageKind"] = {kind: sum(item["imageKind"] == kind for item in data["teams"].values())
                                               for kind in ("logo", "badge", "period-car-photo")}
    OUTPUT.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--only", help="Comma-separated reviewed constructor IDs")
    parser.add_argument("--offline", action="store_true", help="Validate and rewrite existing manifest only")
    args = parser.parse_args()
    index = json.loads((ROOT / "public/data/index.json").read_text(encoding="utf-8-sig"))
    entities = {row["id"]: row for row in index["constructors"]}
    old = json.loads(OUTPUT.read_text(encoding="utf-8")) if OUTPUT.exists() else {}
    data = {"teams": old.get("teams", {}), "sources": [], "coverage": {"asOf": ACCESSED, "errors": [],
            "policy": "Exact constructor identity; real sourced badges or explicitly labelled historical-car photographs. No generated marks."}}
    selected = {key: value for key, value in FILES.items() if not args.only or key in args.only.split(",")}
    pending = {key: value for key, value in selected.items() if key not in data["teams"]}
    DEST.mkdir(parents=True, exist_ok=True)
    write(data)
    if not args.offline and pending:
        metadata, errors = infos([row[0] for row in pending.values()], "en.wikipedia.org")
        data["coverage"]["errors"].extend(errors)
        write(data)
        for ident, (title, kind, article, note) in pending.items():
            info = metadata.get(title.replace("_", " "))
            if not info:
                data["coverage"]["errors"].append({"id": ident, "fileName": title, "reason": "No Commons imageinfo returned"})
                write(data)
                continue
            entity = entities[ident]
            ext = Path(title).suffix.lower()
            target = DEST / (ident + ext)
            remote = info["url"] if ext == ".svg" else info.get("thumburl", info["url"])
            fields = info.get("extmetadata", {})
            value = lambda key: clean(fields.get(key, {}).get("value", ""))
            creator, license_name = value("Artist"), value("LicenseShortName")
            if kind == 'logo':
                creator = creator or entity['name'] + ' / original brand rights holder; original artist unrecorded'
                license_name = license_name or value('UsageTerms') or 'Copyright and trademark retained'
            if not creator or not license_name:
                data["coverage"]["errors"].append({"id": ident, "reason": "Missing creator/license metadata"})
                write(data)
                continue
            try:
                time.sleep(1.0)
                blob = fetch(remote)
                if blob[:100].lstrip().startswith((b"<!DOCTYPE html", b"<html")):
                    raise ValueError("Expected image, received HTML")
                target.write_bytes(blob)
                if ext == ".svg":
                    width, height = info.get("width"), info.get("height")
                else:
                    from PIL import Image
                    with Image.open(target) as image:
                        width, height = image.size
                raw_date = value("DateTimeOriginal")
                match = re.search(r"\b(?:18|19|20)\d{2}(?:-\d{2}(?:-\d{2})?)?", raw_date)
                record = {"constructorId": ident, "name": entity["name"], "url": "/media/teams-history-extra/" + target.name,
                          "imageKind": kind, "displayAllowed": True, "fileName": title,
                          "sourceUrl": info["descriptionurl"], "remoteUrl": remote,
                          "identitySourceUrl": "https://en.wikipedia.org/wiki/" + urllib.parse.quote(article.replace(" ", "_")),
                          "caption": note, "sourceCaption": value("ImageDescription")[:500],
                          "date": match.group(0) if match else None, "dateRaw": raw_date or None,
                          "dateMeaning": "来源照片/文件日期；不作为制造商成立日、赛车制造年或标志首用年份。",
                          "era": {"constructorFrom": min(entity["years"]), "constructorTo": max(entity["years"]),
                                  "note": note, "markFirstUse": None, "markLastUse": None},
                          "creator": creator, "attribution": creator, "attributionRequired": True,
                          "creditLine": creator + " · " + title + " · " + license_name,
                          "licenseName": license_name, "licenseUrl": value("LicenseUrl") or None,
                          "license": "来源摄影/文件许可：" + license_name + "；底层品牌与商标权利保留，图片类别见imageKind。",
                          "rightsStatus": "source-license-and-reserved-trademark", "displayPolicy": "small-historical-identification-with-credit",
                          "rights": {"fileLicenseAsReported": license_name, "fileLicenseUrl": value("LicenseUrl") or None,
                                     "sourceCredit": value("Credit"), "categoriesAsReported": value("Categories"),
                                     "underlyingMarkRights": "底层品牌与商标权利保留；摄影许可不等于商标授权。"},
                          "accessed": ACCESSED, "displayReviewed": ACCESSED,
                          "sourceWidth": info.get("width"), "sourceHeight": info.get("height"), "width": width, "height": height,
                          "bytes": len(blob), "fileSha256": hashlib.sha256(blob).hexdigest(),
                          "modifications": ["Source-provided thumbnail when available; no generated or reconstructed artwork."]}
                if "Deletion requests" in value("Categories"):
                    record["rights"]["sourceDeletionDiscussion"] = True
                data["teams"][ident] = record
                print("SAVED", ident, kind, len(blob), flush=True)
            except Exception as exc:
                data["coverage"]["errors"].append({"id": ident, "sourceUrl": info["descriptionurl"], "error": str(exc)})
                print("UNAVAILABLE", ident, str(exc), flush=True)
            write(data)
    for ident, item in data["teams"].items():
        path = ROOT / "public" / item["url"].lstrip("/")
        assert path.is_file(), ident
        assert hashlib.sha256(path.read_bytes()).hexdigest() == item["fileSha256"], ident
    write(data)
    print(json.dumps(data["coverage"], ensure_ascii=True), flush=True)


if __name__ == "__main__":
    main()

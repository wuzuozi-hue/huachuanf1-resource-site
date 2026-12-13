"""Add explicitly sourced FISA/FOCA boundary cases, with their actual rules."""
import json
from pathlib import Path
ROOT=Path(__file__).resolve().parents[1]
path=ROOT/"research/history.json"
data=json.loads(path.read_text(encoding="utf-8"))
sources=[
 {"id":"spanish-1980-period-report","title":"The 1980 Spanish Grand Prix — 同期赛事报道（July 1980）","url":"https://www.motorsportmagazine.com/archive/article/july-1980/76/spanish-grand-prix-11/","publisher":"Motor Sport","accessed":"2026-10-16"},
 {"id":"spanish-1980-fia-record","title":"FIA Spanish GP Record 1913–2022","url":"https://www.fia.com/sites/default/files/media_kit_eng.pdf","publisher":"FIA","accessed":"2026-10-16"},
 {"id":"south-africa-1981-upi","title":"Carlos Reutemann, driving a Saudia Williams...（1981-02-07同期电讯）","url":"https://www.upi.com/Archives/1981/02/07/Carlos-Reutemann-driving-a-Saudia-Williams-fought-off-challenges/6852350370000/","publisher":"UPI","accessed":"2026-10-16"},
 {"id":"south-africa-1981-rules","title":"1981 South African GP — 赛事规则及资格研究","url":"https://www.forix.com/8w/za81.html","publisher":"8W / FORIX","accessed":"2026-10-16"}
]
for s in sources:
 if not any(v["id"]==s["id"] for v in data["sources"]):data["sources"].append(s)
races=[
 {"id":"nc-1980-spanish-boundary","year":1980,"name":"Spanish Grand Prix / 西班牙大奖赛","date":"1980-06-01","datePrecision":"day","category":"non-championship","circuitName":"Jarama","circuitId":"jarama","winnerNames":["Alan Jones"],"constructorName":"Williams","regulations":"F1；未计入世界锦标赛","summary":"原拟计入世锦赛，FISA/FOCA冲突导致Ferrari、Renault和Alfa Romeo缺席；比赛不授予世锦赛积分。","sourceIds":["spanish-1980-period-report","spanish-1980-fia-record"],"verification":"source-record"},
 {"id":"nc-1981-south-african-boundary","year":1981,"name":"South African Grand Prix / 南非大奖赛","date":"1981-02-07","datePrecision":"day","category":"non-championship","circuitName":"Kyalami","circuitId":"kyalami","winnerNames":["Carlos Reutemann"],"constructorName":"Williams","regulations":"Formula Libre；FOCA旗下F1赛车参赛","summary":"FISA/FOCA冲突中的国际大奖赛，实际按Formula Libre性质举办，不计世界锦标赛；为说明非锦标赛边界而收录，不能称作按当年完整F1规则举行的世锦赛。","sourceIds":["south-africa-1981-upi","south-africa-1981-rules"],"verification":"source-record"}
]
for r in races:
 if not any(v["id"]==r["id"] for v in data["races"]):data["races"].append(r)
for r in races:
 for row in data["coverage"]:
  if row["year"]==r["year"] and row["category"]=="non-championship":
   row["status"]="selected-records";row["notes"]="已补FISA/FOCA资格争议赛事并注明实际规则；有记录不等于该年目录穷尽。"
data["races"].sort(key=lambda r:(r.get("date",str(r["year"])),r["id"]))
text=json.dumps(data,ensure_ascii=False,separators=(",",":"))
path.write_text(text,encoding="utf-8")
(ROOT/"public/data/history.json").write_text(text,encoding="utf-8")
print(json.dumps({"historicalRaces":len(data["races"]),"sources":len(data["sources"])}))

"""Map reviewed official names to archive IDs without changing the source transcript."""
import json
from pathlib import Path

DRIVER_ALIASES={"carlos-sainz":"carlos-sainz-jr"}

def load_review():
    path=Path(__file__).resolve().parents[1]/"research/usgp-2026/official-review.json"
    value=json.loads(path.read_text(encoding="utf-8"))
    def normalize(item):
        if isinstance(item,list):
            for child in item:normalize(child)
        elif isinstance(item,dict):
            if item.get("driverId") in DRIVER_ALIASES:
                item["sourceDriverId"]=item["driverId"]
                item["driverId"]=DRIVER_ALIASES[item["driverId"]]
            for child in item.values():normalize(child)
    normalize(value)
    return value

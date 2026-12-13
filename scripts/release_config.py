"""One pinned statistical release, shared by all reproducible data builders."""
import json
from pathlib import Path

RELEASE = json.loads((Path(__file__).resolve().parents[1] / "research/data-release.json").read_text(encoding="utf-8"))
VERSION = RELEASE["version"]
CUTOFF = RELEASE["cutoff"]
VERIFIED_AT = RELEASE["verifiedAt"]
SHA256 = RELEASE["sha256"]
LATEST_EVENT = RELEASE["latestEvent"]
SOURCE = f"https://github.com/f1db/f1db/releases/tag/v{VERSION}"

import json
from pathlib import Path

MATERIALS_DIR = Path(__file__).resolve().parent.parent / "presets" / "materials"


def load_materials() -> dict:
    items = {}
    for path in sorted(MATERIALS_DIR.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        items[data.get("id", path.stem)] = data
    return items
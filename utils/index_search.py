"""Першорівневий, детермінований пошук воркфлоу за бланком (Intent)."""
from pathlib import Path
import json

WORKFLOWS_DIR = Path(__file__).resolve().parent.parent / "templates" / "workflows"


def load_workflows() -> list[dict]:
    if not WORKFLOWS_DIR.exists():
        return []
    items = []
    for path in sorted(WORKFLOWS_DIR.glob("*.meta.json")):
        with open(path, encoding="utf-8") as f:
            wf = json.load(f)
        wf["_path"] = str(path)
        items.append(wf)
    return items


def _match(intent_value, wf_value):
    """wf_value: 'any' | list | scalar. Повертає (ok, pts)."""
    if wf_value == "any":
        return True, 1
    if isinstance(wf_value, list):
        return (True, 5) if intent_value in wf_value else (False, 0)
    return (True, 5) if intent_value == wf_value else (False, 0)


def score_workflow(intent: dict, wf: dict):
    details, total = {}, 0
    for field in ("goal", "periodicity", "nspecies", "electronic", "spin", "chain"):
        ok, pts = _match(intent.get(field), wf.get(field))
        details[field] = {"ok": ok, "pts": pts}
        if not ok:
            return None, details
        total += pts
    total += int(wf.get("priority", 0)) / 100
    return total, details


def search(intent: dict) -> list[dict]:
    ranked = []
    for wf in load_workflows():
        score, details = score_workflow(intent, wf)
        if score is not None:
            ranked.append({"wf": wf, "score": score, "details": details})
    ranked.sort(key=lambda r: r["score"], reverse=True)
    return ranked

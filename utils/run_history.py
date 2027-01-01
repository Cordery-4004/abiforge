from datetime import datetime
from pathlib import Path
import json
import re

from utils.dos_parser import find_dos_file, parse_fermi_from_abo
from utils.runner import RUNS_DIR

MATERIALS_DIR = Path(__file__).resolve().parent.parent / "presets" / "materials"
WORKFLOWS_DIR = Path(__file__).resolve().parent.parent / "templates" / "workflows"


def _known_ids() -> tuple[list[str], list[str]]:
    mat_ids = []
    if MATERIALS_DIR.exists():
        for p in sorted(MATERIALS_DIR.glob("*.json")):
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                mat_ids.append(data.get("id", p.stem))
            except Exception:
                mat_ids.append(p.stem)
    wf_ids = []
    if WORKFLOWS_DIR.exists():
        for p in sorted(WORKFLOWS_DIR.glob("*.meta.json")):
            try:
                data = json.loads(p.read_text(encoding="utf-8"))
                wf_ids.append(data.get("id", p.stem.replace(".meta", "")))
            except Exception:
                wf_ids.append(p.stem.replace(".meta", ""))
    return mat_ids, wf_ids


def _split_stem(stem: str, mat_ids: list[str], wf_ids: list[str]) -> tuple[str | None, str | None]:
    for mid in sorted(mat_ids, key=len, reverse=True):
        if stem.startswith(mid + "_"):
            rest = stem[len(mid) + 1:]
            for wid in sorted(wf_ids, key=len, reverse=True):
                if rest == wid or rest.startswith(wid + "_"):
                    return mid, wid
            return mid, rest
    return None, stem


def _parse_abo_summary(run_dir: Path) -> dict:
    abos = sorted(run_dir.glob("*.abo"))
    info = {"etotal_ha": None, "fermi_ha": None, "completed": False}
    if not abos:
        return info
    text = abos[0].read_text(encoding="utf-8", errors="replace")
    info["completed"] = "Calculation completed" in text

    et = re.findall(r"etotal\s*:\s*([-+]?\d+\.\d+(?:[Ee][-+]?\d+)?)", text)
    if not et:
        et = re.findall(
            r"Total energy \(etotal\) \[Ha\]=\s*([-+]?\d+\.\d+(?:[Ee][-+]?\d+)?)",
            text,
        )
    if et:
        info["etotal_ha"] = float(et[-1])

    f = parse_fermi_from_abo(run_dir)
    info["fermi_ha"] = f
    return info


def build_run_entry(run_dir: Path, mat_ids: list[str], wf_ids: list[str]) -> dict:
    abis = sorted(run_dir.glob("*.abi"))
    abi_stem = abis[0].stem if abis else run_dir.name
    mat_id, wf_id = _split_stem(abi_stem, mat_ids, wf_ids)

    summary = _parse_abo_summary(run_dir)
    dos_file = find_dos_file(run_dir)

    mtime = datetime.fromtimestamp(run_dir.stat().st_mtime).strftime("%Y-%m-%d %H:%M:%S")

    return {
        "name": run_dir.name,
        "path": str(run_dir),
        "mtime": mtime,
        "mat_id": mat_id or "?",
        "wf_id": wf_id or "?",
        "etotal_ha": summary["etotal_ha"],
        "fermi_ha": summary["fermi_ha"],
        "completed": summary["completed"],
        "has_dos": dos_file is not None,
        "dos_path": str(dos_file) if dos_file else None,
    }


def get_run_history(limit: int = 100) -> list[dict]:
    if not RUNS_DIR.exists():
        return []
    mat_ids, wf_ids = _known_ids()
    dirs = [p for p in RUNS_DIR.iterdir() if p.is_dir()]
    dirs.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    dirs = dirs[:limit]
    return [build_run_entry(d, mat_ids, wf_ids) for d in dirs]
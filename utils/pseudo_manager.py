from pathlib import Path
import json
import gzip
import shutil
import urllib.request
import math

PSEUDO_DIR = Path(__file__).resolve().parent.parent / "pseudos"
INDEX_PATH = PSEUDO_DIR / "index.json"


def load_index() -> dict:
    with open(INDEX_PATH, encoding="utf-8") as f:
        return json.load(f)["elements"]


def resolve_pseudos(znucl_list: list[int]):
    """Повертає (files, missing)."""
    idx = load_index()
    files = []
    missing = []
    for z in znucl_list:
        entry = idx.get(str(z))
        if not entry:
            missing.append((z, None))
            continue
        fn = entry["filename"]
        files.append(fn)
        if not (PSEUDO_DIR / fn).exists():
            missing.append((z, entry))
    return files, missing


def download_missing(missing):
    for z, entry in missing:
        if entry is None:
            continue
        url = entry["url"]
        fn = entry["filename"]
        dest = PSEUDO_DIR / fn
        tmp = PSEUDO_DIR / (fn + ".gz")
        urllib.request.urlretrieve(url, tmp)
        with gzip.open(tmp, "rb") as f_in, open(dest, "wb") as f_out:
            shutil.copyfileobj(f_in, f_out)
        tmp.unlink()

def recommended_ecut(znucl_list: list[int]) -> float | None:
    idx = load_index()
    vals = []
    for z in znucl_list:
        entry = idx.get(str(z))
        if entry and entry.get("ecut_hint") is not None:
            vals.append(float(entry["ecut_hint"]))
    return max(vals) if vals else None

def valence_electrons(pseudos: list[str], typat: list[int]) -> float:
    """Кількість валентних електронів у комірці (zion із заголовків .psp8)."""
    zions = []
    for fn in pseudos:
        with open(PSEUDO_DIR / fn, encoding="utf-8", errors="replace") as f:
            f.readline()  # назва
            parts = f.readline().split()  # zatom zion pspd
        zions.append(float(parts[1].replace("D", "E")))
    return sum(zions[t - 1] for t in typat)


def recommended_nband(pseudos: list[str], typat: list[int], nbdbuf: int = 4) -> tuple[int, int]:
    """Повертає (зайняті зони, рекомендований nband) для DOS без спіну."""
    nocc = math.ceil(valence_electrons(pseudos, typat) / 2)
    nempty = max(8, math.ceil(nocc / 2))
    return nocc, nocc + nempty + nbdbuf
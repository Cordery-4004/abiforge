from pathlib import Path
import re

HARTREE_TO_EV = 27.211386245988


def find_dos_file(run_dir: Path) -> Path | None:
    if not run_dir.exists():
        return None
    for p in sorted(run_dir.iterdir()):
        if p.is_file() and p.name.endswith("_DOS") and not p.name.endswith(".nc"):
            return p
    for p in sorted(run_dir.iterdir()):
        if p.is_file() and "_DOS" in p.name and not p.name.endswith(".nc"):
            return p
    return None


def parse_fermi_from_abo(run_dir: Path) -> float | None:
    abos = sorted(run_dir.glob("*.abo"))
    if not abos:
        return None
    text = abos[0].read_text(encoding="utf-8", errors="replace")
    matches = re.findall(
        r"Fermi \(or HOMO\) energy \(hartree\)\s*=\s*([-+]?\d+\.\d+(?:[Ee][-+]?\d+)?)",
        text,
    )
    return float(matches[-1]) if matches else None

_NUM = r"([-+]?\d+\.\d+(?:[Ee][-+]?\d+)?)"


def parse_fermi_from_dos(dos_path: Path) -> float | None:
    """E_F із заголовка *_DOS (рядок '# Fermi energy :')."""
    text = Path(dos_path).read_text(encoding="utf-8", errors="replace")
    m = re.search(r"^\s*#.*Fermi energy\s*:\s*" + _NUM, text, re.M)
    return float(m.group(1)) if m else None


def parse_last_fermie_from_abo(run_dir: Path) -> float | None:
    """Останній 'fermie :' у .abo (для DOS-запуску це датасет 2)."""
    abos = sorted(run_dir.glob("*.abo"))
    if not abos:
        return None
    text = abos[0].read_text(encoding="utf-8", errors="replace")
    matches = re.findall(r"^\s*fermie\s*:\s*" + _NUM, text, re.M)
    return float(matches[-1]) if matches else None

def parse_dos_file(path: Path) -> dict:
    energies_ha = []
    dos_per_ha = []
    idos = []
    with open(path, encoding="utf-8", errors="replace") as f:
        for line in f:
            s = line.strip()
            if not s or s.startswith("#"):
                continue
            parts = s.split()
            if len(parts) < 2:
                continue
            try:
                e = float(parts[0])
                d = float(parts[1])
                intd = float(parts[2]) if len(parts) >= 3 else None
            except ValueError:
                continue
            energies_ha.append(e)
            dos_per_ha.append(d)
            idos.append(intd)
    return {
        "energies_ha": energies_ha,
        "dos_per_ha": dos_per_ha,
        "idos": idos,
        "n_points": len(energies_ha),
    }


def load_dos_for_run(run_dir: Path) -> dict | None:
    run_dir = Path(run_dir)
    dos_path = find_dos_file(run_dir)
    if dos_path is None:
        return None

    parsed = parse_dos_file(dos_path)
    if parsed["n_points"] == 0:
        return None

    fermi_ha = parse_fermi_from_dos(dos_path)
    fermi_source = "заголовок DOS"
    if fermi_ha is None or fermi_ha == 0.0:
        fermi_ha = parse_last_fermie_from_abo(run_dir)
        fermi_source = ".abo, останній датасет"
    if fermi_ha is None:
        raise ValueError("Не знайдено E_F ні у файлі DOS, ні в .abo.")

    energies_ev = [(e - fermi_ha) * HARTREE_TO_EV for e in parsed["energies_ha"]]
    dos_per_ev = [d / HARTREE_TO_EV for d in parsed["dos_per_ha"]]

    return {
        "path": str(dos_path),
        "run_dir": str(run_dir),
        "fermi_ha": fermi_ha,
        "fermi_source": fermi_source,
        "fermi_ev": fermi_ha * HARTREE_TO_EV,
        "energies_ev": energies_ev,
        "dos_per_ev": dos_per_ev,
        "idos": parsed["idos"],
        "n_points": parsed["n_points"],
    }


def list_runs_with_dos(runs_dir: Path) -> list[Path]:
    if not runs_dir.exists():
        return []
    dirs = [p for p in runs_dir.iterdir() if p.is_dir() and find_dos_file(p) is not None]
    dirs.sort(key=lambda p: p.stat().st_mtime, reverse=True)
    return dirs
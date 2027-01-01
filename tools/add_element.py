"""Додає або оновлює елементи в pseudos/index.json: python tools/add_element.py Si Ga As"""
import json
import sys
import urllib.request
from pathlib import Path

INDEX_PATH = Path(__file__).resolve().parent.parent / "pseudos" / "index.json"
REPO = "https://raw.githubusercontent.com/PseudoDojo/ONCVPSP-PBE-SR/master"
SITE = "http://www.pseudo-dojo.org/pseudos/nc-sr-04_pbe_standard"


def fetch(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=30) as r:
        return r.read()


def main(symbols: list[str]):
    table = fetch(f"{REPO}/standard.txt").decode().split()
    variants = {line.split("/")[0]: line.removesuffix(".psp8") for line in table}
    data = json.loads(INDEX_PATH.read_text(encoding="utf-8"))

    for sym in symbols:
        if sym not in variants:
            print(f"{sym}: немає в стандартній таблиці, пропускаю")
            continue
        report = json.loads(fetch(f"{REPO}/{variants[sym]}.djrepo"))
        # Заряд ядра: рядок у вхідному файлі ONCVPSP ("Si 14.00 ...")
        lines = fetch(f"{REPO}/{variants[sym]}.in").decode().splitlines()
        row = next(l.split() for l in lines if l.split() and l.split()[0] == sym)
        z = int(float(row[1]))
        hint = report.get("hints", {}).get("normal", {}).get("ecut")
        data["elements"][str(z)] = {
            "symbol": sym,
            "filename": f"{z:02d}{sym.lower()}.psp8",
            "url": f"{SITE}/{sym}.psp8.gz",
            "ecut_hint": hint,
        }
        print(f"{sym}: Z={z}, {variants[sym]}, ecut_hint={hint}")

    INDEX_PATH.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main(sys.argv[1:])
import shutil
import subprocess
import sys
from pathlib import Path


def open_in_file_manager(path: Path) -> tuple[bool, str]:
    p = Path(path)
    if not p.exists():
        return False, f"Шлях не існує: {p}"
    try:
        if sys.platform.startswith("linux"):
            opener = shutil.which("xdg-open")
            if not opener:
                return False, "xdg-open не знайдено"
            subprocess.Popen(
                [opener, str(p)],
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            return True, f"Відкриваю: {p}"
        if sys.platform == "darwin":
            subprocess.Popen(["open", str(p)])
            return True, f"Відкриваю: {p}"
        if sys.platform.startswith("win"):
            subprocess.Popen(["explorer", str(p)])
            return True, f"Відкриваю: {p}"
        return False, "Невідома платформа"
    except Exception as e:
        return False, str(e)
from pathlib import Path
from datetime import datetime
import subprocess
import shutil
import uuid
import re
import os

RUNS_DIR = Path(__file__).resolve().parent.parent / "runs"


def abinit_available() -> bool:
    return shutil.which("abinit") is not None


def _extract_last(pattern: str, text: str):
    matches = re.findall(pattern, text)
    return matches[-1] if matches else None


def run_abinit_local(abi_content: str, abi_filename: str, timeout_sec: int = 60) -> dict:
    """
    Запускає ABINIT локально в окремій теці runs/<timestamp>_<stem>_<uuid8>/.
    """
    if not abinit_available():
        return {
            "ok": False,
            "error": "abinit не знайдено в PATH.",
        }

    RUNS_DIR.mkdir(parents=True, exist_ok=True)
    stem = Path(abi_filename).stem
    run_id = f"{datetime.now().strftime('%Y%m%d_%H%M%S')}_{stem}_{uuid.uuid4().hex[:8]}"
    run_dir = RUNS_DIR / run_id
    run_dir.mkdir(parents=True, exist_ok=False)

    abi_path = run_dir / abi_filename
    abi_path.write_text(abi_content, encoding="utf-8")

    env = os.environ.copy()
    env.update({
        "OMP_NUM_THREADS": "1",
        "OPENBLAS_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1",
    })

    try:
        proc = subprocess.run(
            ["abinit", abi_filename],
            cwd=run_dir,
            capture_output=True,
            text=True,
            timeout=timeout_sec,
            env=env,
        )
        returncode = proc.returncode
        stdout = proc.stdout or ""
        stderr = proc.stderr or ""
        timed_out = False
    except subprocess.TimeoutExpired as e:
        returncode = -1
        stdout = (e.stdout.decode("utf-8", errors="replace") if isinstance(e.stdout, bytes) else (e.stdout or ""))
        stderr = (e.stderr.decode("utf-8", errors="replace") if isinstance(e.stderr, bytes) else (e.stderr or ""))
        timed_out = True

    log_path = run_dir / f"{stem}.log"
    log_path.write_text(stdout + ("\n--- STDERR ---\n" + stderr if stderr else ""), encoding="utf-8")

    abo_path = run_dir / f"{stem}.abo"
    abo_text = abo_path.read_text(encoding="utf-8", errors="replace") if abo_path.exists() else ""

    combined_text = abo_text + "\n" + (stdout or "")

    completed = "Calculation completed" in combined_text
    has_error = "--- !ERROR" in combined_text or returncode != 0

    # ABINIT позначає незбіжність YAML-тегами; текстові фрази залишені як запасний варіант
    def has_warning(tag: str) -> bool:
        return re.search(rf"^\s*---\s*!{tag}\b", combined_text, re.M) is not None

    scf_unconverged = (
        has_warning("ScfConvergenceWarning")
        or "not enough SCF cycles" in combined_text
    )
    nscf_unconverged = has_warning("NscfConvergenceWarning")
    relax_unconverged = (
        has_warning("RelaxConvergenceWarning")
        or "not enough Broyd" in combined_text
    )
    unconverged = scf_unconverged or nscf_unconverged or relax_unconverged

    etotal = _extract_last(
        r"Total energy \(etotal\) \[Ha\]=\s*([-+]?\d+\.\d+(?:[Ee][-+]?\d+)?)",
        combined_text,
    )
    if etotal is None:
        etotal = _extract_last(
            r"etotal\s*:\s*([-+]?\d+\.\d+(?:[Ee][-+]?\d+)?)",
            combined_text,
        )
    if etotal is None:
        etotal = _extract_last(
            r"etotal\s+([-+]?\d+\.\d+(?:[Ee][-+]?\d+)?)",
            combined_text,
        )

    fermi = _extract_last(
        r"Fermi \(or HOMO\) energy \(hartree\)\s*=\s*([-+]?\d+\.\d+(?:[Ee][-+]?\d+)?)",
        combined_text,
    )

    log_tail = "\n".join(combined_text.splitlines()[-40:])
    if stderr:
        log_tail += "\n--- STDERR ---\n" + "\n".join(stderr.splitlines()[-15:])

    ok = bool(completed and not has_error and not timed_out and not unconverged)

    return {
        "ok": ok,
        "timed_out": timed_out,
        "unconverged": unconverged,
        "scf_unconverged": scf_unconverged,
        "relax_unconverged": relax_unconverged,
        "returncode": returncode,
        "run_dir": str(run_dir),
        "abi_path": str(abi_path),
        "abo_path": str(abo_path) if abo_path.exists() else None,
        "log_path": str(log_path),
        "completed": completed,
        "has_error": has_error,
        "etotal_ha": etotal,
        "fermi_ha": fermi,
        "log_tail": log_tail,
        "nscf_unconverged": nscf_unconverged,
    }
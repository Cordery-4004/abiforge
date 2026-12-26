import multiprocessing
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
import io
import zipfile

from utils.runner import run_abinit_local


def _worker(task: dict) -> dict:
    res = run_abinit_local(
        task["abi_content"],
        task["abi_filename"],
        timeout_sec=int(task.get("timeout_sec", 60)),
    )
    res["label"] = task.get("label")
    res["param_value"] = task.get("param_value")
    return res


def run_batch(tasks: list[dict], max_workers: int = 2, progress_cb=None) -> list[dict]:
    """
    Паралельний запуск незалежних задач ABINIT через ProcessPoolExecutor.
    """
    if not tasks:
        return []

    results = []
    mp_ctx = multiprocessing.get_context("spawn")
    total = len(tasks)

    with ProcessPoolExecutor(max_workers=max_workers, mp_context=mp_ctx) as ex:
        future_map = {ex.submit(_worker, t): t for t in tasks}
        done = 0
        for fut in as_completed(future_map):
            done += 1
            try:
                res = fut.result()
            except Exception as e:
                t = future_map[fut]
                res = {
                    "ok": False,
                    "error": str(e),
                    "label": t.get("label"),
                    "param_value": t.get("param_value"),
                    "run_dir": None,
                    "returncode": -1,
                }
            results.append(res)
            if progress_cb:
                progress_cb(done, total, res)

    order = {t["label"]: i for i, t in enumerate(tasks)}
    results.sort(key=lambda r: order.get(r.get("label"), 999))
    return results


def make_zip_from_results(results: list[dict]) -> io.BytesIO:
    """
    Збирає .abi/.abo/.log із кожної теки запуску + summary.csv в один ZIP.
    """
    buf = io.BytesIO()
    summary = ["label,param,ok,etotal_ha,fermi_ha,returncode,run_dir"]

    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for res in results:
            summary.append(
                f"{res.get('label', '')},{res.get('param_value', '')},{res.get('ok')},"
                f"{res.get('etotal_ha', '')},{res.get('fermi_ha', '')},"
                f"{res.get('returncode', '')},{res.get('run_dir', '')}"
            )
            rdir = res.get("run_dir")
            if rdir:
                p = Path(rdir)
                if p.exists():
                    for f in p.iterdir():
                        if f.is_file() and f.suffix in (".abi", ".abo", ".log"):
                            zf.write(f, arcname=f"{p.name}/{f.name}")
        zf.writestr("summary.csv", "\n".join(summary))

    buf.seek(0)
    return buf
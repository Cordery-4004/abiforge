from pathlib import Path

import pandas as pd
import streamlit as st

from utils.batch_runner import run_batch, make_zip_from_results
from utils.renderer import render_template
from utils.runner import abinit_available
from ui.common import is_unsupported, is_blocked
from utils.validator import validate_rendered_abi


def _render_batch_table(batch_results: list[dict], mat: dict, sweep_mode: str, mat_id: str):
    natom = int(mat["natom"])

    valid_etots = [
        float(r["etotal_ha"])
        for r in batch_results
        if r.get("ok") and r.get("etotal_ha") not in (None, "")
    ]
    ref_e = valid_etots[-1] if valid_etots else None

    rows = []
    for r in batch_results:
        ok_flag = bool(r.get("ok"))
        e = float(r["etotal_ha"]) if ok_flag and r.get("etotal_ha") not in (None, "") else None
        delta_mev = (
            round((e - ref_e) * 27211.386 / natom, 3)
            if e is not None and ref_e is not None
            else None
        )
        rows.append({
            "label": r.get("label"),
            "ok": "✓" if ok_flag else "✗",
            "etotal_Ha": e,
            "delta_meV/atom": delta_mev,
            "Fermi_Ha": r.get("fermi_ha"),
            "rc": r.get("returncode"),
            "dir": Path(r["run_dir"]).name if r.get("run_dir") else "",
        })

        st.dataframe(rows, use_container_width=True)

    valid_pairs = [
        (r.get("param_value"), float(r["etotal_ha"]))
        for r in batch_results
        if r.get("ok") and r.get("etotal_ha") not in (None, "")
    ]
    if len(valid_pairs) >= 2 and all(isinstance(p, (int, float)) for p, _ in valid_pairs):
        df_chart = pd.DataFrame({
            sweep_mode: [p for p, _ in valid_pairs],
            "etotal_Ha": [e for _, e in valid_pairs],
        }).sort_values(by=sweep_mode).set_index(sweep_mode)
        st.line_chart(df_chart)

    zip_buf = make_zip_from_results(batch_results)
    try:
        st.download_button(
            "📦 Завантажити ZIP результатів серії",
            data=zip_buf,
            file_name=f"{mat_id}_{sweep_mode}_batch.zip",
            mime="application/zip",
            key=f"zip_{sweep_mode}_{mat_id}",
            on_click="ignore",
        )
    except TypeError:
        # сумісність зі старішими версіями Streamlit
        st.download_button(
            "📦 Завантажити ZIP результатів серії",
            data=zip_buf,
            file_name=f"{mat_id}_{sweep_mode}_batch.zip",
            mime="application/zip",
            key=f"zip_{sweep_mode}_{mat_id}",
        )


def render_convergence(intent_state: dict, mat_state: dict):
    st.divider()
    st.subheader("4. Convergence helper (серія SCF)")
    st.caption("Для convergence-серій використовується шаблон `scf_bulk.abi.j2`.")

    mat = mat_state["mat"]
    mat_id = mat_state["mat_id"]
    context = mat_state["context"]

    disabled = is_blocked(intent_state, mat_state)

    sweep_mode = st.radio("Що змінювати в серії:", ["ecut", "ngkpt"], horizontal=True)

    if sweep_mode == "ecut":
        ecut_list_str = st.text_input("Значення ecut (Ha) через кому:", value="16, 18, 20, 22, 24")
        k_list_str = ""
        values_str = ecut_list_str
    else:
        k_list_str = st.text_input(
            "Значення k (N для N×N×N) або трійки через ';':",
            value="4, 6, 8",
        )
        st.caption("Приклади: `4, 6, 8` → `4 4 4`, `6 6 6`, `8 8 8`; або `4 4 4; 6 6 6`")
        ecut_list_str = ""
        values_str = k_list_str

    bc1, bc2 = st.columns(2)
    with bc1:
        max_workers = int(st.number_input(
            "Паралельних процесів (ядер)",
            min_value=1, max_value=8, value=2, step=1,
        ))
    with bc2:
        batch_timeout = int(st.number_input(
            "Таймаут на один запуск (сек)",
            min_value=10, max_value=600, value=90, step=10,
        ))

    if not abinit_available():
        st.info("`abinit` не знайдено в PATH — batch запуск вимкнено.")
        return
    if disabled:
        st.warning("Виправте помилки конфігурації у блоці 2/3 перед batch-запуском.")
        return

    sig = (
        f"{mat_id}|{context.get('acell')}|{context.get('ecut')}|"
        f"{context.get('ngkpt')}|{sweep_mode}|{values_str}|{batch_timeout}"
    )

    if st.button("🚀 Запустити серію (Batch)"):
        tasks = []
        base_ctx = dict(context)

        if sweep_mode == "ecut":
            rec = mat_state.get("ecut_rec") or float(context["ecut"])
            default_ecuts = ", ".join(f"{rec + d:g}" for d in (-8, -4, 0, 4, 8))
            ecut_list_str = st.text_input(
                "Значення ecut (Ha) через кому:",
                value=default_ecuts,
                key=f"conv_ecuts_{mat_id}",
            )
            k_list_str = ""
            try:
                vals = sorted(set(float(x) for x in raw))
            except ValueError:
                st.error("Некоректні значення ecut.")
                return
            for v in vals:
                ctx_i = dict(base_ctx)
                ctx_i["ecut"] = v
                fname = f"{mat_id}_scf_bulk_ecut{v:g}.abi"
                tasks.append({
                    "label": f"ecut={v:g}",
                    "param_value": v,
                    "abi_filename": fname,
                    "abi_content": render_template("scf_bulk.abi.j2", ctx_i),
                    "timeout_sec": batch_timeout,
                })
        else:
            raw_parts = [x.strip() for x in k_list_str.split(";") if x.strip()]
            if len(raw_parts) == 1 and "," in raw_parts[0]:
                raw_parts = [x.strip() for x in raw_parts[0].split(",") if x.strip()]

            seen_k = set()
            parsed_k = []
            for part in raw_parts:
                toks = part.replace(",", " ").split()
                try:
                    if len(toks) == 1:
                        n = int(toks[0])
                        a = b = c = n
                    elif len(toks) == 3:
                        a, b, c = map(int, toks)
                    else:
                        st.error(f"Некоректний ngkpt: {part}")
                        return
                except ValueError:
                    st.error(f"Некоректне значення k: {part}")
                    return

                if min(a, b, c) <= 0:
                    st.error(f"Значення k мають бути > 0: {part}")
                    return

                kstr = f"{a} {b} {c}"
                if kstr in seen_k:
                    continue
                seen_k.add(kstr)
                parsed_k.append((a * b * c, kstr))

            parsed_k.sort(key=lambda x: x[0])
            for vol, kstr in parsed_k:
                ctx_i = dict(base_ctx)
                ctx_i["ngkpt"] = kstr
                safe_k = kstr.replace(" ", "x")
                fname = f"{mat_id}_scf_bulk_k{safe_k}.abi"
                tasks.append({
                    "label": f"k={safe_k}",
                    "param_value": vol,
                    "abi_filename": fname,
                    "abi_content": render_template("scf_bulk.abi.j2", ctx_i),
                    "timeout_sec": batch_timeout,
                })

        if not tasks:
            st.error("Список задач порожній.")
            return

        first_text = tasks[0]["abi_content"] if tasks else ""
        if first_text:
            rw = validate_rendered_abi(first_text)
            if rw:
                st.warning("Попередження з аналізу .abi (перше завдання):\n- " + "\n- ".join(rw))
                
        progress = st.progress(0.0, text="Підготовка...")

        def _cb(done, total, res):
            progress.progress(
                done / total,
                text=f"Виконано {done}/{total}: {res.get('label')} (ok={res.get('ok')})",
            )

        with st.spinner("Batch виконується..."):
            batch_results = run_batch(tasks, max_workers=max_workers, progress_cb=_cb)
        progress.progress(1.0, text="Готово")

        st.session_state["batch"] = (sig, batch_results, sweep_mode, mat, mat_id)

    saved = st.session_state.get("batch")
    if saved and saved[0] == sig:
        _, saved_results, saved_mode, saved_mat, saved_mat_id = saved
        _render_batch_table(saved_results, saved_mat, saved_mode, saved_mat_id)
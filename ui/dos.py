from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st

from utils.dos_parser import list_runs_with_dos, load_dos_for_run
from utils.renderer import render_template
from utils.runner import RUNS_DIR, abinit_available, run_abinit_local
from utils.open_path import open_in_file_manager


def _plot_dos(dos_data: dict):
    df = pd.DataFrame({
        "E - E_F (eV)": dos_data["energies_ev"],
        "DOS (states/eV/cell)": dos_data["dos_per_ev"],
    })
    line = alt.Chart(df).mark_line(color="#4C9AFF").encode(
        x=alt.X("E - E_F (eV):Q", title="E - E_F (eV)"),
        y=alt.Y("DOS (states/eV/cell):Q", title="DOS (states / eV / cell)"),
        tooltip=["E - E_F (eV):Q", "DOS (states/eV/cell):Q"],
    )
    rule = alt.Chart(pd.DataFrame({"x": [0.0]})).mark_rule(
        color="#FF6B6B", strokeDash=[4, 4]
    ).encode(x="x:Q")

    st.altair_chart((line + rule).interactive(), use_container_width=True)

    c1, c2 = st.columns([4, 1])
    with c1:
        st.caption(
            f"Файл: `{dos_data['path']}` · E_F = {dos_data['fermi_ha']:.5f} Ha "
            f"({dos_data['fermi_ev']:.3f} eV, {dos_data['fermi_source']}) · точок: {dos_data['n_points']}"
        )
    with c2:
        if st.button("📂 Тека запуску", key=f"open_dos_{Path(dos_data['run_dir']).name}"):
            ok, msg = open_in_file_manager(Path(dos_data["run_dir"]))
            if ok:
                st.success(msg)
            else:
                st.error(msg)


def render_dos(intent_state: dict, mat_state: dict):
    st.subheader("5. Density of States (DOS)")
    st.caption("SCF → NSCF + DOS для обраного матеріалу або перегляд уже виконаних запусків із `runs/`.")

    mat_id = mat_state["mat_id"]
    context = mat_state["context"]
    disabled = bool(mat_state.get("errors") or mat_state.get("missing"))

    st.markdown("#### Запустити SCF + DOS для поточного матеріалу")

    if disabled:
        st.warning("Спочатку виправте помилки/відсутні псевдо у табі «2. Матеріал».")
    elif not abinit_available():
        st.info("`abinit` не знайдено в PATH — локальний запуск вимкнено.")
    else:
        c1, c2, c3 = st.columns(3)
        with c1:
            dos_kgrid = st.text_input("DOS k-сітка (N×N×N)", value="8 8 8", key=f"dos_kgrid_{mat_id}")
        with c2:
            nbdbuf = context["nbdbuf_dos"]
            dos_nband = int(st.number_input(
                "nband (DOS)",
                min_value=mat_state["nocc"] + nbdbuf + 4,
                max_value=200,
                value=context["nband_dos"],
                step=2,
                key=f"dos_nband_{mat_id}",
            ))
        with c3:
            dos_timeout = int(st.number_input(
                "Таймаут (сек)", min_value=10, max_value=600, value=180, step=10,
                key=f"dos_timeout_{mat_id}",
            ))

        if st.button("🚀 Запустити SCF + DOS", key=f"run_dos_{mat_id}"):
            ctx = dict(context)
            ctx["ngkpt_dos"] = dos_kgrid
            ctx["nband_dos"] = dos_nband
            abi_content = render_template("scf_dos.abi.j2", ctx)
            abi_filename = f"{mat_id}_scf_dos.abi"

            with st.spinner(f"ABINIT виконує SCF + DOS (таймаут {dos_timeout} с)..."):
                res = run_abinit_local(abi_content, abi_filename, timeout_sec=dos_timeout)

            if res.get("ok"):
                st.success(f"Розрахунок завершено! Тека: `{res['run_dir']}`")
                st.session_state["dos_last_dir"] = res["run_dir"]
            chosen_dir = RUNS_DIR / chosen_name
            try:
                dos_data = load_dos_for_run(chosen_dir)
            except ValueError as e:
                st.error(str(e))
                return

            if dos_data:
                _plot_dos(dos_data)
            else:
                st.warning("Не вдалося розпарсити DOS із цього запуску.")

    st.divider()
    st.markdown("#### Перегляд DOS із виконаних запусків (`runs/`)")

    runs = list_runs_with_dos(RUNS_DIR)
    if not runs:
        st.info("У теці `runs/` ще немає запусків із файлом `*_DOS`.")
        return

    run_names = [p.name for p in runs]
    default_idx = 0
    last_dir = st.session_state.get("dos_last_dir")
    if last_dir and Path(last_dir).name in run_names:
        default_idx = run_names.index(Path(last_dir).name)

    if (
        "dos_run_select" not in st.session_state
        or st.session_state["dos_run_select"] not in run_names
    ):
        st.session_state["dos_run_select"] = run_names[default_idx]

    chosen_name = st.selectbox(
        "Оберіть запуск із DOS:",
        run_names,
        key="dos_run_select",
    )
    
    chosen_dir = RUNS_DIR / chosen_name
    dos_data = load_dos_for_run(chosen_dir)
    if dos_data:
        _plot_dos(dos_data)
    else:
        st.warning("Не вдалося розпарсити DOS із цього запуску.")
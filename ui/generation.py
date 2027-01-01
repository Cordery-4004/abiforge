import streamlit as st

from ui.common import is_unsupported, is_blocked
from utils.renderer import render_template
from utils.runner import abinit_available, run_abinit_local
from utils.validator import validate_rendered_abi


def render_generation(intent_state: dict, mat_state: dict):
    st.subheader("3. Генерація та запуск .abi")

    wf = intent_state["selected_wf"]
    template_name = wf["template"] if wf else "scf_bulk.abi.j2"
    wf_id = wf["id"] if wf else "scf_bulk"

    mat_id = mat_state["mat_id"]
    context = mat_state["context"]

    abi_filename = f"{mat_id}_{wf_id}.abi"

    unsupported_intent = is_unsupported(intent_state)
    disabled = is_blocked(intent_state, mat_state)

    if unsupported_intent:
        st.error(
            "Для обраного бланку ще немає відповідного шаблону "
            "(spin/slab/phonon/bands або невідома комбінація). "
            "Генерацію заблоковано, щоб не отримати хибний .abi."
        )

    timeout_sec = int(st.number_input(
        "Таймаут запуску ABINIT (сек)",
        min_value=5, max_value=600, value=60, step=5,
    ))

    col1, col2 = st.columns([1, 1])
    with col1:
        gen_clicked = st.button("⚙️ Згенерувати .abi", disabled=disabled)
    with col2:
        run_clicked = st.button(
            "🚀 Запустити ABINIT локально",
            disabled=disabled or not abinit_available(),
        )

    if not abinit_available():
        st.info("`abinit` не знайдено в PATH — локальний запуск вимкнено, але генерація .abi працює.")

    if gen_clicked or run_clicked:
        abi_content = render_template(template_name, context)
        st.success(f"Файл згенеровано: `{wf_id}` ({template_name}) для `{mat_id}`")
        st.code(abi_content, language="text")
        rendered_warnings = validate_rendered_abi(abi_content)
        if rendered_warnings:
            st.warning(
                "Попередження з аналізу .abi:\n- " + "\n- ".join(rendered_warnings)
            )
        try:
            st.download_button(
                "Завантажити .abi",
                data=abi_content,
                file_name=abi_filename,
                mime="text/plain",
                on_click="ignore",
            )
        except TypeError:
            st.download_button(
                "Завантажити .abi",
                data=abi_content,
                file_name=abi_filename,
                mime="text/plain",
            )

        if run_clicked:
            with st.spinner(f"ABINIT рахує (таймаут {timeout_sec} с)..."):
                res = run_abinit_local(abi_content, abi_filename, timeout_sec=timeout_sec)

            if res.get("ok"):
                st.success(f"Розрахунок завершено успішно! Тека: `{res['run_dir']}`")
                c1, c2 = st.columns(2)
                c1.metric("etotal (Ha)", res.get("etotal_ha") or "—")
                c2.metric("Fermi (Ha)", res.get("fermi_ha") or "—")
            else:
                st.error(
                    f"Запуск невдався (returncode={res.get('returncode')}): "
                    f"{res.get('error', 'див. лог')}"
                )
                if res.get("timed_out"):
                    st.warning("Перевищено таймаут.")
                if res.get("scf_unconverged"):
                    st.warning("SCF не збігся за nstep — результат позначено як невдалий.")
                if res.get("nscf_unconverged"):
                    st.warning("NSCF не збігся за nstep — результат позначено як невдалий.")
                if res.get("relax_unconverged"):
                    st.warning("Релаксація не збіглася за ntime — результат позначено як невдалий.")

            if res.get("log_tail"):
                with st.expander("Останні рядки виводу / .abo"):
                    st.code(res["log_tail"], language="text")
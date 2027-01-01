from pathlib import Path

import streamlit as st

from utils.open_path import open_in_file_manager


def is_unsupported(intent_state: dict) -> bool:
    return bool(not intent_state.get("results")) or bool(intent_state.get("spin_polarized"))


def is_blocked(intent_state: dict, mat_state: dict) -> bool:
    return bool(
        is_unsupported(intent_state)
        or mat_state.get("errors")
        or mat_state.get("missing")
    )

def render_last_run(state_key: str):
    run_dir = st.session_state.get(state_key)
    if not run_dir:
        return
    st.caption(f"Останній запуск: `{run_dir}`")
    if st.button("📂 Відкрити теку", key=f"open_{state_key}"):
        ok, msg = open_in_file_manager(Path(run_dir))
        if ok:
            st.success(msg)
        else:
            st.error(msg)
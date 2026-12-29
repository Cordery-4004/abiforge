from pathlib import Path

import pandas as pd
import streamlit as st

from utils.open_path import open_in_file_manager
from utils.run_history import get_run_history

def _select_dos_run(run_name: str):
    st.session_state["dos_run_select"] = run_name

def render_history():
    st.subheader("6. Історія запусків")
    st.caption(
        "Усі запуски, що лежать у `runs/`. Кнопка 📂 відкриває теку у файловому "
        "менеджері (локально). Натискання на рядок таблиці показує шлях і деталі."
    )

    entries = get_run_history()
    if not entries:
        st.info("У теці `runs/` ще немає запусків.")
        return

    c1, c2, c3 = st.columns([2, 1, 1])
    with c1:
        q = st.text_input("Фільтр за назвою / матеріалом / воркфлоу:", value="")
    with c2:
        only_dos = st.checkbox("Тільки з DOS", value=False)
    with c3:
        only_ok = st.checkbox("Тільки успішні", value=False)

    q_low = q.strip().lower()
    filtered = []
    for e in entries:
        if q_low and q_low not in e["name"].lower() and q_low not in e["mat_id"].lower() and q_low not in e["wf_id"].lower():
            continue
        if only_dos and not e["has_dos"]:
            continue
        if only_ok and not e["completed"]:
            continue
        filtered.append(e)

    st.write(f"Знайдено запусків: **{len(filtered)}** (із {len(entries)})")

    df = pd.DataFrame([
        {
            "час": e["mtime"],
            "матеріал": e["mat_id"],
            "воркфлоу": e["wf_id"],
            "completed": "✓" if e["completed"] else "✗",
            "etotal_Ha": e["etotal_ha"],
            "Fermi_Ha": e["fermi_ha"],
            "DOS": "✓" if e["has_dos"] else "—",
            "назва теки": e["name"],
        }
        for e in filtered
    ])
    if df.empty:
        st.warning("Під фільтр нічого не підходить.")
        return

    st.dataframe(df, use_container_width=True)

    st.divider()
    st.markdown("#### Дії з вибраним запуском")

    names = [e["name"] for e in filtered]
    selected_name = st.selectbox("Оберіть запуск:", names, key="hist_select")
    selected = next(e for e in filtered if e["name"] == selected_name)

    st.code(selected["path"], language="text")

    d1, d2 = st.columns(2)
    with d1:
        if st.button("📂 Відкрити теку", key=f"hist_open_{selected['name']}"):
            ok, msg = open_in_file_manager(Path(selected["path"]))
            if ok:
                st.success(msg)
            else:
                st.error(msg)
    with d2:
        if selected["has_dos"]:
            st.caption(f"DOS-файл: `{selected['dos_path']}`")
            st.button(
                "📈 Показати DOS (перейти в таб 5)",
                key=f"hist_dos_{selected['name']}",
                on_click=_select_dos_run,
                args=(selected["name"],),
            )
            st.caption("Після натискання перейдіть у таб «5. DOS» — запуск уже буде обраний.")
        else:
            st.caption("У цьому запуску немає файлу `*_DOS`.")
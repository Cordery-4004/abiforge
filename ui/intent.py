import streamlit as st
from utils.index_search import search


def render_intent():
    st.subheader("1. Бланк запиту")

    c1, c2 = st.columns(2)
    with c1:
        goal = st.selectbox("Мета розрахунку", ["scf", "relax", "dos", "bands", "phonon"])
        periodicity = st.selectbox("Періодичність", ["periodic", "isolated", "slab"])
    with c2:
        nspecies = int(st.number_input(
            "Кількість хімічних видів (ntypat)",
            min_value=1, max_value=5, value=1, step=1,
        ))
        is_metal = st.checkbox("Метал", value=False)
        spin_polarized = st.checkbox("Спін-поляризований", value=False)

    intent = {
        "goal": goal,
        "periodicity": periodicity,
        "nspecies": nspecies,
        "electronic": "metal" if is_metal else "insulator",
        "spin": "polarized" if spin_polarized else "unpolarized",
        "chain": "multi" if goal in ("relax", "dos", "bands", "phonon") else "single",
    }

    results = search(intent)
    selected_wf = None

    if not results:
        st.warning("Під цей бланк шаблону ще немає - генерація заблокована.")
    else:
        titles = [f"{r['wf']['title']} ({r['wf']['id']})" for r in results]
        idx = st.selectbox("Знайдений шаблон за бланком", range(len(titles)),
                           format_func=lambda i: titles[i])
        selected_wf = results[idx]["wf"]
        st.markdown(f"**Активний воркфлоу:** `{selected_wf['id']}` → `{selected_wf['template']}`")
        if selected_wf.get("description"):
            st.caption(selected_wf["description"])
        with st.expander("Чому саме цей шаблон"):
            for field, det in results[idx]["details"].items():
                st.write(f"- `{field}`: {'✓' if det['ok'] else '✗'} (+{det['pts']})")

    return {
        "intent": intent,
        "results": results,
        "selected_wf": selected_wf,
        "spin_polarized": spin_polarized,
        "goal": goal,
        "periodicity": periodicity,
        "nspecies": nspecies,
    }
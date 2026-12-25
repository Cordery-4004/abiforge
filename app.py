import json
from pathlib import Path

import streamlit as st

from utils.index_search import search
from utils.renderer import render_template

st.set_page_config(page_title="ABINIT Generator", page_icon="🧪")
st.title("ABINIT Input Generator")

if "selected_wf" not in st.session_state:
    st.session_state.selected_wf = None
if "search_results" not in st.session_state:
    st.session_state.search_results = []

# ---------- 1. Бланк запиту ----------
st.subheader("1. Бланк запиту")

c1, c2 = st.columns(2)
with c1:
    goal = st.selectbox("Мета розрахунку", ["scf", "relax", "dos", "bands", "phonon"])
    periodicity = st.selectbox("Періодичність", ["periodic", "isolated", "slab"])
with c2:
    nspecies = int(st.number_input("Кількість хімічних видів (ntypat)",
                                   min_value=1, max_value=5, value=1, step=1))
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

if st.button("🔍 Знайти шаблон за бланком"):
    results = search(intent)
    st.session_state.search_results = results
    if not results:
        st.session_state.selected_wf = None
        st.error("Під цей бланк шаблону ще немає.")
    else:
        st.session_state.selected_wf = results[0]["wf"]

if st.session_state.search_results:
    results = st.session_state.search_results
    st.success(f"Знайдено варіантів: {len(results)}")
    titles = [f"{r['wf']['title']} ({r['wf']['id']})" for r in results]
    idx = st.selectbox(
        "Оберіть шаблон",
        range(len(titles)),
        format_func=lambda i: titles[i],
        key="wf_choice",
    )
    st.session_state.selected_wf = results[idx]["wf"]
    chosen = st.session_state.selected_wf

    st.markdown(f"**Обраний воркфлоу:** `{chosen['id']}` → файл `{chosen['template']}`")
    if chosen.get("description"):
        st.caption(chosen["description"])

    with st.expander("Деталі збігу"):
        for field, det in results[idx]["details"].items():
            st.write(f"- `{field}`: {'✓' if det['ok'] else '✗'} (+{det['pts']})")

# ---------- 2. Параметри Si (MVP) ----------
st.subheader("2. Параметри Si (MVP)")

preset_path = Path(__file__).parent / "presets" / "si.json"
with open(preset_path, "r", encoding="utf-8") as f:
    preset = json.load(f)

acell = st.number_input("acell (Bohr)", value=float(preset["acell"]), format="%.4f")
ecut = st.number_input("ecut (Hartree)", value=float(preset["ecut"]), format="%.2f")
znucl = int(st.number_input("znucl", value=int(preset["znucl"]), step=1))
ngkpt = st.text_input("ngkpt", value=preset["ngkpt"])
toldfe = st.text_input("toldfe", value=preset["toldfe"])
ntime = int(st.number_input("ntime (для релаксації)", min_value=5, max_value=200, value=20, step=1))

# ---------- 3. Генерація .abi за обраним шаблоном ----------
st.subheader("3. Генерація .abi")

if st.session_state.selected_wf is None:
    st.info("Спочатку знайдіть шаблон у блоці 1 (або буде використано scf_bulk за замовчуванням).")

if st.button("⚙️ Згенерувати .abi"):
    wf = st.session_state.selected_wf
    template_name = wf["template"] if wf else "scf_bulk.abi.j2"
    wf_id = wf["id"] if wf else "scf_bulk"

    context = {
        "material_name": "Si",
        "acell": acell,
        "ecut": ecut,
        "znucl": znucl,
        "ngkpt": ngkpt,
        "toldfe": toldfe,
        "ntime": ntime,
    }
    abi_content = render_template(template_name, context)

    st.success(f"Файл згенеровано за шаблоном `{wf_id}` ({template_name})")
    st.code(abi_content, language="text")
    st.download_button(
        label="Завантажити .abi",
        data=abi_content,
        file_name=f"si_{wf_id}.abi",
        mime="text/plain",
    )
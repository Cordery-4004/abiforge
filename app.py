import json
from pathlib import Path

import streamlit as st

from utils.renderer import render_template
from utils.index_search import search

st.set_page_config(page_title="ABINIT Generator", page_icon="🧪")
st.title("ABINIT Input Generator")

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
    if not results:
        st.error("Під цей бланк шаблону ще немає.")
    else:
        st.success(f"Знайдено варіантів: {len(results)}")
        for i, res in enumerate(results, 1):
            wf = res["wf"]
            st.markdown(f"**{i}. {wf['title']}** — `{wf['id']}` · score={res['score']:.2f}")
            if wf.get("description"):
                st.caption(wf["description"])
            with st.expander("Чому саме цей шаблон"):
                for field, det in res["details"].items():
                    st.write(f"- `{field}`: {'✓' if det['ok'] else '✗'} (+{det['pts']})")

# ---------- 2. Параметри Si (MVP, як було) ----------
st.subheader("2. Параметри Si (MVP)")

preset_path = Path(__file__).parent / "presets" / "si.json"
with open(preset_path, "r", encoding="utf-8") as f:
    preset = json.load(f)

acell = st.number_input("acell (Bohr)", value=float(preset["acell"]), format="%.4f")
ecut = st.number_input("ecut (Hartree)", value=float(preset["ecut"]), format="%.2f")
znucl = int(st.number_input("znucl", value=int(preset["znucl"]), step=1))
ngkpt = st.text_input("ngkpt", value=preset["ngkpt"])
toldfe = st.text_input("toldfe", value=preset["toldfe"])

if st.button("⚙️ Згенерувати .abi (Si, scf)"):
    context = {"material_name": "Si", "acell": acell, "ecut": ecut,
               "znucl": znucl, "ngkpt": ngkpt, "toldfe": toldfe}
    abi_content = render_template("scf_bulk.abi.j2", context)
    st.success("Файл згенеровано!")
    st.code(abi_content, language="text")
    st.download_button("Завантажити .abi", data=abi_content,
                       file_name="si_scf.abi", mime="text/plain")
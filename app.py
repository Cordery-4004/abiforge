import json
from pathlib import Path

import streamlit as st

from utils.index_search import search
from utils.renderer import render_template

st.set_page_config(page_title="ABINIT Generator", page_icon="🧪")
st.title("ABINIT Input Generator")

MATERIALS_DIR = Path(__file__).parent / "presets" / "materials"


def load_materials() -> dict:
    items = {}
    for path in sorted(MATERIALS_DIR.glob("*.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        items[data.get("id", path.stem)] = data
    return items


materials = load_materials()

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

results = search(intent)
selected_wf = None

if not results:
    st.warning("Під цей бланк шаблону ще немає — генерація нижче використає scf_bulk як fallback.")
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

# ---------- 2. Вибір матеріалу + параметри ----------
st.subheader("2. Матеріал і параметри")

mat_id = st.selectbox(
    "Матеріал",
    list(materials.keys()),
    format_func=lambda k: materials[k]["title"],
)
mat = materials[mat_id]

if mat["ntypat"] != nspecies:
    st.warning(
        f"Обраний матеріал має {mat['ntypat']} вид(ів) атомів, "
        f"а бланк вказує nspecies={nspecies}. Це різні речі — може бути неконсистентно."
    )

if len(mat.get("pseudos", [])) != mat["ntypat"]:
    st.error("Кількість pseudos у JSON не дорівнює ntypat — файл може не запуститись.")

st.caption(
    f"ntypat: {mat['ntypat']} · natom: {mat['natom']} · "
    f"Z: {mat['znucl']} · pseudos: {mat.get('pseudos')}"
)

acell = st.number_input("acell (Bohr)", value=float(mat["acell"]),
                        format="%.4f", key=f"acell_{mat_id}")
ecut = st.number_input("ecut (Hartree)", value=float(mat["ecut"]),
                       format="%.2f", key=f"ecut_{mat_id}")
ngkpt = st.text_input("ngkpt", value=mat["ngkpt"], key=f"ngkpt_{mat_id}")
toldfe = st.text_input("toldfe", value=mat["toldfe"], key=f"toldfe_{mat_id}")
ntime = int(st.number_input("ntime (для релаксації)", min_value=5, max_value=200,
                            value=int(mat.get("ntime", 20)), step=1,
                            key=f"ntime_{mat_id}"))

pp_dirpath = st.text_input(
    "pp_dirpath (абсолютний шлях до теки з псевдо)",
    value="/home/cordery/abinit-pseudos",
    help="Тека, де лежать файли .psp8. Наприклад: /home/user/abinit-pseudos",
)

# ---------- 3. Генерація ----------
st.subheader("3. Генерація .abi")

if st.button("⚙️ Згенерувати .abi"):
    wf = selected_wf
    template_name = wf["template"] if wf else "scf_bulk.abi.j2"
    wf_id = wf["id"] if wf else "scf_bulk"

    context = {
        "material_name": mat["title"],
        "acell": acell,
        "ecut": ecut,
        "ntypat": mat["ntypat"],
        "znucl": mat["znucl"],
        "pseudos": mat.get("pseudos", []),
        "natom": mat["natom"],
        "typat": mat["typat"],
        "rprim": mat["rprim"],
        "xred": mat["xred"],
        "ngkpt": ngkpt,
        "toldfe": toldfe,
        "ntime": ntime,
        "pp_dirpath": pp_dirpath,
    }
    abi_content = render_template(template_name, context)

    st.success(f"Файл згенеровано: `{wf_id}` ({template_name}) для `{mat_id}`")
    st.code(abi_content, language="text")
    st.download_button("Завантажити .abi", data=abi_content,
                       file_name=f"{mat_id}_{wf_id}.abi", mime="text/plain")

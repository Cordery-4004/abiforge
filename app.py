import json
from pathlib import Path

import streamlit as st

from utils.index_search import search
from utils.renderer import render_template
from utils.pseudo_manager import PSEUDO_DIR, resolve_pseudos, download_missing
from utils.validator import validate_config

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

acell = st.number_input("acell (Bohr)", value=float(mat["acell"]),
                        format="%.4f", key=f"acell_{mat_id}")
ecut = st.number_input("ecut (Hartree)", value=float(mat["ecut"]),
                       format="%.2f", key=f"ecut_{mat_id}")
ngkpt = st.text_input("ngkpt", value=mat["ngkpt"], key=f"ngkpt_{mat_id}")
toldfe = st.text_input("toldfe", value=mat["toldfe"], key=f"toldfe_{mat_id}")
ntime = int(st.number_input("ntime (для релаксації)", min_value=5, max_value=200,
                            value=int(mat.get("ntime", 20)), step=1,
                            key=f"ntime_{mat_id}"))

# --- Псевдопотенціали ---
pseudos_resolved, missing = resolve_pseudos(mat["znucl"])

st.caption(
    f"ntypat: {mat['ntypat']} · natom: {mat['natom']} · Z: {mat['znucl']} · "
    f"is_metal: {mat.get('is_metal', False)}"
)
st.caption(f"pp_dirpath: {PSEUDO_DIR}")
st.caption(f"pseudos: {pseudos_resolved}")

if missing:
    names = ", ".join(
        f"{z} ({entry['symbol'] if entry else 'немає в index.json'})" for z, entry in missing
    )
    st.warning(f"Відсутні файли псевдопотенціалів: {names}")
    if st.button("⬇️ Завантажити відсутні псевдо"):
        try:
            download_missing(missing)
            st.success("Завантажено! Оновлюю сторінку...")
            st.rerun()
        except Exception as e:
            st.error(f"Помилка завантаження: {e}")

# --- Валідація ---
params = {
    "ecut": ecut,
    "ngkpt": ngkpt,
    "toldfe": toldfe,
    "ntime": ntime,
    "occopt": mat.get("occopt"),
    "tsmear": mat.get("tsmear"),
}
errors, warnings = validate_config(mat, params, pseudos_resolved)

if errors:
    st.error("Помилки конфігурації:\n- " + "\n- ".join(errors))
if warnings:
    st.warning("Попередження:\n- " + "\n- ".join(warnings))

# ---------- 3. Генерація ----------
st.subheader("3. Генерація .abi")

if st.button("⚙️ Згенерувати .abi", disabled=bool(errors or missing)):
    wf = selected_wf
    template_name = wf["template"] if wf else "scf_bulk.abi.j2"
    wf_id = wf["id"] if wf else "scf_bulk"

    context = {
        "material_name": mat["title"],
        "acell": acell,
        "ecut": ecut,
        "ntypat": mat["ntypat"],
        "znucl": mat["znucl"],
        "pseudos": pseudos_resolved,
        "natom": mat["natom"],
        "typat": mat["typat"],
        "rprim": mat["rprim"],
        "xred": mat["xred"],
        "ngkpt": ngkpt,
        "toldfe": toldfe,
        "ntime": ntime,
        "pp_dirpath": str(PSEUDO_DIR),
        "occopt": mat.get("occopt") if mat.get("is_metal") else None,
        "tsmear": mat.get("tsmear") if mat.get("is_metal") else None,
    }
    abi_content = render_template(template_name, context)

    st.success(f"Файл згенеровано: `{wf_id}` ({template_name}) для `{mat_id}`")
    st.code(abi_content, language="text")
    st.download_button("Завантажити .abi", data=abi_content,
                       file_name=f"{mat_id}_{wf_id}.abi", mime="text/plain")
import streamlit as st

from utils.materials import load_materials
from ui.intent import render_intent
from ui.material import render_material
from ui.generation import render_generation
from ui.convergence import render_convergence
from ui.dos import render_dos
from ui.history import render_history

st.set_page_config(
    page_title="AbiForge — ABINIT Generator",
    page_icon="🧪",
    layout="wide",
)
st.title("AbiForge — ABINIT Input Generator")

materials = load_materials()

tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    "1. Бланк",
    "2. Матеріал",
    "3. Генерація",
    "4. Convergence",
    "5. DOS",
    "6. Історія",
])

with tab1:
    intent_state = render_intent()
with tab2:
    mat_state = render_material(materials, intent_state)
with tab3:
    render_generation(intent_state, mat_state)
with tab4:
    render_convergence(intent_state, mat_state)
with tab5:
    render_dos(intent_state, mat_state)
with tab6:
    render_history()

with st.sidebar:
    st.header("Поточний вибір")
    st.write(f"Матеріал: `{mat_state['mat_id']}`")
    wf = intent_state.get("selected_wf")
    st.write(f"Воркфлоу: `{wf['id'] if wf else '—'}`")
    if mat_state.get("ecut_rec"):
        st.write(f"ecut hint: `{mat_state['ecut_rec']:g} Ha`")
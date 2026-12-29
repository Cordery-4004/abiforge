import streamlit as st

from utils.materials import load_materials
from ui.intent import render_intent
from ui.material import render_material
from ui.generation import render_generation
from ui.convergence import render_convergence

st.set_page_config(
    page_title="AbiForge — ABINIT Generator",
    page_icon="🧪",
    layout="wide",
)
st.title("AbiForge — ABINIT Input Generator")

materials = load_materials()

tab1, tab2, tab3, tab4 = st.tabs([
    "1. Бланк",
    "2. Матеріал",
    "3. Генерація",
    "4. Convergence",
])

with tab1:
    intent_state = render_intent()
with tab2:
    mat_state = render_material(materials, intent_state)
with tab3:
    render_generation(intent_state, mat_state)
with tab4:
    render_convergence(intent_state, mat_state)

# --- Sidebar (пункт 5) ---
with st.sidebar:
    st.header("Поточний вибір")
    st.write(f"Матеріал: `{mat_state['mat_id']}`")
    wf = intent_state.get("selected_wf")
    st.write(f"Воркфлоу: `{wf['id'] if wf else '—'}`")
    if mat_state.get("ecut_rec"):
        st.write(f"ecut hint: `{mat_state['ecut_rec']:g} Ha`")
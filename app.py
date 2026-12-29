import streamlit as st

from utils.materials import load_materials
from ui.intent import render_intent
from ui.material import render_material
from ui.generation import render_generation
from ui.convergence import render_convergence

st.set_page_config(page_title="ABINIT Generator", page_icon="🧪")
st.title("ABINIT Input Generator")

materials = load_materials()

intent_state = render_intent()
mat_state = render_material(materials, intent_state)
render_generation(intent_state, mat_state)
render_convergence(intent_state, mat_state)
import json
from pathlib import Path

import streamlit as st

from utils.renderer import render_template

st.set_page_config(page_title="ABINIT Generator", page_icon="🧪")
st.title("ABINIT Input Generator")

material = st.selectbox("Оберіть матеріал:", ["Si"])

preset_path = Path(__file__).parent / "presets" / f"{material.lower()}.json"
with open(preset_path, "r", encoding="utf-8") as f:
    preset = json.load(f)

st.subheader("Параметри розрахунку")
acell = st.number_input("acell (Bohr)", value=float(preset["acell"]), format="%.4f")
ecut = st.number_input("ecut (Hartree)", value=float(preset["ecut"]), format="%.2f")
znucl = st.number_input("znucl (atomic number)", value=int(preset["znucl"]), step=1)
ngkpt = st.text_input("ngkpt (kx ky kz)", value=preset["ngkpt"])
toldfe = st.text_input("toldfe", value=preset["toldfe"])

if st.button("Згенерувати .abi"):
    context = {
        "material_name": material,
        "acell": acell,
        "ecut": ecut,
        "znucl": int(znucl),
        "ngkpt": ngkpt,
        "toldfe": toldfe,
    }
    abi_content = render_template("scf_si.abi.j2", context)

    st.success("Файл згенеровано!")
    st.code(abi_content, language="text")
    st.download_button(
        label="Завантажити .abi",
        data=abi_content,
        file_name=f"{material.lower()}_scf.abi",
        mime="text/plain",
    )
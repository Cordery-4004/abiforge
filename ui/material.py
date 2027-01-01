import streamlit as st

from utils.pseudo_manager import (
    PSEUDO_DIR,
    resolve_pseudos,
    download_missing,
    recommended_ecut,
    recommended_nband,
)
from utils.validator import validate_config


def render_material(materials: dict, intent_state: dict):
    st.subheader("2. Матеріал і параметри")

    mat_id = st.selectbox(
        "Матеріал",
        list(materials.keys()),
        format_func=lambda k: materials[k]["title"],
    )
    mat = materials[mat_id]

    nspecies = intent_state["nspecies"]
    if mat["ntypat"] != nspecies:
        st.warning(
            f"Обраний матеріал має {mat['ntypat']} вид(ів) атомів, "
            f"а бланк вказує nspecies={nspecies}. Це різні речі — може бути неконсистентно."
        )

    ecut_rec = recommended_ecut(mat["znucl"])
    default_ecut = float(mat.get("ecut") or ecut_rec or 45.0)
    c1, c2 = st.columns(2)
    with c1:
        acell = st.number_input("acell (Bohr)", value=float(mat["acell"]),
                                format="%.4f", key=f"acell_{mat_id}")
        ecut = st.number_input("ecut (Hartree)", value=default_ecut,
                               format="%.2f", key=f"ecut_{mat_id}")
        ngkpt = st.text_input("ngkpt", value=mat["ngkpt"], key=f"ngkpt_{mat_id}")
    with c2:
        toldfe = st.text_input("toldfe", value=mat["toldfe"], key=f"toldfe_{mat_id}")
        ntime = int(st.number_input("ntime (для релаксації)", min_value=5, max_value=200,
                                    value=int(mat.get("ntime", 20)), step=1,
                                    key=f"ntime_{mat_id}"))

    ecut_rec = recommended_ecut(mat["znucl"])
    if ecut_rec and float(ecut) < float(ecut_rec):
        st.warning(
            f"ecut={ecut} Ha нижче рекомендованого PseudoDojo hint ({ecut_rec:g} Ha) "
            f"для {mat_id}. Для надійних результатів зробіть convergence-серію по ecut."
        )

    pseudos_resolved, missing = resolve_pseudos(mat["znucl"])

    st.caption(
        f"ntypat: {mat['ntypat']} · natom: {mat['natom']} · Z: {mat['znucl']} · "
        f"is_metal: {mat.get('is_metal', False)}"
    )
    st.caption(f"pp_dirpath: {PSEUDO_DIR}")
    st.caption(f"pseudos: {pseudos_resolved}")

    if missing:
        names = ", ".join(
            f"{z} ({entry['symbol'] if entry else 'немає в index.json'})"
            for z, entry in missing
        )
        st.warning(f"Відсутні файли псевдопотенціалів: {names}")
        if st.button("⬇️ Завантажити відсутні псевдо"):
            try:
                download_missing(missing)
                st.success("Завантажено! Оновлюю сторінку...")
                st.rerun()
            except Exception as e:
                st.error(f"Помилка завантаження: {e}")

    params = {
        "ecut": ecut,
        "ngkpt": ngkpt,
        "toldfe": toldfe,
        "ntime": ntime,
        "occopt": mat.get("occopt"),
        "tsmear": mat.get("tsmear"),
    }
    errors, warnings = validate_config(mat, params, pseudos_resolved)

    nocc, nband_dos, nbdbuf_dos = None, None, 4
    if not missing:
        try:
            nocc, nband_dos = recommended_nband(pseudos_resolved, mat["typat"], nbdbuf_dos)
        except (OSError, ValueError, IndexError) as e:
            errors.append(f"Не вдалося прочитати zion із псевдопотенціалу: {e}")

    if errors:
        st.error("Помилки конфігурації:\n- " + "\n- ".join(errors))
    if warnings:
        st.warning("Попередження:\n- " + "\n- ".join(warnings))


    intent_electronic = intent_state["intent"]["electronic"]
    mat_is_metal = bool(mat.get("is_metal", False))

    if intent_electronic == "metal" and not mat_is_metal:
        st.warning(
            "Бланк вказує «Метал», але матеріал позначений як неметал (is_metal=false). "
            "occopt/tsmear усе одно братимуться з JSON матеріалу."
        )
    if intent_electronic != "metal" and mat_is_metal:
        st.warning(
            "Матеріал металевий (is_metal=true), але в бланку галочка «Метал» не стоїть. "
            "occopt/tsmear усе одно братимуться з JSON матеріалу."
        )

    context = {
        "material_name": mat["title"],
        "acell": acell,
        "ecut": ecut,
        "ntypat": mat["ntypat"],
        "znucl": mat["znucl"],
        "nband_dos": nband_dos,
        "nbdbuf_dos": nbdbuf_dos,
        "pseudos": pseudos_resolved,
        "natom": mat["natom"],
        "typat": mat["typat"],
        "rprim": mat["rprim"],
        "xred": mat["xred"],
        "ngkpt": ngkpt,
        "toldfe": toldfe,
        "ntime": ntime,
        "pp_dirpath": str(PSEUDO_DIR),
        "is_metal": mat.get("is_metal", False),
        "occopt": mat.get("occopt") if mat.get("is_metal") else None,
        "tsmear": mat.get("tsmear") if mat.get("is_metal") else None,
    }

    return {
        "mat_id": mat_id,
        "mat": mat,
        "context": context,
        "pseudos_resolved": pseudos_resolved,
        "missing": missing,
        "errors": errors,
        "warnings": warnings,
        "ecut_rec": ecut_rec,
        "nocc": nocc,
    }
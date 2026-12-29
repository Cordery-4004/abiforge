import json
from pathlib import Path

import streamlit as st

import pandas as pd

from utils.index_search import search
from utils.renderer import render_template
from utils.pseudo_manager import PSEUDO_DIR, resolve_pseudos, download_missing, recommended_ecut
from utils.validator import validate_config
from utils.runner import abinit_available, run_abinit_local
from utils.batch_runner import run_batch, make_zip_from_results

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
ecut_rec = recommended_ecut(mat["znucl"])
if ecut_rec and float(ecut) < float(ecut_rec):
    st.warning(
        f"ecut={ecut} Ha нижче рекомендованого PseudoDojo hint ({ecut_rec:g} Ha) для {mat_id}. "
        "Для надійних результатів зробіть convergence-серію по ecut."
    )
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

# ---------- 3. Генерація та локальний запуск ----------
st.subheader("3. Генерація та запуск .abi")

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
    "is_metal": mat.get("is_metal", False),
}

abi_filename = f"{mat_id}_{wf_id}.abi"
unsupported_intent = bool(not results) or spin_polarized
disabled = bool(errors or missing or unsupported_intent)

timeout_sec = int(st.number_input(
    "Таймаут запуску ABINIT (сек)",
    min_value=5, max_value=600, value=60, step=5,
))

col1, col2 = st.columns([1, 1])
with col1:
    gen_clicked = st.button("⚙️ Згенерувати .abi", disabled=disabled)
with col2:
    run_clicked = st.button("🚀 Запустити ABINIT локально", disabled=disabled or not abinit_available())

if not abinit_available():
    st.info("`abinit` не знайдено в PATH — локальний запуск вимкнено, але генерація .abi працює.")

if gen_clicked or run_clicked:
    abi_content = render_template(template_name, context)
    st.success(f"Файл згенеровано: `{wf_id}` ({template_name}) для `{mat_id}`")
    st.code(abi_content, language="text")
    st.download_button("Завантажити .abi", data=abi_content,
                       file_name=abi_filename, mime="text/plain")

    if run_clicked:
        with st.spinner(f"ABINIT рахує (таймаут {timeout_sec} с)..."):
            res = run_abinit_local(abi_content, abi_filename, timeout_sec=timeout_sec)

        if res.get("ok"):
            st.success(f"Розрахунок завершено успішно! Тека: `{res['run_dir']}`")
            c1, c2 = st.columns(2)
            c1.metric("etotal (Ha)", res.get("etotal_ha") or "—")
            c2.metric("Fermi (Ha)", res.get("fermi_ha") or "—")
        else:
            st.error(f"Запуск невдався (returncode={res.get('returncode')}): {res.get('error', 'див. лог')}")
            if res.get("timed_out"):
                st.warning("Перевищено таймаут.")

        if res.get("log_tail"):
            with st.expander("Останні рядки виводу / .abo"):
                st.code(res["log_tail"], language="text")
                
# ---------- 4. Convergence / Batch запуск (SCF) ----------
st.divider()
st.subheader("4. Convergence helper (серія SCF)")

st.caption("Для convergence-серій використовується шаблон `scf_bulk.abi.j2`.")

sweep_mode = st.radio("Що змінювати в серії:", ["ecut", "ngkpt"], horizontal=True)

if sweep_mode == "ecut":
    ecut_list_str = st.text_input("Значення ecut (Ha) через кому:", value="16, 18, 20, 22, 24")
else:
    k_list_str = st.text_input("Значення k (N для N×N×N) або трійки через ';':", value="4, 6, 8")
    st.caption("Приклади: `4, 6, 8` → `4 4 4`, `6 6 6`, `8 8 8`; або `4 4 4; 6 6 6`")

bc1, bc2 = st.columns(2)
with bc1:
    max_workers = int(st.number_input("Паралельних процесів (ядер)", min_value=1, max_value=8, value=2, step=1))
with bc2:
    batch_timeout = int(st.number_input("Таймаут на один запуск (сек)", min_value=10, max_value=600, value=90, step=10))

if not abinit_available():
    st.info("`abinit` не знайдено в PATH — batch запуск вимкнено.")
elif disabled:
    st.warning("Виправте помилки конфігурації у блоці 2/3 перед batch-запуском.")
else:
    if st.button("🚀 Запустити серію (Batch)"):
        tasks = []
        base_ctx = dict(context)

        if sweep_mode == "ecut":
            raw = [x.strip() for x in ecut_list_str.split(",") if x.strip()]
            try:
                vals = sorted(float(x) for x in raw)
            except ValueError:
                st.error("Некоректні значення ecut.")
                st.stop()
            for v in vals:
                ctx_i = dict(base_ctx)
                ctx_i["ecut"] = v
                fname = f"{mat_id}_scf_bulk_ecut{v:g}.abi"
                tasks.append({
                    "label": f"ecut={v:g}",
                    "param_value": v,
                    "abi_filename": fname,
                    "abi_content": render_template("scf_bulk.abi.j2", ctx_i),
                    "timeout_sec": batch_timeout,
                })
        else:
            raw_parts = [x.strip() for x in k_list_str.split(";") if x.strip()]
            if len(raw_parts) == 1 and "," in raw_parts[0]:
                raw_parts = [x.strip() for x in raw_parts[0].split(",") if x.strip()]
            parsed_k = []
            for part in raw_parts:
                toks = part.replace(",", " ").split()
                if len(toks) == 1:
                    n = int(toks[0])
                    kstr = f"{n} {n} {n}"
                    sort_key = n * n * n
                elif len(toks) == 3:
                    a, b, c = map(int, toks)
                    kstr = f"{a} {b} {c}"
                    sort_key = a * b * c
                else:
                    st.error(f"Некоректний ngkpt: {part}")
                    st.stop()
                parsed_k.append((sort_key, kstr))
            parsed_k.sort(key=lambda x: x[0])
            for _, kstr in parsed_k:
                ctx_i = dict(base_ctx)
                ctx_i["ngkpt"] = kstr
                safe_k = kstr.replace(" ", "x")
                fname = f"{mat_id}_scf_bulk_k{safe_k}.abi"
                tasks.append({
                    "label": f"k={kstr.replace(' ', 'x')}",
                    "param_value": kstr,
                    "abi_filename": fname,
                    "abi_content": render_template("scf_bulk.abi.j2", ctx_i),
                    "timeout_sec": batch_timeout,
                })

        if not tasks:
            st.error("Список задач порожній.")
        else:
            progress = st.progress(0.0, text="Підготовка...")

            def _cb(done, total, res):
                progress.progress(
                    done / total,
                    text=f"Виконано {done}/{total}: {res.get('label')} (ok={res.get('ok')})",
                )

            with st.spinner("Batch виконується..."):
                results = run_batch(tasks, max_workers=max_workers, progress_cb=_cb)
            progress.progress(1.0, text="Готово")

            natom = int(mat["natom"])

            valid_etots = [
                float(r["etotal_ha"])
                for r in results
                if r.get("ok") and r.get("etotal_ha") not in (None, "")
            ]
            ref_e = valid_etots[-1] if valid_etots else None

            rows = []
            for r in results:
                ok_flag = bool(r.get("ok"))
                e = float(r["etotal_ha"]) if ok_flag and r.get("etotal_ha") not in (None, "") else None
                delta_mev = (
                    round((e - ref_e) * 27211.386 / natom, 3)
                    if e is not None and ref_e is not None
                    else ""
                )
                rows.append({
                    "label": r.get("label"),
                    "ok": "✓" if ok_flag else "✗",
                    "etotal_Ha": e if e is not None else None,
                    "delta_meV/atom": delta_mev,
                    "Fermi_Ha": r.get("fermi_ha"),
                    "rc": r.get("returncode"),
                    "dir": Path(r["run_dir"]).name if r.get("run_dir") else "",
                })

            st.dataframe(rows)

            valid_pairs = [
                (r.get("label"), float(r["etotal_ha"]))
                for r in results
                if r.get("ok") and r.get("etotal_ha") not in (None, "")
            ]
            if len(valid_pairs) >= 2:
                df_chart = pd.DataFrame({
                    sweep_mode: [lbl for lbl, _ in valid_pairs],
                    "etotal_Ha": [e for _, e in valid_pairs],
                }).set_index(sweep_mode)
                st.line_chart(df_chart)

            zip_buf = make_zip_from_results(results)
            st.download_button(
                "📦 Завантажити ZIP результатів серії",
                data=zip_buf,
                file_name=f"{mat_id}_{sweep_mode}_batch.zip",
                mime="application/zip",
            )
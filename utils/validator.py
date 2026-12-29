import re


def validate_config(mat: dict, params: dict, pseudos: list[str]) -> tuple[list[str], list[str]]:
    """
    Валідація конфігурації матеріалу і параметрів (до рендеру .abi).
    Повертає (errors, warnings).
    """
    errors, warnings = [], []

    ecut = params.get("ecut")
    if ecut is None or float(ecut) <= 0:
        errors.append("ecut має бути > 0 Hartree.")

    ngkpt_raw = str(params.get("ngkpt", "")).strip()
    parts = ngkpt_raw.split()
    if len(parts) != 3:
        errors.append("ngkpt має складатися з 3 цілих чисел (наприклад '4 4 4').")
    else:
        try:
            if any(int(x) <= 0 for x in parts):
                errors.append("ngkpt: усі компоненти мають бути > 0.")
        except ValueError:
            errors.append("ngkpt має містити цілі числа.")

    ntypat = int(mat.get("ntypat", 0))
    if len(mat.get("znucl", [])) != ntypat:
        errors.append(f"Кількість znucl ({len(mat.get('znucl', []))}) != ntypat ({ntypat}).")
    if len(pseudos) != ntypat:
        errors.append(f"Кількість pseudos ({len(pseudos)}) != ntypat ({ntypat}).")

    if mat.get("is_metal"):
        occopt = mat.get("occopt", params.get("occopt"))
        tsmear = mat.get("tsmear", params.get("tsmear"))
        if occopt is None or int(occopt) < 3:
            errors.append("Для металу потрібно occopt >= 3 (наприклад, 3).")
        if tsmear is None or float(tsmear) <= 0:
            errors.append("Для металу потрібно tsmear > 0 (наприклад, 0.01 Ha).")
    else:
        if mat.get("occopt") not in (None, 1):
            warnings.append("Матеріал позначений як не-метал, але occopt != 1 — перевір.")

    return errors, warnings


def validate_rendered_abi(abi_text: str) -> list[str]:
    """
    Пост-рендер перевірка .abi на типові фізичні неузгодженості.
    Повертає список попереджень (не блокує, лише інформує).
    """
    warnings: list[str] = []

    def has(pattern: str) -> bool:
        return re.search(pattern, abi_text, re.M) is not None

    # 1. prtdos 2 (тетраедри) вимагає незсунутої k-сітки
    if has(r"^\s*prtdos2?\s+2\b"):
        nshiftk1 = has(r"^\s*nshiftk2?\s+1\b")
        shiftk_zero = has(r"^\s*shiftk2?\s+0?\.?0*\s+0?\.?0*\s+0?\.?0*\s*$")
        any_shiftk = has(r"^\s*shiftk2?\s+")
        if not nshiftk1:
            warnings.append(
                "prtdos 2 (tetrahedra) потребує nshiftk 1 — зараз у файлі цього немає."
            )
        if any_shiftk and not shiftk_zero:
            warnings.append(
                "prtdos 2 (tetrahedra) потребує shiftk 0 0 0 — знайдено ненульові зсуви."
            )

    # 2. prtdos 1 (smearing) вимагає металевого occopt >= 3
    if has(r"^\s*prtdos2?\s+1\b"):
        m = re.search(r"^\s*occopt\s+(\d+)", abi_text, re.M)
        if not m:
            warnings.append(
                "prtdos 1 (smearing) без occopt — за замовчуванням occopt=1, "
                "ABINIT видасть chkint_prt: ERROR для металу."
            )
        elif int(m.group(1)) < 3:
            warnings.append(
                f"prtdos 1 (smearing) з occopt={m.group(1)} — потрібно occopt >= 3."
            )

    # 3. NSCF (iscf < 0) потребує tolwfr
    if has(r"^\s*iscf2?\s+-\d"):
        if not has(r"^\s*tolwfr2?\s+\S+"):
            warnings.append(
                "NSCF (iscf < 0) без tolwfr — додайте tolwfr (напр. 1.0d-18)."
            )

    # 4. optcell > 0 потребує ecutsm і dilatmx
    m_optcell = re.search(r"^\s*optcell2?\s+(\d+)", abi_text, re.M)
    if m_optcell and int(m_optcell.group(1)) > 0:
        if not has(r"^\s*ecutsm2?\s+[1-9]\d*(\.\d+)?|^\s*ecutsm2?\s+0?\.\d+"):
            warnings.append(
                "optcell > 0 без ecutsm > 0 — ABINIT видасть chkdpr: ERROR "
                "(cell relaxation needs ecutsm)."
            )
        if not has(r"^\s*dilatmx2?\s+1\.\d+"):
            warnings.append(
                "optcell > 0 без dilatmx > 1 — cell relaxation може бути нестабільною."
            )

    # 5. ionmov > 0 без ntime
    m_ionmov = re.search(r"^\s*ionmov2?\s+(\d+)", abi_text, re.M)
    if m_ionmov and int(m_ionmov.group(1)) > 0:
        if not has(r"^\s*ntime2?\s+\d+"):
            warnings.append(
                "ionmov > 0 без ntime — ABINIT візьме дефолт (2), релаксація не встигне."
            )

    return warnings
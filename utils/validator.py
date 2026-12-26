def validate_config(mat: dict, params: dict, pseudos: list[str]) -> tuple[list[str], list[str]]:
    """
    Повертає (errors, warnings) для генерації .abi.
    """
    errors, warnings = [], []

    # ecut
    ecut = params.get("ecut")
    if ecut is None or float(ecut) <= 0:
        errors.append("ecut має бути > 0 Hartree.")

    # ngkpt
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

    # ntypat / znucl / pseudos
    ntypat = int(mat.get("ntypat", 0))
    if len(mat.get("znucl", [])) != ntypat:
        errors.append(f"Кількість znucl ({len(mat.get('znucl', []))}) != ntypat ({ntypat}).")
    if len(pseudos) != ntypat:
        errors.append(f"Кількість pseudos ({len(pseudos)}) != ntypat ({ntypat}).")

    # metal -> occopt, tsmear
    if mat.get("is_metal"):
        occopt = mat.get("occopt", params.get("occopt"))
        tsmear = mat.get("tsmear", params.get("tsmear"))
        if occopt is None or int(occopt) < 3:
            errors.append("Для металу потрібно occopt >= 3 (наприклад, 3).")
        if tsmear is None or float(tsmear) <= 0:
            errors.append("Для металу потрібно tsmear > 0 (наприклад, 0.01 Ha).")
    else:
        if mat.get("occopt") not in (None, 1):
            warnings.append("Матеріал позначений як не-метал, але occopt != 1 — перевір." )

    return errors, warnings

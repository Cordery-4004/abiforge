def is_unsupported(intent_state: dict) -> bool:
    return bool(not intent_state.get("results")) or bool(intent_state.get("spin_polarized"))


def is_blocked(intent_state: dict, mat_state: dict) -> bool:
    return bool(
        is_unsupported(intent_state)
        or mat_state.get("errors")
        or mat_state.get("missing")
    )
"""Which selected ETA values feed the analytics, and which are missing."""

from __future__ import annotations

from typing import Any

from ..const import FLOAT_DICT, SWITCHES_DICT, TEXT_DICT, WRITABLE_DICT  # noqa: TID252
from ..plant_card.topology import (  # noqa: TID252
    ROLES,
    block_type_for_object,
    build_blocks,
    chosen_ids,
    discovered_ids,
    parse_unique_id,
)
from .const import (
    CONSUMPTION_ROLES,
    ESH_OBJECT,
    KG_ROLES,
    LOG_WOOD_OBJECTS,
    SOURCES,
    TWIN_PAIRS,
    TWIN_WOOD_ROLES,
)

_MENU_WORDS = {
    "de": {"Kessel", "Puffer", "Heizkreis", "Warmwasser", "Eingänge", "Ausgänge", "Zählerstände", "Vorrat", "Sonstiges"},
    "en": {"Boiler", "Buffer", "Heating circuit", "Hot water", "Inputs", "Outputs", "Counters", "Stock", "Other"},
}  # fmt: skip


def terminal_language(friendly_names: list[str]) -> str:
    """Guess the ETA terminal language from its menu names ("Kessel > ...")."""
    hits = dict.fromkeys(_MENU_WORDS, 0)
    for name in friendly_names:
        parts = {p.strip() for p in name.split(">")}
        for lang, words in _MENU_WORDS.items():
            hits[lang] += len(parts & words)
    return "de" if hits["de"] > hits["en"] else "en"


def _twin_wood(objects: set[str]) -> set[str]:
    """Log wood boilers that have their pellet unit in the plant as well."""
    return {wood for pellets, wood in TWIN_PAIRS.items() if {pellets, wood} <= objects}


def is_wood_value(unique_id: str | None) -> bool:
    """Whether a value belongs to a boiler stoked by hand (log wood)."""
    return any(f"_{number}_" in (unique_id or "") for number in LOG_WOOD_OBJECTS)


def is_esh(unique_id: str | None) -> bool:
    """Whether a value belongs to an eSH boiler."""
    return f"_{ESH_OBJECT}_" in (unique_id or "")


def find_sources(unique_ids: list[str], stable: str) -> dict[str, str]:
    """Return role -> unique_id of the inputs among the selected values.

    A Twin has two boiler blocks: the boiler roles are those of the pellet part,
    the log wood part gives the "wood_*" roles.
    """
    blocks, plant = build_blocks([(uid, uid, None) for uid in unique_ids], stable)
    found: dict[str, str] = {}
    twin_wood = _twin_wood({block.object for block in blocks})
    for block in blocks:
        if block.object in twin_wood:
            for role, own in TWIN_WOOD_ROLES.items():
                if own in block.roles:
                    found[role] = block.roles[own]
            continue
        for role in SOURCES.get(block.type, ()):
            if role in block.roles and role not in found:
                found[role] = block.roles[role]
    # the system block (outside temperature) is no card block: plant-wide roles
    for role in SOURCES["system"]:
        if role in plant and role not in found:
            found[role] = plant[role]
    return found


def outside_candidates(unique_ids: list[str], stable: str) -> list[str]:
    """All selected outside temperatures of the system block, in role order.

    A plant often has two (the sensor and the value the controller uses); the
    one with the longest history suits the energy signature best.
    """
    order = [address for address, role in ROLES["system"] if role == "outside"]
    found: dict[str, str] = {}
    for uid in unique_ids:
        parsed = parse_unique_id(uid, stable)
        if parsed is None or block_type_for_object(parsed[1]) != "system":
            continue
        if parsed[2] in order and parsed[2] not in found:
            found[parsed[2]] = uid
    return [found[address] for address in order if address in found]


def _names(conf: dict) -> dict[str, str]:
    return {
        uid: str(info.get("friendly_name", ""))
        for key in (FLOAT_DICT, TEXT_DICT, SWITCHES_DICT, WRITABLE_DICT)
        for uid, info in (conf.get(key) or {}).items()
        if isinstance(info, dict)
    }


def missing_sources(conf: dict, stable: str) -> dict[str, Any]:
    """Inputs of the analytics the plant has but which are not selected.

    "missing" lists them by role with the name shown in the entity editor;
    "no_source" is set when the plant has no consumption or heat counter at all.
    """
    chosen = sorted(chosen_ids(conf))
    found = sorted(discovered_ids(conf))
    selected, available = find_sources(chosen, stable), find_sources(found, stable)
    names = _names(conf)
    missing: list[dict[str, str]] = []
    if not any(role in selected for role in CONSUMPTION_ROLES):
        role = next((r for r in CONSUMPTION_ROLES if r in available), None)
        if role:
            missing.append({"role": role, "name": names.get(available[role], "")})
    # a Twin needs the hours of its log wood part for the shared signature
    if (
        "consumption_total" in selected
        and "wood_fullload" in available
        and "wood_fullload" not in selected
    ):
        missing.append(
            {
                "role": "wood_fullload",
                "name": names.get(available["wood_fullload"], ""),
            }
        )
    if not outside_candidates(chosen, stable):
        candidates = outside_candidates(found, stable)
        if candidates:
            # the value the controller uses (12197) reads best
            missing.append({"role": "outside", "name": names.get(candidates[-1], "")})
    if "stock" not in selected and "stock" in available:
        missing.append({"role": "stock", "name": names.get(available["stock"], "")})
    return {
        "missing": missing,
        "no_source": not any(role in available for role in CONSUMPTION_ROLES),
    }


def is_log_wood(unique_ids: list[str], stable: str) -> bool:
    """A log wood boiler without a fuel counter in kg (no Twin pellet unit)."""
    objects = {
        parsed[1]
        for uid in unique_ids
        if (parsed := parse_unique_id(uid, stable)) is not None
    }
    has_boiler = bool((objects & LOG_WOOD_OBJECTS) - _twin_wood(objects))
    sources = find_sources(unique_ids, stable)
    return has_boiler and not any(role in sources for role in KG_ROLES)

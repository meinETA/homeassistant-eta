#!/usr/bin/env python3
"""Build data.js for the entity editor mock from the test fixtures.

Combines the menu tree of tests/fixtures/api_endpoint_data.json with the
classified discovery result of api_assignment_reference_values_v12.json and
writes the payload the future ``eta_webservices/entity_tree`` websocket
command would return:

    {tree: [...], selection: {chosen_float_sensors: [...], ...}, read_only, recommended: [...]}

Every value node carries the unique_id of each entity it can become
(ep.ids: kind -> unique_id), so the editor works directly on the existing
CHOSEN_* lists of unique_ids.

Usage: python3 mock/entity_editor/build_data.py
"""

from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "fixtures"
COMPONENT = ROOT / "custom_components" / "eta_webservices"
OUT = Path(__file__).resolve().parent / "data.js"
NS = "{http://www.eta.co.at/rest/v1}"
STABLE_ID = "mock_plant"  # frozen plant id, as in unique_id = eta_<stable>_<uri>

# entity kind -> (discovery dict in the reference file, CHOSEN_* list in the entry)
KINDS = {
    "sensor": ("float_dict", "chosen_float_sensors"),
    "switch": ("switches_dict", "chosen_switches"),
    "text": ("text_dict", "chosen_text_sensors"),
    "number": ("writable_dict", "chosen_writable_sensors"),
    "pending": ("pending_dict", "chosen_pending_sensors"),
}

# units that are not worth showing next to a value
HIDDEN_UNITS = {"", "unitless", "minutes_since_midnight", "timeslot", "timeslot_plus_temperature"}


def unique_id(uri: str, kind: str) -> str:
    """unique_id scheme of the v1.2 discovery (stable id + node url)."""
    uid = "eta_" + STABLE_ID + "_" + uri.strip("/").replace("/", "_")
    return uid + "_writable" if kind == "number" else uid


def load_endpoints() -> dict[str, dict]:
    """Return url -> endpoint info with the entity kinds it offers and their unique_ids."""
    ref = json.loads((FIXTURES / "api_assignment_reference_values_v12.json").read_text())
    endpoints: dict[str, dict] = {}
    for kind, (dict_name, _) in KINDS.items():
        for info in ref[dict_name].values():
            ep = endpoints.setdefault(
                info["url"],
                {"kinds": [], "ids": {}, "unit": info["unit"], "value": info["value"]},
            )
            if kind not in ep["kinds"]:
                ep["kinds"].append(kind)
                ep["ids"][kind] = unique_id(info["url"], kind)
            if kind == "switch":
                ep["value"] = info["value"]
                if not info.get("is_writable", True):
                    ep["binary"] = True  # created as a binary sensor (like selection.py)
    for ep in endpoints.values():
        if ep["unit"] in HIDDEN_UNITS:
            ep["unit"] = ""
        if isinstance(ep["value"], float) and ep["value"].is_integer():
            ep["value"] = int(ep["value"])
    return endpoints


def build_tree(endpoints: dict[str, dict]) -> tuple[list[dict], set[str]]:
    """Parse the menu XML into nested nodes and attach endpoint data."""
    data = json.loads((FIXTURES / "api_endpoint_data.json").read_text())
    menu = ET.fromstring(data["/user/menu"].encode()).find(NS + "menu")
    used: set[str] = set()

    def walk(el: ET.Element) -> dict | None:
        uri = el.get("uri")
        children = [c for c in (walk(k) for k in el) if c is not None]
        node: dict = {"name": el.get("name"), "uri": uri}
        ep = endpoints.get(uri)
        if ep:
            node["ep"] = ep
            used.add(uri)
        if children:
            node["children"] = children
        # containers without any endpoint below are dropped
        return node if ep or children else None

    tree = [n for n in (walk(fub) for fub in menu) if n is not None]
    return tree, used


def recommended_uris(endpoints: dict[str, dict]) -> list[str]:
    """URIs that provide a role on the plant card (same matching as topology.py)."""
    rules = json.loads((COMPONENT / "roles.json").read_text())
    exact = {o: t for o, t in rules["blocks"].items() if "*" not in o}
    prefix = [(o.rstrip("*"), t) for o, t in rules["blocks"].items() if o.endswith("*")]
    roles = {t: {a for a, _ in pairs} for t, pairs in rules["roles"].items()}
    roles.setdefault("heating_circuit", set()).update(
        f"12113/0/{1082 + 4 * day + slot}" for day in range(7) for slot in range(3)
    )
    buffer_sensors = {f"0/{n}/0" for n in range(11327, 11336)}

    def block_type(obj: str) -> str | None:
        if obj in exact:
            return exact[obj]
        return next((t for p, t in prefix if obj.startswith(p)), None)

    result = []
    for uri in endpoints:
        parts = uri.strip("/").split("/")
        if len(parts) != 5:
            continue
        btype = block_type(parts[1])
        address = "/".join(parts[2:])
        if btype and (
            address in roles.get(btype, ())
            or (btype == "buffer" and address in buffer_sensors)
        ):
            result.append(uri)
    return sorted(result)


def sample_selection(tree: list[dict], endpoints: dict[str, dict], recommended: list[str]) -> dict:
    """A plausible existing selection (CHOSEN_* lists), so removing can be tried out too.

    Recommended values with only one variant each (writable entity where available, as the
    current flow tends to produce) plus the whole hot water block except one value.
    """
    chosen: dict[str, list[str]] = {lst: [] for _, lst in KINDS.values()}

    def choose(uri: str, kinds: list[str]) -> None:
        ep = endpoints[uri]
        for kind in kinds:
            uid = ep["ids"][kind]
            if uid not in chosen[KINDS[kind][1]]:
                chosen[KINDS[kind][1]].append(uid)

    for uri in recommended:
        kinds = endpoints[uri]["kinds"]
        choose(uri, ["number"] if "number" in kinds else kinds)

    ww = next((fub for fub in tree if fub["name"] == "WW"), None)
    if ww:
        skip = next(
            (c["uri"] for c in ww.get("children", []) if "children" not in c and "ep" in c), None
        )

        def walk(node: dict) -> None:
            if "ep" in node and node["uri"] != skip:
                choose(node["uri"], node["ep"]["kinds"])
            for c in node.get("children", []):
                walk(c)

        walk(ww)
    return chosen


def main() -> None:
    endpoints = load_endpoints()
    tree, used = build_tree(endpoints)
    recommended = recommended_uris({u: e for u, e in endpoints.items() if u in used})
    payload = {
        "tree": tree,
        "selection": sample_selection(tree, endpoints, recommended),
        "read_only": False,
        "recommended": recommended,
    }
    OUT.write_text(
        "// generated by build_data.py - do not edit\nwindow.ETA_MOCK = "
        + json.dumps(payload, ensure_ascii=False, separators=(",", ":"))
        + ";\n",
        encoding="utf-8",
    )

    # report
    kinds = Counter(k for u, e in endpoints.items() if u in used for k in e["kinds"])
    print(f"endpoints in reference: {len(endpoints)}, placed in tree: {len(used)}")
    missing = sorted(set(endpoints) - used)
    if missing:
        print(f"missing from menu ({len(missing)}): {', '.join(missing)}")
    print("kinds:", dict(kinds))
    number_only = [u for u in used if endpoints[u]["kinds"] == ["number"]]
    print(f"values that only exist as writable entity (hidden in read-only mode): {len(number_only)}")

    def count(node: dict) -> tuple[int, int]:
        own = 1 if "ep" in node else 0
        sub = [count(c) for c in node.get("children", [])]
        mixed = 1 if "ep" in node and "children" in node else 0
        return own + sum(s[0] for s in sub), mixed + sum(s[1] for s in sub)

    for fub in tree:
        eps, mixed = count(fub)
        print(f"  {fub['name']:<10} {fub['uri']:<12} endpoints: {eps:>4}  (container+endpoint: {mixed})")
    print(f"recommended: {len(recommended)}")
    print("sample selection:", {k: len(v) for k, v in payload["selection"].items()})
    print(f"wrote {OUT.relative_to(ROOT)} ({OUT.stat().st_size // 1024} KiB)")


if __name__ == "__main__":
    main()

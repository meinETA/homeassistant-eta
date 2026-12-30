"""Tests for the plant topology detection."""

import json
from pathlib import Path
import re

import pytest

from custom_components.eta_webservices.plant_card.topology import (
    block_type_for_object,
    build_blocks,
    card_entities,
    is_role_uri,
    parse_unique_id,
    unselected_roles,
    unused_load_uris,
)

STABLE = "keller"


def _row(uri: str, entity_id: str, device: str | None = None) -> tuple:
    uid = f"eta_{STABLE}_" + uri.strip("/").replace("/", "_")
    return (uid, entity_id, device)


def test_block_type_for_object() -> None:
    """Object ids map to block types."""
    assert block_type_for_object("10891") == "boiler"
    assert block_type_for_object("10021") == "boiler"
    assert block_type_for_object("10561") == "boiler"
    assert block_type_for_object("10211") == "silo"
    assert block_type_for_object("10311") == "external_demand"
    assert block_type_for_object("10312") == "external_demand"
    assert block_type_for_object("10222") == "solar"
    assert block_type_for_object("10601") == "buffer"
    assert block_type_for_object("10101") == "heating_circuit"
    assert block_type_for_object("10103") == "heating_circuit"
    assert block_type_for_object("10481") == "heating_circuit"  # room heat load
    assert block_type_for_object("10111") == "dhw"
    assert block_type_for_object("10531") == "fwm"
    assert block_type_for_object("10231") == "fwm"
    assert block_type_for_object("99999") is None


def test_parse_unique_id() -> None:
    """Unique ids split into node, object and address."""
    assert parse_unique_id("eta_keller_264_10891_0_11109_0", STABLE) == (
        "264",
        "10891",
        "0/11109/0",
    )
    assert parse_unique_id("eta_keller_264_10891_0_0_12180_writable", STABLE) is None
    assert parse_unique_id("eta_keller_8080_latest_error", STABLE) is None
    assert parse_unique_id("eta_other_264_10891_0_11109_0", STABLE) is None
    # IP-based stable id contains underscores itself
    assert parse_unique_id(
        "eta_172_24_120_210_264_10601_0_11327_0", "172_24_120_210"
    ) == ("264", "10601", "0/11327/0")


def test_build_blocks_roles_and_order() -> None:
    """Blocks get roles, names and card order."""
    rows = [
        _row("/79/10531/0/11148/0", "sensor.fwm_ww", "FWM"),
        _row("/264/10101/0/11060/0", "sensor.hk_vl", "Heizkreis"),
        _row("/264/10601/0/11327/0", "sensor.pu_top", "Puffer"),
        _row("/264/10601/0/0/12528", "sensor.pu_charge", "Puffer"),
        _row("/264/10891/0/11109/0", "sensor.k_temp", "Kessel"),
        _row("/264/10891/0/0/12000", "sensor.k_status", "Kessel"),
        _row("/264/10891/0/0/99999", "sensor.k_other", "Kessel"),
        _row("/264/10201/0/0/12015", "sensor.silo", "Silo"),
        _row("/264/10241/0/11127/0", "sensor.outside", "Sys"),
        _row("/264/10911/0/0/6670", "sensor.diag", "Diagnose"),
        _row("/264/12345/0/0/1", "sensor.mystery", "X"),
    ]
    blocks, plant = build_blocks(rows, STABLE)
    assert [b.type for b in blocks] == [
        "silo",
        "boiler",
        "buffer",
        "heating_circuit",
        "fwm",
        "unknown",
    ]
    boiler = blocks[1]
    assert boiler.name == "Kessel"
    assert boiler.roles == {"temperature": "sensor.k_temp", "status": "sensor.k_status"}
    assert "sensor.k_other" in boiler.entities
    assert blocks[2].roles == {
        "top": "sensor.pu_top",
        "sensor_1": "sensor.pu_top",
        "charge": "sensor.pu_charge",
    }
    assert plant == {"outside": "sensor.outside"}


def test_multiple_heating_circuits_are_separate_blocks() -> None:
    """Each heating circuit is its own block."""
    rows = [
        _row("/264/10102/0/11060/0", "sensor.hk2"),
        _row("/264/10101/0/11060/0", "sensor.hk1"),
    ]
    blocks, _ = build_blocks(rows, STABLE)
    assert [b.id for b in blocks] == ["264/10101", "264/10102"]


def test_preferred_address_wins_regardless_of_order() -> None:
    """The sensor address beats the display address for the same role."""
    rows = [
        _row("/264/10891/0/0/12161", "sensor.display"),
        _row("/264/10891/0/11109/0", "sensor.sensor"),
        _row("/40/10021/0/0/12161", "sensor.only_display"),
    ]
    blocks, _ = build_blocks(rows, STABLE)
    by_id = {b.id: b for b in blocks}
    assert by_id["264/10891"].roles["temperature"] == "sensor.sensor"
    assert by_id["40/10021"].roles["temperature"] == "sensor.only_display"


def test_heating_circuit_control_roles():
    """Control keys and heating time slots are detected on heating circuits."""
    rows = [
        (f"eta_{STABLE}_264_10101_0_0_12080", "switch.hk_on_off", None),
        (f"eta_{STABLE}_264_10101_0_0_12218", "switch.hk_come", None),
        (f"eta_{STABLE}_264_10101_0_0_12231", "switch.hk_go", None),
        (f"eta_{STABLE}_264_10101_12113_0_1082", "sensor.hk_mon_1", None),
        (f"eta_{STABLE}_264_10101_12113_0_1108", "sensor.hk_sun_3", None),
    ]
    blocks, _ = build_blocks(rows, STABLE)
    assert blocks[0].roles == {
        "switch": "switch.hk_on_off",
        "come": "switch.hk_come",
        "go": "switch.hk_go",
        "slot_0_0": "sensor.hk_mon_1",
        "slot_6_2": "sensor.hk_sun_3",
    }


def test_hot_water_charging_times() -> None:
    """A hot water tank has its charging times; the writable sensor wins."""
    rows = [
        _row("/120/10111/12130/0/1082", "sensor.ww_mon_1"),
        (f"eta_{STABLE}_120_10111_12130_0_1082_writable", "sensor.ww_mon_1_w", None),
        _row("/120/10111/12130/0/1108", "sensor.ww_sun_3"),
        _row("/120/10111/12130/0/1111", "sensor.ww_mon_setback"),
        (f"eta_{STABLE}_120_10111_12130_0_1111_writable", "number.ww_mon_set", None),
        _row("/120/10111/12130/0/1117", "sensor.ww_sun_setback"),
    ]
    for order in (rows, rows[::-1]):
        blocks, _ = build_blocks(order, STABLE)
        assert blocks[0].type == "dhw"
        assert blocks[0].roles == {
            "slot_0_0": "sensor.ww_mon_1_w",
            "slot_6_2": "sensor.ww_sun_3",
            "setback_0": "number.ww_mon_set",
            "setback_6": "sensor.ww_sun_setback",
        }


def test_fresh_water_availability_times() -> None:
    """A fresh water module has availability times with temperatures."""
    prefix = f"eta_{STABLE}_79_10531_12318_0"
    rows = [
        (f"{prefix}_1082_writable", "sensor.mon_1", None),
        (f"{prefix}_1108", "sensor.sun_3", None),
        (f"{prefix}_1111_writable", "number.mon_setback", None),
    ]
    blocks, _ = build_blocks(rows, STABLE)
    assert blocks[0].type == "fwm"
    assert blocks[0].roles == {
        "slot_0_0": "sensor.mon_1",
        "slot_6_2": "sensor.sun_3",
        "setback_0": "number.mon_setback",
    }


def test_setback_temperature_only_with_target_temperature() -> None:
    """ETA reports "xxx" when the time slots have no target temperature."""
    uris = {"/120/10101/12113/0/1111": "xxx", "/120/10111/12130/0/1111": "35"}
    conf = {
        "FLOAT_DICT": {uri: {"url": uri, "value": value} for uri, value in uris.items()}
    }
    unused = unused_load_uris(conf)
    assert unused == {"/120/10101/12113/0/1111"}
    blocks, _ = build_blocks(
        [_row(uri, f"sensor.t{n}") for n, uri in enumerate(uris)], STABLE, unused
    )
    assert {b.type: b.roles for b in blocks} == {
        "heating_circuit": {},
        "dhw": {"setback_0": "sensor.t1"},
    }


def test_temperature_slider_prefers_writable_twin():
    """The temperature slider is a role; its writable number twin wins."""
    rows = [
        (f"eta_{STABLE}_264_10101_0_0_12240", "sensor.hk_slider", None),
        (f"eta_{STABLE}_264_10101_0_0_12240_writable", "number.hk_slider", None),
    ]
    blocks, _ = build_blocks(rows, STABLE)
    assert blocks[0].roles == {"shift": "number.hk_slider"}


def test_display_role_prefers_sensor_over_writable_twin():
    """A value the card only shows keeps the sensor (long-term statistics)."""
    rows = [
        (f"eta_{STABLE}_264_10201_0_0_12015_writable", "number.stock", None),
        (f"eta_{STABLE}_264_10201_0_0_12015", "sensor.stock", None),
    ]
    for order in (rows, rows[::-1]):
        blocks, _ = build_blocks(order, STABLE)
        assert blocks[0].roles["stock"] == "sensor.stock"
    # the twin alone still provides the role
    blocks, _ = build_blocks(rows[:1], STABLE)
    assert blocks[0].roles["stock"] == "number.stock"


def test_boiler_power_prefers_measured_then_target():
    """Boiler power: measured value first, then target, then requested power."""
    rows = [
        (f"eta_{STABLE}_264_10891_0_0_12077", "sensor.requested", None),
        (f"eta_{STABLE}_264_10891_0_0_13957", "sensor.target", None),
    ]
    blocks, _ = build_blocks(rows, STABLE)
    assert blocks[0].roles["power"] == "sensor.target"
    rows.append((f"eta_{STABLE}_264_10891_0_0_12320", "sensor.measured", None))
    blocks, _ = build_blocks(rows, STABLE)
    assert blocks[0].roles["power"] == "sensor.measured"


@pytest.mark.parametrize(
    ("obj", "address", "preferred", "role"),
    [
        ("10391", "0_0_12204", "0_0_12077", "power"),
        ("10111", "0_11131_0", "0_0_12274", "pump"),
    ],
)
def test_values_of_older_terminals(obj, address, preferred, role):
    """Requested boiler power and charging pump at the address of older terminals."""
    old = (f"eta_{STABLE}_120_{obj}_{address}", "sensor.old", None)
    new = (f"eta_{STABLE}_120_{obj}_{preferred}", "sensor.new", None)
    blocks, _ = build_blocks([old], STABLE)
    assert blocks[0].roles == {role: "sensor.old"}
    blocks, _ = build_blocks([old, new], STABLE)
    assert blocks[0].roles == {role: "sensor.new"}


def test_buffer_with_four_sensors():
    """All numbered buffer sensors get a sensor_<n> role in top-down order."""
    rows = [
        (f"eta_{STABLE}_264_10601_0_{11327 + n}_0", f"sensor.f{n + 1}", None)
        for n in range(4)
    ]
    blocks, _ = build_blocks(rows, STABLE)
    roles = blocks[0].roles
    assert [roles[f"sensor_{n}"] for n in range(1, 5)] == [
        "sensor.f1",
        "sensor.f2",
        "sensor.f3",
        "sensor.f4",
    ]
    assert roles["top"] == "sensor.f1"
    assert roles["bottom"] == "sensor.f3"


def test_status_display_addresses() -> None:
    """Newer firmware exposes status texts only under 0/0/194xx."""
    rows = [
        _row("/40/10021/0/0/19402", "sensor.boiler_status"),
        _row("/120/10101/0/0/19404", "sensor.hc_status"),
        _row("/120/10111/0/0/19406", "sensor.dhw_status"),
    ]
    blocks, _ = build_blocks(rows, STABLE)
    roles = {b.id: b.roles.get("status") for b in blocks}
    assert roles == {
        "40/10021": "sensor.boiler_status",
        "120/10101": "sensor.hc_status",
        "120/10111": "sensor.dhw_status",
    }


def test_buffer_status_display_address() -> None:
    """Buffer status from 0/0/19403 when the detailed state 0/0/12208 is missing."""
    blocks, _ = build_blocks([_row("/264/10601/0/0/19403", "sensor.pu_state")], STABLE)
    assert blocks[0].roles["status"] == "sensor.pu_state"
    rows = [
        _row("/264/10601/0/0/19403", "sensor.pu_state"),
        _row("/264/10601/0/0/12208", "sensor.pu_detail"),
    ]
    blocks, _ = build_blocks(rows, STABLE)
    assert blocks[0].roles["status"] == "sensor.pu_detail"


def test_roles_json_is_consistent() -> None:
    """roles.json: valid object ids and addresses, no duplicates, known types."""
    path = Path(__file__).parents[3] / "custom_components/eta_webservices/roles.json"
    rules = json.loads(path.read_text(encoding="utf-8"))
    types = set(rules["blocks"].values())
    for obj in rules["blocks"]:
        assert re.fullmatch(r"\d+\*?", obj), obj
    for block_type, pairs in rules["roles"].items():
        assert block_type in types, block_type
        addresses = [address for address, _ in pairs]
        assert len(addresses) == len(set(addresses)), block_type
        for address, role in pairs:
            assert re.fullmatch(r"\d+/\d+/\d+", address), address
            assert re.fullmatch(r"[a-z][a-z0-9_]*", role), role


def test_writable_twin_provides_role() -> None:
    """A "_writable" twin (plain entity disabled) still fills the slot role."""
    uri = "/264/10101/12113/0/1082"
    uid = _row(uri, "x")[0]
    rows = [(f"{uid}_writable", "sensor.slot_w", None)]
    blocks, _ = build_blocks(rows, STABLE)
    assert blocks[0].roles["slot_0_0"] == "sensor.slot_w"
    # both enabled: the twin wins regardless of order
    for order in (
        [(uid, "sensor.slot", None), *rows],
        [*rows, (uid, "sensor.slot", None)],
    ):
        blocks, _ = build_blocks(order, STABLE)
        assert blocks[0].roles["slot_0_0"] == "sensor.slot_w"


def test_pc_boiler_object_is_a_boiler():
    """ETA PC reports its boiler under object 10511 (#21)."""
    assert block_type_for_object("10511") == "boiler"


def test_sh_twin_boilers_are_detected():
    """SH-TWIN: log wood boiler 10391 and pellet unit 10401 are boilers (#22, #23)."""
    rows = [
        (f"eta_{STABLE}_40_10401_0_0_12013", "sensor.ash", None),
        (f"eta_{STABLE}_40_10401_0_0_12414", "sensor.twin_pump", None),
        (f"eta_{STABLE}_48_10391_0_0_12161", "sensor.sh_temp", None),
    ]
    blocks, _ = build_blocks(rows, STABLE)
    by_id = {b.id: b for b in blocks}
    assert by_id["40/10401"].type == "boiler"
    assert by_id["40/10401"].roles["ash_used"] == "sensor.ash"
    assert by_id["40/10401"].roles["pump"] == "sensor.twin_pump"
    assert by_id["48/10391"].type == "boiler"
    assert by_id["48/10391"].roles["temperature"] == "sensor.sh_temp"


def test_pellet_boiler_comes_before_wood_boiler():
    """The boiler with pellets stands next to the store, whatever its node."""
    rows = [
        (f"eta_{STABLE}_10_10391_0_0_12161", "sensor.sh_temp", None),
        (f"eta_{STABLE}_40_10401_0_0_12011", "sensor.twin_hopper", None),
        (f"eta_{STABLE}_40_10201_0_0_12015", "sensor.stock", None),
    ]
    blocks, _ = build_blocks(rows, STABLE)
    assert [b.id for b in blocks] == ["40/10201", "40/10401", "10/10391"]


def test_boiler_residual_oxygen_role():
    """Residual oxygen is shown as fourth boiler value."""
    rows = [(f"eta_{STABLE}_48_10391_0_0_12164", "sensor.o2", None)]
    blocks, _ = build_blocks(rows, STABLE)
    assert blocks[0].roles["oxygen"] == "sensor.o2"


def test_pe_k_boiler_object_is_a_boiler():
    """ETA PE-K reports its boiler under object 10261 (#26)."""
    assert block_type_for_object("10261") == "boiler"


def test_every_buffer_and_node_24_boiler_are_detected():
    """Buffers 2 and 3 use 10252/10253, a boiler can sit on node 24 as 10301 (#37)."""
    assert block_type_for_object("10251") == "buffer"
    assert block_type_for_object("10252") == "buffer"
    assert block_type_for_object("10253") == "buffer"
    assert block_type_for_object("10301") == "boiler"


def test_fwm_flow_rate():
    """The fresh water module shows its secondary flow rate (#38)."""
    rows = [
        (f"eta_{STABLE}_79_10531_0_11148_0", "sensor.fwm_hot_water", None),
        (f"eta_{STABLE}_79_10531_12785_0_0", "sensor.fwm_flow", None),
    ]
    blocks, _ = build_blocks(rows, STABLE)
    assert blocks[0].roles["flow"] == "sensor.fwm_flow"


def test_condenser_status_and_return():
    """Condensing heat exchanger 10851 is its own part with status and return (#25)."""
    rows = [
        (f"eta_{STABLE}_120_10851_0_0_19457", "sensor.bw_status", None),
        (f"eta_{STABLE}_120_10851_0_11160_0", "sensor.bw_return", None),
    ]
    blocks, _ = build_blocks(rows, STABLE)
    assert blocks[0].type == "condenser"
    assert blocks[0].roles == {
        "status": "sensor.bw_status",
        "return": "sensor.bw_return",
    }


def test_unselected_roles_mark_found_but_not_selected_values():
    """Flow temperature exists on the terminal but is not selected: hint for the card (#25)."""
    rows = [(f"eta_{STABLE}_120_10101_0_0_12090", "sensor.hk_status", None)]
    blocks, _ = build_blocks(rows, STABLE)
    unselected_roles(
        blocks,
        {
            f"eta_{STABLE}_120_10101_0_11060_0",  # flow
            f"eta_{STABLE}_120_10101_0_0_12090",  # already a role
            f"eta_{STABLE}_120_10101_0_11060_2049",  # no role
            f"eta_{STABLE}_120_10102_0_11060_0",  # block without selected values
        },
        STABLE,
    )
    assert blocks[0].unselected == {"flow": "0/11060/0"}
    assert blocks[0].as_dict()["unselected"] == {"flow": "0/11060/0"}


def test_esh_burner_and_switch_valve():
    """Detect eSH 10921, burner 10281 and switch valve 10651 (#40)."""
    rows = [
        (f"eta_{STABLE}_272_10921_0_0_12161", "sensor.esh_temp", None),
        (f"eta_{STABLE}_272_10921_0_0_12000", "sensor.esh_status", None),
        (f"eta_{STABLE}_272_10281_0_0_12006", "sensor.burner_requested", None),
        (f"eta_{STABLE}_272_10281_0_0_12361", "sensor.burner_temp", None),
        (f"eta_{STABLE}_272_10281_0_0_12289", "sensor.burner_status", None),
        (f"eta_{STABLE}_272_10651_0_0_12326", "sensor.uv_hysteresis", None),
        (f"eta_{STABLE}_272_10651_0_0_19447", "sensor.uv_status", None),
        (f"eta_{STABLE}_272_10651_0_0_13458", "sensor.uv_source_1", None),
        (f"eta_{STABLE}_272_10651_0_0_13461", "sensor.uv_source_2", None),
    ]
    blocks, _ = build_blocks(rows, STABLE)
    by_object = {b.object: b for b in blocks}
    assert by_object["10921"].type == "boiler"
    assert by_object["10921"].roles["temperature"] == "sensor.esh_temp"
    assert by_object["10281"].type == "external_heat"
    assert by_object["10281"].roles["temperature"] == "sensor.burner_temp"
    assert by_object["10281"].roles["status"] == "sensor.burner_status"
    assert by_object["10651"].type == "switch_valve"
    assert by_object["10651"].roles == {
        "status": "sensor.uv_status",
        "source_1": "sensor.uv_source_1",
        "source_2": "sensor.uv_source_2",
    }


def test_buffer_hot_water_zone():
    """Combi tank: hot water temperature of the buffer's hot water zone (#42)."""
    rows = [
        (f"eta_{STABLE}_120_10601_0_11327_0", "sensor.pu_top", None),
        (f"eta_{STABLE}_120_10601_0_0_13434", "sensor.pu_hot_water", None),
    ]
    blocks, _ = build_blocks(rows, STABLE)
    assert blocks[0].roles["hot_water"] == "sensor.pu_hot_water"


def test_flue_gas_return_and_room_roles() -> None:
    """SH20 (#27): flue gas and return at the boiler, room and return at the circuits."""
    rows = [
        _row("/48/10391/0/11109/0", "sensor.kessel"),
        _row("/48/10391/0/0/12162", "sensor.abgas"),
        _row("/48/10391/0/0/12220", "sensor.kessel_rl"),
        _row("/120/10101/0/0/12241", "sensor.hk_vl"),
        _row("/120/10101/0/0/12220", "sensor.hk_rl"),
        _row("/120/10101/0/0/12634", "sensor.hk_raum"),
    ]
    blocks, _ = build_blocks(rows, STABLE)
    roles = {b.type: b.roles for b in blocks}
    assert roles["boiler"]["flue_gas"] == "sensor.abgas"
    assert roles["boiler"]["return"] == "sensor.kessel_rl"
    assert roles["heating_circuit"]["return"] == "sensor.hk_rl"
    assert roles["heating_circuit"]["room"] == "sensor.hk_raum"


def test_sensor_objects_win_over_parameters() -> None:
    """With both present, the sensor object (0/11160/0, 0/11110/0, 0/11237/2293) wins."""
    rows = [
        _row("/48/10391/0/0/12220", "sensor.rl_param"),
        _row("/48/10391/0/11160/0", "sensor.rl_sensor"),
        _row("/48/10391/0/11110/0", "sensor.abgas_sensor"),
        _row("/48/10391/0/0/12162", "sensor.abgas_param"),
        _row("/120/10101/0/0/12634", "sensor.raum_param"),
        _row("/120/10101/0/11237/2293", "sensor.raum_ist"),
    ]
    blocks, _ = build_blocks(rows, STABLE)
    roles = {b.type: b.roles for b in blocks}
    assert roles["boiler"]["return"] == "sensor.rl_sensor"
    assert roles["boiler"]["flue_gas"] == "sensor.abgas_sensor"
    assert roles["heating_circuit"]["room"] == "sensor.raum_ist"


def test_is_role_uri() -> None:
    """Values that provide a card role are recommended by the entity editor."""
    assert is_role_uri("/40/10021/0/11109/0")  # boiler temperature
    assert is_role_uri("/120/10251/0/11330/0")  # buffer sensor 4
    assert is_role_uri("/120/10101/12113/0/1086")  # heating time Tuesday, slot 1
    assert is_role_uri("/120/10111/12130/0/1086")  # charging time Tuesday, slot 1
    assert not is_role_uri("/120/10251/12130/0/1086")  # buffer: not on the card
    assert not is_role_uri("/40/10021/0/0/99999")  # boiler, no role
    assert not is_role_uri("/40/99999/0/11109/0")  # unknown object
    assert not is_role_uri("/40/10021")  # function block


def _charge_conf(obj: str, values: dict[str, str]) -> dict:
    """Discovery data with the given parameters of a buffer or hot water tank."""
    return {
        "SWITCHES_DICT": {
            f"eta_{STABLE}_120_{obj}_0_0_{param}": {
                "url": f"/120/{obj}/0/0/{param}",
                "value": value,
            }
            for param, value in values.items()
        }
    }


def test_charge_keys_are_roles():
    """Hot water tank and buffer have charge keys."""
    rows = [
        _row("/120/10111/0/0/12134", "switch.tank"),
        _row("/120/10601/0/0/13025", "switch.buffer"),
        _row("/120/10601/0/0/13026", "sensor.reason"),
        _row("/120/10601/0/0/12134", "switch.zone"),
    ]
    blocks, _ = build_blocks(rows, STABLE)
    assert {b.type: b.roles for b in blocks} == {
        "dhw": {"load": "switch.tank"},
        "buffer": {
            "load": "switch.buffer",
            "load_status": "sensor.reason",
            "load_dhw": "switch.zone",
        },
    }


@pytest.mark.parametrize(
    ("obj", "values", "unused"),
    [
        # PufferFlex without hot water zone: the key is listed, its target is not
        ("10601", {"13025": "Aus", "12134": "Aus"}, {"12134"}),
        ("10601", {"13025": "Aus", "12134": "Aus", "14257": "xxx"}, {"12134"}),
        ("10601", {"13025": "Aus", "12134": "Aus", "14257": "60"}, set()),
        # older buffers list the key only with a hot water zone
        ("10251", {"13025": "xxx", "12134": "Aus"}, {"13025"}),
        ("10111", {"12134": "Aus"}, set()),
        ("10111", {"12134": "xxx"}, {"12134"}),
    ],
)
def test_unused_load_uris(obj: str, values: dict, unused: set) -> None:
    """Charge keys without a function on the plant are left out."""
    assert unused_load_uris(_charge_conf(obj, values)) == {
        f"/120/{obj}/0/0/{param}" for param in unused
    }


def test_unused_charge_key_is_no_role():
    """An unused key keeps its entity but provides no role and no hint."""
    conf = _charge_conf("10601", {"13025": "Aus", "12134": "Aus"})
    unused = unused_load_uris(conf)
    rows = [
        _row("/120/10601/0/0/12134", "switch.zone"),
        _row("/120/10601/0/0/12528", "sensor.charge"),
    ]
    blocks, _ = build_blocks(rows, STABLE, unused)
    assert blocks[0].roles == {"charge": "sensor.charge"}
    assert blocks[0].entities == ["switch.zone", "sensor.charge"]
    unselected_roles(blocks, set(conf["SWITCHES_DICT"]), STABLE, unused)
    assert blocks[0].unselected == {"load": "0/0/13025"}


def _probe_values(way: int) -> dict[str, str]:
    """Values of a changeover unit; ETA lists all 8 probes, unused ones as "xxx"."""
    locks = ("12262", "12263", "12264", "12539", "12879", "12880", "12881", "12882")
    return {
        "14059": "Position 6" if way == 8 else "xxx",
        "12136": "xxx" if way == 8 else "Position 2",
        "13986": f"{way}-fach",
        **{
            param: "Frei" if number <= way else "xxx"
            for number, param in enumerate(locks, 1)
        },
    }


@pytest.mark.parametrize(("way", "active"), [(3, "12136"), (4, "12136"), (8, "14059")])
def test_suction_probes(way: int, active: str) -> None:
    """The store knows its active probe, the type of the unit and its own probes only."""
    values = _probe_values(way)
    unused = unused_load_uris(_charge_conf("10211", values))
    rows = [_row(f"/120/10211/0/0/{param}", f"sensor.p_{param}") for param in values]
    blocks, plant = build_blocks(rows, STABLE, unused)
    roles = blocks[0].roles
    assert roles["probe"] == f"sensor.p_{active}"
    assert roles["probe_type"] == "sensor.p_13986"
    assert {role for role in roles if role.startswith("probe_lock_")} == {
        f"probe_lock_{number}" for number in range(1, way + 1)
    }
    # only the active probe is read fast, the rest changes by hand
    assert card_entities(blocks, plant, {}) == {f"sensor.p_{active}"}


def test_pool_block():
    """A pool (ETA object 10521) is a consumer with its own roles."""
    assert block_type_for_object("10521") == "pool"
    rows = [
        _row("/120/10521/0/11245/0", "sensor.pool_temp"),
        _row("/120/10521/0/0/13948", "sensor.pool_target"),
        _row("/120/10521/0/11325/0", "sensor.primary_pump"),
        _row("/120/10521/0/0/12080", "switch.pool"),
    ]
    blocks, _ = build_blocks(rows, STABLE)
    assert blocks[0].type == "pool"
    assert blocks[0].roles == {
        "temperature": "sensor.pool_temp",
        "target": "sensor.pool_target",
        "pump": "sensor.primary_pump",
        "switch": "switch.pool",
    }


def test_older_fresh_water_module():
    """Fresh water module 10231 has one pump and no flow rate, only a flow switch."""
    display = [
        _row("/120/10231/0/0/12291", "sensor.hot_water_display"),
        _row("/120/10231/0/0/12292", "sensor.return_display"),
        _row("/120/10231/0/0/12295", "sensor.pump_display"),
        _row("/120/10231/0/0/19409", "sensor.status"),
        _row("/120/10231/0/0/12294", "sensor.flow_switch"),
    ]
    blocks, _ = build_blocks(display, STABLE)
    assert blocks[0].type == "fwm"
    assert blocks[0].roles == {
        "hot_water": "sensor.hot_water_display",
        "primary_return": "sensor.return_display",
        "pump": "sensor.pump_display",
        "status": "sensor.status",
    }
    blocks, _ = build_blocks(
        [*display, _row("/120/10231/0/11147/0", "sensor.pump")], STABLE
    )
    assert blocks[0].roles["pump"] == "sensor.pump"


@pytest.mark.parametrize(
    ("obj", "address", "preferred"),
    [
        ("10211", "0_0_12058", "0_0_19417"),
        ("10111", "0_0_12129", "0_0_19406"),
        ("10221", "0_0_19408", "0_0_12183"),
        ("10251", "0_0_12207", "0_0_19403"),
        ("10291", "0_0_12386", "0_0_19414"),
        ("10311", "0_0_12416", "0_0_19416"),
        ("10481", "0_0_19432", "0_0_12090"),
    ],
)
def test_status_of_older_terminals(obj, address, preferred):
    """Terminals without the usual status address provide it at another one."""
    old = (f"eta_{STABLE}_120_{obj}_{address}", "sensor.old", None)
    new = (f"eta_{STABLE}_120_{obj}_{preferred}", "sensor.new", None)
    blocks, _ = build_blocks([old], STABLE)
    assert blocks[0].roles == {"status": "sensor.old"}
    blocks, _ = build_blocks([old, new], STABLE)
    assert blocks[0].roles == {"status": "sensor.new"}


def test_heat_meter_without_digital_prefix():
    """Heat meters of the older kind have their values under 14135."""
    rows = [
        (f"eta_{STABLE}_120_10541_14135_0_2287", "sensor.power", None),
        (f"eta_{STABLE}_120_10541_14135_0_2273", "sensor.energy", None),
    ]
    blocks, _ = build_blocks(rows, STABLE)
    assert blocks[0].roles == {"power": "sensor.power", "energy": "sensor.energy"}


def test_fwm_pumps_and_display_addresses():
    """Both pumps have a role; display addresses stand in for the sensors."""
    display = [
        _row("/79/10531/0/0/12291", "sensor.hot_water_display"),
        _row("/79/10531/0/0/12690", "sensor.flow_display"),
        _row("/79/10531/0/0/12292", "sensor.return_display"),
        _row("/79/10531/0/0/12575", "sensor.pump_display"),
        _row("/79/10531/0/0/12851", "sensor.mix_display"),
    ]
    blocks, _ = build_blocks(display, STABLE)
    assert blocks[0].roles == {
        "hot_water": "sensor.hot_water_display",
        "primary_flow": "sensor.flow_display",
        "primary_return": "sensor.return_display",
        "pump": "sensor.pump_display",
        "mix_pump": "sensor.mix_display",
    }
    outputs = [
        _row("/79/10531/0/11280/0", "sensor.pump"),
        _row("/79/10531/0/11270/0", "sensor.mix"),
    ]
    blocks, _ = build_blocks(display + outputs, STABLE)
    assert blocks[0].roles["pump"] == "sensor.pump"
    assert blocks[0].roles["mix_pump"] == "sensor.mix"

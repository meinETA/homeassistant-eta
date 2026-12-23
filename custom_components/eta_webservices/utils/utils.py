"""Various utility functions."""

from homeassistant.helpers.device_registry import DeviceInfo

from ..const import CUSTOM_UNIT_UNITLESS, DOMAIN  # noqa: TID252


def create_device_name(fub_name: str | None, install_name: str | None = None) -> str:
    """Build the device name shown in the UI.

    The "ETA > " prefix stops the frontend stripping the device name from
    entity names.
    """
    # "ETA" as install name would repeat the prefix ("ETA > ETA > Kessel")
    if install_name and install_name.strip().lower() == "eta":
        install_name = None
    parts = " > ".join(p for p in (install_name, fub_name) if p)
    return f"ETA > {parts}" if parts else "ETA"


def create_device_info(
    host: str,
    port: str,
    fub_name: str | None,
    install_name: str | None = None,
    *,
    display_name: str | None = None,
) -> DeviceInfo:
    """Build the DeviceInfo shared by all entities of an install.

    Identifier is host/port/FUB only, so it stays stable when the install name
    changes (else a rename orphans the old devices). display_name replaces
    fub_name in the shown name only, leaving the identifier untouched.

    The result is never read or modified afterwards: newer HA versions made
    DeviceInfo a dataclass and deprecate the dict-style access older versions
    require.
    """
    identifier = f"eta_{host.replace('.', '_')}_{port}" + (
        f"_{fub_name}" if fub_name else ""
    )

    return DeviceInfo(
        identifiers={(DOMAIN, identifier)},
        name=create_device_name(display_name or fub_name, install_name),
        manufacturer="ETA",
        configuration_url="https://www.meineta.at",
    )


def get_native_unit(unit):
    """Convert ETA API units to Home Assistant native units."""
    if unit == "%rH":
        return "%"
    if unit == "":
        return None
    if unit == CUSTOM_UNIT_UNITLESS:
        return None
    return unit


def parse_timeslot_value(value: str) -> tuple[str, str, str | None]:
    """Return the start, end, and optional temperature from an ETA timeslot.

    Return empty times if the separator or end time is missing.
    """
    parts = value.split("-")
    if len(parts) != 2:
        return "", "", None

    start_time = parts[0].strip()
    end_parts = parts[1].split()
    if not end_parts:
        return "", "", None

    end_time = end_parts[0]
    temperature = end_parts[1] if len(end_parts) > 1 else None
    return start_time, end_time, temperature

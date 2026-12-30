# Options

`Settings → Devices & Services → ETA Heating` → gear symbol (`Configure`):

- **Update API & polling settings**: changes the request limit and update interval.
- **Decimal places of writable values**: only shown if writable values are selected; see [writable values](../automations.md#writable-values).
- **ETA in the sidebar** shows the [plant card](../plant-card.md) as its own sidebar entry. *Entity editor* adds the list button to the card or gives the editor its own entry when the card is disabled.
- **User management** lets admins choose who sees Control and Analytics for this plant, even with the sidebar disabled. See [tab visibility and defaults](../plant-card.md#user-management).
- **Plant data upload**: shows the instance UUID, the deletion code and the last [upload](../plant-data-upload.md).
- **Migrate to the name-based scheme (v2)**: only for installations from before 2.0: changes entity IDs from `sensor.eta_<ip>_…` to `sensor.<name>_…`. History is kept; automations and dashboards that use entity IDs need to be adjusted.

## Request limit

**Maximum parallel API requests** controls how many requests are sent at once. Higher values are faster but put more load on the unit and can cause timeouts on older devices.

- Older ETA units: `3–5`
- Newer ETA units: `8–15` (if stable)
- If you see API errors or timeouts, reduce the value step by step.

## Update interval

**Sensor update interval** controls how often the entities are updated. Shorter intervals update the entities more often but put a higher load on the unit.

- Default: 60 s
- Options: 20, 30, 60, 90 or 120 s

Each update reads its values until the interval is over. Values not read by then keep their last value and are read first in the next update; after three updates in a row without a value, the entity becomes unavailable until the value is read again. A warning like `Sensor update: 12 of 340 values could not be read within 60 s` in the log means the interval is too short for the number of selected values: increase it, or select fewer values.

## Faster updates

Values shown on the [plant card](../plant-card.md) are read every 10 seconds, except values that change rarely (store level, hopper, ash box counter, pressure, outside and room temperature, heat meter readings, on/off keys, heating curve shift); those keep the normal update interval.

To read another entity that often too (e.g. the flow rate of the fresh water module), add the label **ETA Fast Update** to it in the entity settings. The integration creates this label automatically. Each labelled entity adds requests to the unit, so use it for a few values only. At most 50 values are read this fast (plant card values first); further labelled entities keep the normal update interval and a warning is logged. The integration marks the entities shown on the plant card with the label **ETA Fast Update Card**; filtering the entity list by both labels shows all values that are read this fast.

# Options

`Settings → Devices & Services → ETA Heating` → gear symbol (`Configure`):

- **Update API & polling settings**: changes the request limit and update interval.
- **Decimal places of writable values**: only shown if writable values are selected; see [writable values](../automations.md#writable-values).
- **ETA in the sidebar**: *Plant card* shows the [plant card](../plant-card.md) as its own sidebar entry, *Entity editor* adds the list button to it (or, without the plant card, the editor as its own sidebar entry). *Analytics on the plant card* shows or hides the analytics tab; the analytics sensors are always computed.
- **Plant data upload**: shows the instance UUID, the deletion code and the last [upload](../plant-data-upload.md).
- **Migrate to the name-based scheme (v2)**: only for installations from before 2.0: changes entity IDs from `sensor.eta_<ip>_…` to `sensor.<name>_…`. History is kept; automations and dashboards that use entity IDs need to be adjusted.

## Request limit

**Maximum parallel API requests** controls how many requests are sent at once. Higher values are faster but put more load on the unit and can cause timeouts on older devices.

- Older ETA units: `3–5`
- Newer ETA units: `8–15` (if stable)
- If you see API errors or timeouts, reduce the value step by step.

## Update interval

**Upload interval** controls how often the entities are updated. Shorter intervals will update the entities more often while putting a higher load on the unit.

- Default: 60 s
- Allowed range: 20 s - 120 s

If you see warnings that some values could not be read within the time limit, you may want to increase the value.

## Faster updates

Values shown on the [plant card](../plant-card.md) are read every 10 seconds, except values that change rarely (store level, hopper, ash box counter, pressure, outside and room temperature, heat meter readings, on/off keys, heating curve shift); those keep the normal update interval.

To read another entity that often too (e.g. the flow rate of the fresh water module), add the label **ETA Fast Update** to it in the entity settings. The integration creates this label automatically. Each labelled entity adds requests to the unit, so use it for a few values only. At most 50 values are read this fast (plant card values first); further labelled entities keep the normal update interval and a warning is logged. The integration marks the entities shown on the plant card with the label **ETA Fast Update Card**; filtering the entity list by both labels shows all values that are read this fast.

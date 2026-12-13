# ETA Heating for Home Assistant

Home Assistant integration for **ETA heating systems** (pellet, wood chip, log wood and combined boilers). It reads sensors, states and counters from your ETA unit and lets you switch and set writable parameters, all discovered automatically over the local ETA REST API. No cloud is required.

![Plant card: pellet boiler with storage, buffer, heating circuit and fresh water module](images/plant-card-pellets.png)

## What it does

- **Automatic discovery** of every value of your unit in the background, with presets and an [entity editor](getting-started/entity-editor.md) to pick the ones you want.
- **Sensors, states, switches and writable parameters** for everything the unit offers; schedules as `time` entities (API 1.2+).
- **[Plant card](plant-card.md)**: your plant like on the ETA touch display, with live values, animated pipes and a control tab.
- **[Analytics](analytics/index.md)**: energy signature, forecasts for store and ash box, deliveries and costs, consumption per day and month, boiler insights.
- **[Energy dashboard](energy-dashboard.md)** ready, **[error events](automations.md)** for automations.
- **[Plant data upload](plant-data-upload.md)**: send the data of your unit encrypted to the maintainers, so support for more ETA systems can be added.
- **Stable entity identities**: entity IDs stay the same across firmware updates, terminal language changes and IP changes.

| Control tab | Energy signature |
| --- | --- |
| ![Control tab](images/plant-card-control.png) | ![Energy signature](images/analytics-signature.png) |
| **Consumption** | **Boiler** |
| ![Consumption](images/analytics-consumption.png) | ![Boiler](images/analytics-boiler.png) |

## Start here

1. [Install the integration and add your unit](getting-started/installation.md).
2. Pick the values you want in the [entity editor](getting-started/entity-editor.md), or keep the *Recommended* preset.
3. Open the [plant card](plant-card.md) in the sidebar.

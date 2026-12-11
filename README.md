<img src="images/header-boilers.webp" alt="ETA boilers" title="ETA PU / PC, SH-P TWIN, eSH-eTWIN" align="right" height="80px"/>
<img src="custom_components/eta_webservices/brand/logo.png" alt="ETA" title="ETA" align="right" height="44px"/>

# ETA Heating for<br>Home Assistant

[![GitHub Release](https://img.shields.io/github/v/release/meinETA/homeassistant-eta?style=for-the-badge&label=Release)](https://github.com/meinETA/homeassistant-eta/releases)
[![Downloads](https://img.shields.io/github/downloads/meinETA/homeassistant-eta/total?style=for-the-badge&label=Downloads)](https://github.com/meinETA/homeassistant-eta/releases)
[![Issues](https://img.shields.io/github/issues/meinETA/homeassistant-eta?style=for-the-badge&label=Issues)](https://github.com/meinETA/homeassistant-eta/issues)
[![HACS](https://img.shields.io/badge/HACS-Default-41BDF5.svg?style=for-the-badge)](https://github.com/hacs/integration)

[![License: MIT](https://img.shields.io/badge/Licence-MIT-orange.svg)](LICENSE)
[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-2025.5%2B-41BDF5.svg)](https://www.home-assistant.io/)

<a href="https://www.buymeacoffee.com/christofpichler"><img src="https://cdn.buymeacoffee.com/buttons/v2/default-orange.png" alt="Buy me a coffee" height="44"></a>

Home Assistant integration for **ETA heating systems** (pellet, wood, and combined boilers). It reads sensors, states and counters from your ETA unit, and lets you switch and set writable parameters — all discovered automatically over the local [ETA REST API](https://www.meineta.at/javax.faces.resource/downloads/ETA-RESTful-v1.2.pdf.xhtml?ln=default&v=0), no cloud required.

[![Open your Home Assistant instance and open this repository inside HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=meinETA&repository=homeassistant-eta&category=integration)
[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=eta_webservices)

### Your plant on the dashboard

Your ETA plant on a dashboard, like on the touch display: detected automatically, with live values, animated pipes and a control tab. See [Plant card](#plant-card).

![Plant card: pellet boiler with storage, buffer, heating circuit and fresh water module](images/plant-card-pellets.png)

| Wood chip boiler | Control tab |
| --- | --- |
| ![Plant card: wood chip boiler with buffer and external demand](images/plant-card-chips.png) | ![Plant card: control tab with boiler, heating circuits and heating times](images/plant-card-control.png) |
| **Heating times** | **Card settings** |
| ![Plant card: editing the heating times of a heating circuit](images/plant-card-times.png) | ![Plant card settings: name, language, icons and manually assigned values](images/plant-card-settings.png) |

<img src="images/entity-editor.png" alt="Entity editor: menu tree of the terminal with search, presets and filters" width="560">

## Contents

[Features](#features) · [Plant card](#plant-card) · [Prerequisites](#prerequisites) · [Installation](#installation) · [Moving from the previous repository](#moving-from-the-previous-repository) · [Updating the sensor list](#updating-the-list-of-sensors) · [Error events](#error-events) · [Writable sensors](#writable-sensors) · [Services](#custom-services) · [Energy Dashboard](#integrating-the-eta-unit-into-the-energy-dashboard) · [Plant data upload](#plant-data-upload) · [Troubleshooting](#troubleshooting)

## Features

- **Automatic discovery** of every available endpoint on your ETA unit in the background after setup, with presets and an entity editor in the sidebar panel to pick the ones you want.
- **Sensors** for all numeric values (temperatures, pressures, power, flow, counters, …).
- **State sensors** for text states (e.g. `Ready`, `Heating`).
- **Switches** for on/off parameters, detected language-independently.
- **Writable parameters** as `number` entities for setpoints (°C, kg, %, …).
- **Schedules** as `time` entities (API v1.2+).
- **Error monitoring**: a binary sensor for active errors, the active-error count, the latest error message, plus [error events](#error-events) for automations.
- **Services** to write values directly to the unit ([details](#custom-services)).
- **Stable entity identities**: entity ids stay stable across firmware updates, terminal language changes and IP changes.
- **Analytics**: ash box fill level, pellet consumption per day and forecasts for ash box and pellet store ([details](#analytics)).
- **Energy Dashboard** ready ([details](#integrating-the-eta-unit-into-the-energy-dashboard)).
- **Plant data upload**: send the data of your unit encrypted to the maintainers with one button, so support for more ETA systems can be added ([details](#plant-data-upload)).

## Plant Card

The integration ships a dashboard card that shows the plant like the ETA touch display: storage, boiler, buffer, heating circuits and fresh water module with live values and animated pipes. No extra installation is needed; the card is loaded automatically.

- **Add it:** edit a dashboard, add a card and pick **ETA Plant**. A panel view gives the best result.
- **Sidebar:** alternatively, show the card as its own sidebar entry, no dashboard needed: `Configure` → **ETA in the sidebar** → *Plant card*. On by default. Admins change name, language and icons there via the gear and the entities via the list button; the sidebar shows the plant name.
- **Detection:** the plant layout is detected automatically from the selected sensors. If a value is missing on the card, select the matching value in the entity editor.
- **Assign values manually:** if a value is still missing or wrong, pick the right entity per value in the card settings (from a list or by pasting the entity ID), rename, hide or add plant parts. **Reset everything** returns to the automatic detection.
- **Control tab:** switch the boiler and heating circuits on or off and select heat, setback or time program. This needs the corresponding switches (e.g. *On/Off button*) to be selected in the entity editor. In read-only mode the tab is called **Operation** and only shows the states.
- **Heating times:** click the time bar of a heating circuit to edit its three time slots per day, for one day, Mon–Fri, Sat–Sun or all days. Needs ETA API 1.2 or newer and the time slots selected as writable sensors; otherwise they are read only.
- **Live values:** values shown on the card are read every 10 seconds, all other entities at the normal update interval.
- **Ash box:** fill level as a bar above the boiler (orange from 80 %, red from 100 % when ETA asks to empty it) and in the control tab with the expected emptying date.
- **Card settings:** plant (if several are configured), name, language and an icon per block (e.g. the exact boiler model).
- **Report a problem:** if the plant is not shown correctly, press **Upload Plant Data** on the ETA device (see [Plant data upload](#plant-data-upload)), then use **Open GitHub issue** in the card settings. It opens the issue form with your instance UUID filled in; add a screenshot. The plant data stays encrypted with the maintainers, nothing of it goes into the public issue.

Layouts that are not covered yet will be added based on reports.

### Analytics

Computed values on an extra device **ETA > [name] > Auswertung** (named in the language of the ETA terminal, e.g. *Analytics* for English), created when the needed ETA values are selected:

- **Ash box fill level** (%), from *Verbrauch seit Aschebox leeren* and *Aschebox leeren nach*.
- **Pellet consumption** today, yesterday and per day (14-day average), from *Gesamtverbrauch*. "Today" resets at midnight, so a statistics graph with "change" per day shows daily bars.
- **Ash box full in / on** and **pellet store lasts / empty on**: forecasts from the consumption. With most of the last year in Home Assistant's long-term statistics, every coming day uses last year's consumption of the same day (adjusted to the last 14 days), otherwise the 14-day average. **Forecast method** shows which one is used.

Wood chip plants usually report no consumption or stock; they only get the ash box fill level.

## Screenshots

Every ETA function block becomes a device, and its entities are grouped into the standard Home Assistant cards (Sensors, Configuration, Diagnostic):

<img src="images/devices_overview.png" alt="ETA Heating devices in Home Assistant" width="760">

|            Sensors             |              Diagnostic              |
| :----------------------------- | :----------------------------------- |
| ![Sensors](images/sensors.png) | ![Diagnostic](images/diagnostic.png) |

## Prerequisites

- **Compatibility:** works with any ETA unit that exposes the local webservices/REST API — pellet, wood and combined boilers.
- **Activate the webservices API on your ETA unit first** (see the official [documentation](https://www.meineta.at/javax.faces.resource/downloads/ETA-RESTful-v1.2.pdf.xhtml?ln=default&v=0)):
  - Log in to `meinETA`
  - Go to `Settings` in the **middle** of the page (not the bottom one!)
  - Click `Activate Webservices` and follow the instructions
- **API version 1.2 or higher is recommended.** On older firmware the integration falls back to a compatibility mode where some sensors may not be detected or identified correctly, and writable sensors may not work reliably (v1.1 lacks the endpoints needed to query value details). Firmware files are on `meinETA` (`Settings at the bottom → Installation & Software`).
- **Use a fixed address for the unit.** With stable entity identities a changed IP no longer breaks your entities or history, but the integration still connects to the unit by address — so a static DHCP lease (or a DNS name) keeps it reachable.

## Installation

### Home Assistant Marketplace (2026.11 and newer)

1. Go to **Settings → Marketplace** and search for **ETA Heating**.
2. Click **Install**.
3. Restart Home Assistant.

### HACS (2026.10 and older)

This integration is available in the **HACS default store**.

1. Open **HACS** and search for **ETA Heating** (or use the *Open in HACS* button above).
2. Click **Download**.
3. Restart Home Assistant.

### Manual

1. Copy the `custom_components/eta_webservices` folder into your Home Assistant `config/custom_components` directory.
2. Restart Home Assistant.

### Add the integration

Go to **Settings → Devices & Services → Add Integration**, search for **ETA Heating** and follow the steps (or use the *Add integration* button above).

Enter a **name** for the unit, its host and port. The name becomes the start of the entity IDs and device names, e.g. `sensor.keller_kessel` and "ETA > Keller > Kessel".

After the connection check, choose which entities the integration adds:

- **Preset**: *Recommended* (the values shown on the plant card, the default), *All* (every value found, several hundred entities on large systems) or *None* (pick them yourself afterwards).
- **Read-only mode**: no writable entities, switches become binary sensors, and nothing is ever written to the terminal. The plant card shows the states in the **Operation** tab, without controls.

The setup then finishes right away, and the integration scans every endpoint of the unit once in the background. On large systems (~800 entities) this takes **8–15 minutes**; a notification shows the progress, and the plant card shows *Scanning and setting up the plant …* until it is done. Normal operation later only polls the entities you selected.

To change the selection, open the **entity editor** (administrators only): the list button next to the gear in the plant card of the sidebar, or its own sidebar entry when the plant card is switched off. Both are set under `Configure` → **ETA in the sidebar** and on by default. The entity editor shows the menu tree of the terminal with a search, so you can tick single values or whole groups. Old sensor values in the tree are refreshed in the background when the editor is opened.

After the scan, the integration stores the raw API answers for the optional [plant data upload](#plant-data-upload); nothing is sent without pressing the button.

## Moving from the Previous Repository

Coming from `Tidone/homeassistant_eta_integration`? Update it to version 1.4.3 first, then follow the [migration guide](docs/migration.md). Your selection, entity IDs, devices and history are restored without a new scan.

## Updating the List of Sensors

If the sensors on the ETA unit change (e.g. new hardware is added), search the terminal again: open the entity editor (list button in the ETA sidebar panel) and press **Rediscover** at the bottom. The search runs in the background and takes a few minutes; the footer shows its progress, and the editor stays locked meanwhile. Afterwards the integration reloads and the editor shows the result:

- New values are added to the editor but not selected; tick the ones you want and save.
- Values the terminal no longer offers are removed. Their entities stay in Home Assistant as *unavailable* until you delete them under Settings → Entities.
- A selected value that moved to another category (e.g. from sensor to switch) stays selected in its new category.

## Options

`Settings → Devices & Services → ETA Heating` → gear symbol (`Configure`):

- **Update API & polling settings** — changes the request limit and update interval.
- **Decimal places of writable values** — only shown if writable values are selected; see [Writable Sensors](#writable-sensors).
- **ETA in the sidebar** — two ticks: *Plant card* shows the [plant card](#plant-card) as its own sidebar entry, *Entity editor* adds the list button to it (or, without the plant card, the editor as its own sidebar entry).
- **Plant data upload** — shows the instance UUID, the deletion code and the last [upload](#plant-data-upload).
- **Migrate to the name-based scheme (v2)** — only for installations from before 2.0: changes entity IDs from `sensor.eta_<ip>_…` to `sensor.<name>_…`. History is kept; automations and dashboards that use entity IDs need to be adjusted.

**Maximum parallel API requests** controls how many requests are sent at once. Higher values are faster but put more load on the unit and can cause timeouts on older devices.

- Older ETA units: `3–5`
- Newer ETA units: `8–15` (if stable)
- If you see API errors/timeouts, reduce the value step by step.

**Update interval:** each update reads its values until the interval is over. Values not read by then keep their last value and are read first in the next update; after three updates in a row without a value, the entity becomes unavailable until the value is read again. A warning like `Sensor update: 12 of 340 values could not be read within 60 s` in the log means the interval is too short for the number of selected values: increase it, or select fewer values.

**Faster updates for single entities:** values on the [plant card](#plant-card) are read every 10 seconds. To read another entity that often too (e.g. the flow rate of the fresh water module), add the label **ETA Fast Update** to it in the entity settings. The integration creates this label automatically. Each labelled entity adds requests to the unit, so use it for a few values only. At most 50 values are read this fast (plant card values first); further labelled entities keep the normal update interval and a warning is logged. The integration marks the entities shown on the plant card with the label **ETA Fast Update Card**; filtering the entity list by both labels shows all values that are read this fast.

## Error Events

The integration publishes an event whenever the ETA terminal reports a new error, or an active error is cleared. These can be handled in automations.

- New error → `eta_webservices_error_detected`
- Cleared error → `eta_webservices_error_cleared`

Each event carries this data:

| Name | Info | Sample Data |
|------------|----------------------------------------------------|---------------------------------------------------------------------------------------------|
| `msg` | Short error message | Water pressure too low 0,00 bar |
| `priority` | Error priority | Error |
| `time` | Time of the error, as reported by the ETA terminal | 2011-06-29T12:48:12 |
| `text` | Detailed error message | Top up heating water! If this warning occurs more than once a year, please contact plumber. |
| `fub` | Functional block of the error | Kessel |
| `host` | Address of the ETA terminal connection | 0.0.0.0 |
| `port` | Port of the ETA terminal connection | 8080 |

### Inspecting a live event

> Only possible while the ETA terminal actually reports an active error.

1. Open Home Assistant in two tabs.
2. Tab 1: `Settings → Devices & Services → Devices → ETA`.
3. Tab 2: `Developer tools → Events`, subscribe to `eta_webservices_error_detected`.
4. Tab 1: click the `Resend Error Events` button.
5. Tab 2: the detailed event info appears.

### Sending a test event

1. `Developer tools → Events`.
2. Event type: `eta_webservices_error_detected`.
3. Event data:
   ```yaml
   msg: Test
   priority: Error
   time: "2023-11-06T12:48:12"
   text: This is a test error.
   fub: Kessel
   host: 0.0.0.0
   port: 8080
   ```
4. Click `Fire Event` — your automation should trigger.

## Writable Sensors

Parameters with a unit of `°C`, `kg` or `%` can be written back to the unit. After choosing them as *Writable* in the entity editor, they appear on the ETA device page under **Configuration**. Read-only mode turns all of this off.

- **Decimal places:** some writable values are sent and shown by the terminal without their decimal places. Choose the ones whose decimal places should be handled anyway under `Configure` → **Decimal places of writable values**.
- **API v1.1 caveat:** v1.1 lacks the endpoints to query valid value ranges and to tell whether a sensor is writable at all. In compatibility mode the integration guesses the ranges and lists all sensors as potentially writable — you choose the ones that actually are.

> **Caution:** setting a parameter to an invalid value can render your ETA unit unusable. The authors are not responsible for damage caused by writing wrong values.

## Custom Services

The integration provides services to write values to the unit. See the [wiki](https://github.com/meinETA/homeassistant-eta/wiki/Custom-Services) for details.

## Integrating the ETA Unit into the Energy Dashboard

You can add the ETA unit to the Energy Dashboard by converting the total pellet consumption (kg) to energy (kWh) and adding it as a gas source.

Add a template sensor to your `configuration.yaml` (replace the entity id with your own total-consumption sensor). The factor `4.8` is an approximate kWh-per-kg value for wood pellets — adjust it for your fuel:

```yaml
# Convert pellet consumption (kg) to energy consumption (kWh)
template:
  - sensor:
      - name: eta_total_energy
        unit_of_measurement: kWh
        device_class: energy
        state_class: total_increasing
        state: >
          {% set src = states('sensor.eta_kessel_zahlerstande_gesamtverbrauch') %}
          {% if src not in ['unknown', 'unavailable', 'none'] %}
            {{ src | float(0) | multiply(4.8) | round(1) }}
          {% else %}
            {{ src }}
          {% endif %}
```

You can also create the same helper from the UI:

<img src="images/template_sensor.png" alt="Template helper" width="380">

Then add the new sensor to the gas sources of your Energy Dashboard.

## Plant Data Upload

After the setup, the integration reads all endpoints of the ETA unit once and stores the answers (the complete raw data of the unit). Pressing **Upload Plant Data** sends them to the maintainers, so support for more ETA systems can be built and tested. This is optional; nothing is sent without pressing the button.

- **Where:** Settings → Devices & services → ETA Heating → the ETA device → **Diagnostic** → **Upload Plant Data**. A notification confirms the upload.
- **What:** the menu, units and current values of the unit, the integration settings (selected entities, options), the integration and Home Assistant version; no IP address and no names you gave in Home Assistant. It is encrypted before it leaves Home Assistant, only the maintainers can read it.
- **Check it:** the diagnostics (Settings → Devices & services → ETA Heating → ⋮ → Download diagnostics) contain the same data unencrypted.
- **Instance UUID and deletion code:** Settings → Devices & services → ETA Heating → Configure → Plant data upload. The UUID identifies your upload in an issue; keep the deletion code to yourself.
- **Report a problem:** after the upload, open a [plant card issue](https://github.com/meinETA/homeassistant-eta/issues/new?template=plant-card.yml) (or use **Open GitHub issue** in the card settings, which fills in the UUID). Issues are public: never attach the diagnostics.
- **Delete:** to have uploaded data deleted, open an issue with the instance UUID and the deletion code.

## Troubleshooting

Enable verbose logs in the setup dialog (where you enter host and port) to log all communication. After setup, download them at `Settings → System → Logs → Download Full Log`.

If entities are missing or wrong, [upload the plant data](#plant-data-upload) and put the instance UUID into the issue instead of attaching the diagnostics: issues are public, the upload is encrypted. To read the raw API answers again (e.g. after a firmware update), enable and press **Fetch Raw API Data** on the ETA device, then upload again.

> Logs can be large and may contain data from other integrations. Trim the file before sharing it publicly.

## Development

Run the unit tests from the repository root:

```bash
pip3 install -r requirements_test.txt
python3 -m pytest tests/ -v
```

Found a bug or have an idea? Please [open an issue](https://github.com/meinETA/homeassistant-eta/issues).

## Credits

Originally created by [nigl](https://github.com/nigl/homeassistant_eta_integration) and substantially extended by [Tidone](https://github.com/Tidone/homeassistant_eta_integration); now maintained by Tidone and [christofpichler](https://github.com/christofpichler). Built on the ETA REST API.

## License

Released under the [MIT License](LICENSE).

Exception: the icons in `custom_components/eta_webservices/www/icons/` are the property of ETA Heiztechnik GmbH, are not licensed under MIT and may only be used as part of this integration. See the [NOTICE](custom_components/eta_webservices/www/icons/NOTICE) file in that directory. The same applies to the ETA logo in `custom_components/eta_webservices/brand/` and to the plant card screenshots and header image (`images/plant-card-*.png`, `images/header-boilers.webp`), which show these icons.

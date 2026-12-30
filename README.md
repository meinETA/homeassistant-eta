<img src="docs/images/header-boilers.webp" alt="ETA boilers" title="ETA PU / PC, SH-P TWIN, eSH-eTWIN" align="right" height="80px"/>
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

[![Documentation](https://img.shields.io/badge/Documentation-English-FFC400?style=for-the-badge&logo=materialformkdocs&logoColor=black)](https://meineta.github.io/homeassistant-eta/)
[![Dokumentation](https://img.shields.io/badge/Dokumentation-Deutsch-FFC400?style=for-the-badge&logo=materialformkdocs&logoColor=black)](https://meineta.github.io/homeassistant-eta/de/)

[![Open your Home Assistant instance and open this repository inside HACS.](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=meinETA&repository=homeassistant-eta&category=integration)
[![Open your Home Assistant instance and start setting up a new integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=eta_webservices)

### Your plant on the dashboard

Your ETA plant on a dashboard, like on the touch display: detected automatically, with live values, animated pipes, a control tab and analytics.

![Plant card: pellet boiler with storage, buffer, heating circuit and fresh water module](docs/images/plant-card-pellets.png)

| Control tab | Energy signature |
| --- | --- |
| ![Plant card: control tab with boiler, heating circuits and heating times](docs/images/plant-card-control.png) | ![Analytics: energy signature with heating limit, slope and store forecast](docs/images/analytics-signature.png) |
| **Consumption** | **Boiler** |
| ![Analytics: consumption per month with last year and the energy signature](docs/images/analytics-consumption.png) | ![Analytics: boiler utilisation, flue gas, ignitions and service counters](docs/images/analytics-boiler.png) |

## Features

- **Automatic discovery** of every value of your unit, with an entity editor to pick the ones you want
- **Sensors, switches and writable parameters** for everything the unit offers
- **Plant card** like the ETA touch display, with a control tab
- **Analytics**: energy signature, forecasts, deliveries and costs, consumption, boiler insights
- **Energy dashboard** ready, **error events** for automations
- **Plant data upload** to help support more ETA systems

### ➜ [Read the documentation](https://meineta.github.io/homeassistant-eta/) · [Dokumentation auf Deutsch](https://meineta.github.io/homeassistant-eta/de/)

## Installation

1. **Activate the webservices API** on your ETA unit (`meinETA` → `Settings` in the middle of the page → `Activate Webservices`). API 1.2 or newer is recommended.
2. **Install** via **Settings → Marketplace** (Home Assistant 2026.11 and newer) or **HACS**, then restart Home Assistant.
3. **Add the integration:** Settings → Devices & Services → Add Integration → **ETA Heating**.

Coming from `Tidone/homeassistant_eta_integration`? See the [migration guide](docs/migration.md).

## Support

[Open an issue](https://github.com/meinETA/homeassistant-eta/issues) for bugs and feature requests, with the instance UUID of the [plant data upload](https://meineta.github.io/homeassistant-eta/plant-data-upload/). Questions and exchange with other users: [Discussions](https://github.com/meinETA/homeassistant-eta/discussions). Contributions: see [CONTRIBUTING](CONTRIBUTING.md).

## Credits

Originally created by [nigl](https://github.com/nigl/homeassistant_eta_integration) and substantially extended by [Tidone](https://github.com/Tidone/homeassistant_eta_integration); now maintained by Tidone and [christofpichler](https://github.com/christofpichler). Built on the ETA REST API.

## License

Released under the [MIT License](LICENSE).

Exception: the icons in `custom_components/eta_webservices/plant_card/www/icons/` are the property of ETA Heiztechnik GmbH, are not licensed under MIT and may only be used as part of this integration. See the [NOTICE](custom_components/eta_webservices/plant_card/www/icons/NOTICE) file in that directory. The same applies to the ETA logo in `custom_components/eta_webservices/brand/` and to the plant card screenshots and header image (`docs/images/plant-card-*.png`, `docs/images/header-boilers.webp`), which show these icons.

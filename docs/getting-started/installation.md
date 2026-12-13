# Installation

## Prerequisites

- **Compatibility:** works with any ETA unit that exposes the local webservices/REST API: pellet, wood chip, log wood and combined boilers.
- **Activate the webservices API on your ETA unit first** (see the official [documentation](https://www.meineta.at/javax.faces.resource/downloads/ETA-RESTful-v1.2.pdf.xhtml?ln=default&v=0)):
    - Log in to `meinETA`
    - Go to `Settings` in the **middle** of the page (not the bottom one)
    - Click `Activate Webservices` and follow the instructions
- **API version 1.2 or higher is recommended.** On older firmware the integration falls back to a compatibility mode where some sensors may not be detected or identified correctly, and writable sensors may not work reliably. Firmware files are on `meinETA` (`Settings at the bottom → Installation & Software`).
- **Use a fixed address for the unit.** A static DHCP lease (or a DNS name) keeps it reachable.

## Install

=== "Home Assistant Marketplace (2026.11 and newer)"

    1. Go to **Settings → Marketplace** and search for **ETA Heating**.
    2. Click **Install**.
    3. Restart Home Assistant.

=== "HACS (2026.10 and older)"

    The integration is in the **HACS default store**.

    1. Open **HACS** and search for **ETA Heating**.
    2. Click **Download**.
    3. Restart Home Assistant.

=== "Manual"

    1. Copy the `custom_components/eta_webservices` folder into your Home Assistant `config/custom_components` directory.
    2. Restart Home Assistant.

## Add the integration

Go to **Settings → Devices & Services → Add Integration**, search for **ETA Heating** and follow the steps.

Enter a **name** for the unit, its host and port. The name becomes the start of the entity IDs and device names, e.g. `sensor.keller_kessel` and "ETA > Keller > Kessel".

After the connection check, choose which entities the integration adds:

- **Preset**: *Recommended* (the values used by the plant card and the analytics, the default), *All* (every value found, several hundred entities on large systems) or *None* (pick them yourself afterwards).
- **Read-only mode**: no writable entities, switches become binary sensors, and nothing is ever written to the terminal. The plant card shows the states in the **Operation** tab, without controls.

The setup then finishes right away, and the integration scans every endpoint of the unit once in the background. On large systems (~800 entities) this takes **8–15 minutes**; a notification shows the progress, and the plant card shows *Scanning and setting up the plant …* until it is done. Normal operation later only polls the entities you selected.

After the scan, the integration stores the raw API answers for the optional [plant data upload](../plant-data-upload.md); nothing is sent without pressing the button.

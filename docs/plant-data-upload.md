# Plant data upload

After the setup, the integration reads all endpoints of the ETA unit once and stores the answers (the complete raw data of the unit). Pressing **Upload Plant Data** sends them to the maintainers, so support for more ETA systems can be built and tested. This is optional; nothing is sent without pressing the button.

- **Where:** Settings → Devices & services → ETA Heating → the ETA device → **Diagnostic** → **Upload Plant Data**. A notification confirms the upload.
- **What:** the menu, units and current values of the unit, the integration settings (selected entities, options), the integration and Home Assistant version; no IP address and no names you gave in Home Assistant. It is encrypted before it leaves Home Assistant, only the maintainers can read it.
- **With history:** **Upload Plant Data with History** sends the same and the long-term statistics Home Assistant keeps of the ETA values: hourly values of the boiler, store, buffer and outside temperature, daily values of everything else, for up to two years, and the operating states of the boiler of the last ten days. With it, the analytics can be checked against real plants. Such a history shows, for example, when a house was heated less, such as during a holiday. The notification names the sent period and the values without history. Only one upload every ten minutes is accepted.
- **Check it:** the diagnostics (Settings → Devices & services → ETA Heating → ⋮ → Download diagnostics) contain the same data unencrypted (without the history, which you can see in Home Assistant under **History**).
- **Instance UUID and deletion code:** Settings → Devices & services → ETA Heating → Configure → Plant data upload. The UUID identifies your upload in an issue; keep the deletion code to yourself.
- **Report a problem:** after the upload, open an [issue](https://github.com/meinETA/homeassistant-eta/issues/new/choose) with the instance UUID (or use **Open GitHub issue** in the card settings, which fills it in). Issues are public: never attach the diagnostics.
- **Delete:** to have uploaded data deleted, open an issue with the instance UUID and the deletion code.

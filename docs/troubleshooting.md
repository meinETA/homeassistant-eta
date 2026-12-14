# Troubleshooting

## Logs

Enable verbose logs in the setup dialog (where you enter host and port) to log all communication. After setup, enable debug logging under Settings → Devices & services → ETA Heating → *Enable debug logging*, reproduce the problem and download the log at `Settings → System → Logs → Download Full Log`.

!!! note
    Logs can be large and may contain data from other integrations. Trim the file before sharing it publicly.

## Missing or wrong entities

[Upload the plant data](plant-data-upload.md) and put the instance UUID into the issue instead of attaching the diagnostics: issues are public, the upload is encrypted. To read the raw API answers again (e.g. after a firmware update), enable and press **Fetch Raw API Data** on the ETA device, then upload again.

## The analytics show "collecting data"

The analytics work on the long-term statistics of Home Assistant, which only exist for selected entities and only from the moment they were selected. See [Analytics → Requirements](analytics/index.md#requirements).

# Troubleshooting

## Logs

Enable verbose logs in the setup dialog (where you enter host and port) to log all communication. After setup, enable debug logging under Settings → Devices & services → ETA Heating → *Enable debug logging*, reproduce the problem and download the log at `Settings → System → Logs → Download Full Log`.

!!! note
    Logs can be large and may contain data from other integrations. Trim the file before sharing it publicly.

## Missing or wrong entities

[Upload the plant data](plant-data-upload.md) and put the instance UUID into the issue instead of attaching the diagnostics: issues are public, the upload is encrypted. To read the raw API answers again (e.g. after a firmware update), enable and press **Fetch Raw API Data** on the ETA device, then upload again.

## The analytics show "collecting data"

The analytics work on the long-term statistics of Home Assistant, which only exist for selected entities and only from the moment they were selected. See [Analytics → Requirements](analytics/index.md#requirements).

## Reading single values without an entity

To check a few values of the plant without creating sensors, an admin can read them once over the websocket command `eta_webservices/entity_values/read`. It takes the config entry ID (in the URL of the entry under Settings → Devices & services → ETA Heating) and at most 20 URIs from the plant's menu, selected as entities or not. Every value is read fresh from the terminal (`GET /user/var/<uri>`); nothing is written, stored or changed. Run it in the browser console of a Home Assistant tab:

```js
await document.querySelector("home-assistant").hass.callWS({
  type: "eta_webservices/entity_values/read",
  entry_id: "01JF8Z6T2W3K5Q9V7M4N0P1R2S",
  uris: ["/120/10111/0/0/12169", "/40/10211/0/11133/0", "/40/10021", "/999/1/0/0/1"],
});
```

```json
{
  "entry_id": "01JF8Z6T2W3K5Q9V7M4N0P1R2S",
  "results": [
    {"uri": "/120/10111/0/0/12169", "value": 75, "unit": "°C", "fetched_at": "2026-12-25T13:52:08.412345+00:00"},
    {"uri": "/40/10211/0/11133/0", "value": "Aus", "unit": null, "fetched_at": "2026-12-25T13:52:08.398102+00:00"},
    {"uri": "/40/10021", "error": "invalid_response", "message": "The terminal returned no value"},
    {"uri": "/999/1/0/0/1", "error": "unknown_uri", "message": "Not a value of the plant's menu"}
  ]
}
```

`fetched_at` is the time the terminal answered. A value that could not be read has an `error` instead (`unknown_uri`, `timeout`, `invalid_response`, `request_failed`), never an older value. Values not read within 30 s are reported as `timeout`; the others are still returned.

# Entity editor mock

A standalone, clickable page around the **entity selection editor**. The editor replaces the long entity dropdowns of the options flow and is opened from the (admin-only) list button next to the gear in the plant sidebar panel.

The page loads the real editor of the integration (`custom_components/eta_webservices/entity_editor/www/eta-entity-editor.js`) with real data from the test fixtures (one plant, 485 values) and a fake `hass`. Use it to check the UX and take screenshots without Home Assistant. It changes nothing in the integration.

## Open it

From the repository root (the page loads the editor from `custom_components/`):

```bash
python3 -m http.server 8000
```

Then open <http://localhost:8000/mock/entity_editor/> and click the list icon next to the gear (top right). Opening `index.html` directly in a browser also works.

The dashed buttons in the top bar switch between German/English and light/dark. "Save" doesn't store anything; it prints the payload that would be sent to the backend below the card placeholder.

### URL options (handy for screenshots)

| Parameter | Effect |
|---|---|
| `open=1` | open the editor right away |
| `q=kg` | prefill the search (needs `open=1`) |
| `clear=1` | press the search field's X right after (needs `q`) |
| `expand=1` | expand all groups that contain selected values |
| `lang=de` / `theme=light` | start in German / light mode |
| `demo=edit\|readonly\|all\|recommended` | run a scripted scenario and show a summary overlay |
| `save=1` | press Save after the scenario (needs `demo`) |
| `stale=3` | the backend reports 3 stored values missing in the menu (red warning strip) |
| `error=tree_unavailable` | loading fails with this error code (`not_found`, `not_loaded`, `discovery_running`, `tree_unavailable`, or any other text) |
| `refresh=fresh` | the stored values are current: no refresh (by default, the values are refreshed after 2 s and every number goes up by 1) |
| `refresh=fail` | the value refresh fails after 2 s; the old values stay |
| `refresh_delay=0` | the refresh takes this many milliseconds instead of 2000 |
| `rediscover=fail` | "Rediscover" in the footer fails at 40 % (by default it finishes after about 3 s with 3 new, 1 removed and 2 moved values and reloads the tree) |
| `rediscover_ms=0` | milliseconds per 10 % step of the rediscovery instead of 300; `sync` runs it all at once (screenshots of the end states) |
| `demo=rediscover` | press "Rediscover" right away (confirms the question) |

Example: `http://localhost:8000/mock/entity_editor/?open=1&demo=readonly&save=1`

## Files

- `index.html` copies the panel chrome and provides a fake `hass` that answers the websocket calls from `data.js`.
- `data.js` is generated; don't edit it.
- `build_data.py` regenerates `data.js` from `tests/fixtures/api_endpoint_data.json` (menu tree) and `tests/fixtures/api_assignment_reference_values_v12.json` (classified values). The recommended set comes from `roles.json`. Run it with `python3 mock/entity_editor/build_data.py`.

## Backend contract

The fake `hass` answers the websocket commands of `entity_editor/websocket.py`:

- `eta_webservices/entity_tree` → `{tree, selection, read_only, recommended}`
  - `tree` is the menu tree. Each value node has `ep: {kinds, ids: {kind: unique_id}, unit, value}`.
  - `selection` holds the existing `chosen_float_sensors`, `chosen_switches`, `chosen_text_sensors`, `chosen_writable_sensors` and `chosen_pending_sensors` lists.
  - `recommended` is a list of URIs.
  - `stale_count` is the number of stored values missing in the menu; `last_discovery` and `values_updated_at` (time of the shown values) are ISO times or `null`.
- `eta_webservices/entity_values/subscribe` (via `hass.connection.subscribeMessage`) → events `{refreshing: true}`, then `{refreshing: false, values: {uri: value}, updated_at}` or `{refreshing: false, error: true, updated_at}`. The integration only refreshes values older than 30 minutes; otherwise the first event carries the current values.
- `eta_webservices/entity_rediscover` → `{}`; starts a rediscovery in the background. The subscription then sends `{rediscovery: "running", progress}`, and `{rediscovery: "finished", added, removed, moved}` once the integration is loaded again (the editor reloads the tree), or `{rediscovery: "failed"}`. `entity_tree` returns `rediscovering: true` while one runs.
- `eta_webservices/entity_selection/save` with `{selection: {chosen_*...}, read_only}` → `{changed}`.

Chosen ids that aren't in the tree are sent back unchanged. In read-only mode, writable entities are removed and switches stay selectable; the integration creates them as binary sensors and refuses every write to the terminal.

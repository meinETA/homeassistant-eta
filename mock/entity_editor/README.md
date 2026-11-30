# Entity editor mock

A standalone, clickable mock of the planned **entity selection editor**. The editor will replace the long entity dropdowns in the config/options flow. It is opened from a new (admin-only) button next to the gear in the plant sidebar panel.

The mock uses real data from the test fixtures (one plant, 485 values). Its purpose is to judge the UX before any backend work is done. It does not talk to Home Assistant and changes nothing in the integration.

## Open it

From this folder:

```bash
python3 -m http.server 8000
```

Then open <http://localhost:8000> and click the list icon next to the gear (top right). Opening `index.html` directly in a browser also works.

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

Example: `http://localhost:8000/?open=1&demo=readonly&save=1`

## Files

- `eta-entity-editor.js` is the editor itself: the `<eta-entity-editor>` custom element, written in the same plain style as `eta-plant-card.js`. It only uses `hass.callWS`, so it can move into the integration unchanged.
- `index.html` copies the panel chrome and provides a fake `hass` that answers the websocket calls from `data.js`.
- `data.js` is generated; don't edit it.
- `build_data.py` regenerates `data.js` from `tests/fixtures/api_endpoint_data.json` (menu tree) and `tests/fixtures/api_assignment_reference_values_v12.json` (classified values). The recommended set comes from `roles.json`. Run it with `python3 mock/entity_editor/build_data.py`.

## Planned backend contract

The mock answers two websocket commands the way the backend is expected to:

- `eta_webservices/entity_tree` → `{tree, selection, read_only, recommended}`
  - `tree` is the menu tree. Each value node has `ep: {kinds, ids: {kind: unique_id}, unit, value}`.
  - `selection` holds the existing `chosen_float_sensors`, `chosen_switches`, `chosen_text_sensors`, `chosen_writable_sensors` and `chosen_pending_sensors` lists.
  - `recommended` is a list of URIs.
- `eta_webservices/entity_selection/save` with `{selection: {chosen_*...}, read_only}`.

Chosen ids that aren't in the tree are sent back unchanged. In read-only mode, writable entities are removed and switches stay selectable; the backend creates them as binary sensors.

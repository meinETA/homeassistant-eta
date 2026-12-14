# Various helper scripts to manage the fixtures

All commands must be executed in the venv!

```
python3 -m venv venv
pip install -r requirements_test.txt
source venv/bin/activate
```

## Update API fixture

This script will connect to the ETA termnal, request the menu endpoint, and then loop through all available nodes and request their var and varinfo.\
The responses are then written to the `api_endpoint_data.json` fixture file.

```
/update_endpoint_data_fixture.py --host 192.168.0.25 --port 9091 --mode add-only -v
```

## Update sensor reference fixture

These scripts will execute the respective `_get_all_sensors_vxx` function from `api.py` while mocking the API calls to redirect them to the API fixture.\
The enumerated sensors are then written to the respective `api_assignment_reference_values_vxx.json` fixture file.

These scripts are used to update the fixture file if the sensor enumeration functions are updated. The fixture files are used in the unit tests, and because there are so many available sensors, updating the fixtures by hand is almost impossible.

**Note:** Use git to verify that the correct sensors have been updated/added/deleted!

```
./update_sensor_reference_v11.py --mode update -v
./update_sensor_reference_v12.py --mode update -v
```

## Find undetected endpoints

This script runs `EtaAPI.get_all_sensors` with all API calls redirected to the `api_endpoint_data.json` fixture, compares the result with all endpoints listed in the `/user/menu` endpoint, and writes `tests/undetected_endpoints.md`.\
The report lists every endpoint which was not detected, together with the reason why it was skipped. Duplicate endpoints (same menu path) are omitted if at least one of their URIs was detected, as are endpoints whose varinfo request failed. By default, endpoints whose var value is `xxx` (`--no-filter-xxx`) or which have `advTextOffset` 0 and an empty `strValue` (`--no-filter-empty`) are omitted as well.

```
./find_undetected_endpoints.py
./find_undetected_endpoints.py --force-legacy --output ../undetected_endpoints_v11.md
```

Endpoints which are marked as writable in their varinfo response (`isWritable="1"`) are not part of this report, they are handled by `find_undetected_writable_endpoints.py`.\
This script lists all writable endpoints which were neither detected as writable sensor nor as switch, together with the category they were detected as instead (or the reason why they were not detected at all) and the reason why they are not writable.
The same filters apply, and by default endpoints whose unit is not a writable unit are omitted as well (`--no-filter-non-writable-units`).
The report is written to `tests/undetected_writable_endpoints.md`.

```
./find_undetected_writable_endpoints.py
./find_undetected_writable_endpoints.py --endpoint-data ../fixtures/additional_data/plant-0c209b39-0c209b39-api_endpoint_data.json
```

## Summarize undetected endpoints of multiple plants

This script runs both `find_undetected_endpoints.py` and `find_undetected_writable_endpoints.py` with their default filters for every subfolder of `tests/plants` which contains an `api_endpoint_data.json`.\
The reports of both scripts are written into each subfolder, and a summary of all missing endpoints of all plants is written to `tests/plants/SUMMARY.md`.

```
./summarize_plants.py
```

## Fixture server

This script emulates an ETA terminal: every GET request is answered from a fixture file, so the integration can be run against it (host of the machine running the script, port 8081).

With `--timeout-tests`, a random set of var/varinfo endpoints does not answer in time, to test the retries of the discovery and the raw data collection. Some of them only time out on their first request, the others on every request. A request is held for `--timeout-delay` seconds (default 40, longer than the 30 s timeout of the integration's requests). The selection is printed at startup and can be reproduced with `--seed`. `--timeout-api once|always` lets the API version check time out as well, which fails the discovery. Restart the server to reset the "first request only" state.

```
./fixture_server.py --fixture ../plants/<plant>/api_endpoint_data.json
./fixture_server.py --timeout-tests --timeout-count 20 --timeout-once-ratio 0.5 --seed 42
./fixture_server.py --timeout-tests --timeout-count 0 --timeout-api once
```

## Convert fixture file to Unicode

This script will open the fixture file and replace all escaped unicode sequences (`\u...`) with the actual unicode characters.\
All fixture files have already been converted, so this script should not be needed any more.

```
./convert_unicode.py ../fixtures/v5_config_data.json
```
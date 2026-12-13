# Automations

## Error events

The integration fires an event whenever the ETA terminal reports a new error, or an active error is cleared:

- New error → `eta_webservices_error_detected`
- Cleared error → `eta_webservices_error_cleared`

Each event carries this data:

| Name | Info | Sample data |
| --- | --- | --- |
| `msg` | Short error message | Water pressure too low 0,00 bar |
| `priority` | Error priority | Error |
| `time` | Time of the error, as reported by the ETA terminal | 2011-06-29T12:48:12 |
| `text` | Detailed error message | Top up heating water! … |
| `fub` | Functional block of the error | Kessel |
| `host` | Address of the ETA terminal connection | 0.0.0.0 |
| `port` | Port of the ETA terminal connection | 8080 |

### Inspecting a live event

Only possible while the ETA terminal actually reports an active error.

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
4. Click `Fire Event`; your automation should trigger.

## Writable values

Parameters with a unit of `°C`, `kg` or `%` can be written back to the unit. After choosing them as *Writable* in the entity editor, they appear on the ETA device page under **Configuration**. Read-only mode turns all of this off.

- **Decimal places:** some writable values are sent and shown by the terminal without their decimal places. Choose the ones whose decimal places should be handled anyway under `Configure` → **Decimal places of writable values**.
- **API v1.1:** v1.1 lacks the endpoints to query valid value ranges and to tell whether a value is writable at all. In compatibility mode the integration guesses the ranges and lists all values as potentially writable; you choose the ones that actually are.

!!! warning
    Setting a parameter to an invalid value can render your ETA unit unusable. The authors are not responsible for damage caused by writing wrong values.

## Services

The integration provides services to write values to the unit. See the [wiki](https://github.com/meinETA/homeassistant-eta/wiki/Custom-Services) for details.

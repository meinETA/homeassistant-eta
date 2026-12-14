# Services

!!! note
    These services only work if **Read-only mode** is turned off; otherwise they raise an error.

## `Set value`

Writes a raw value to an ETA endpoint.

!!! warning
    This service is low-level and does not apply the `scale_factor` or any other attribute of the endpoint. The raw value has to be calculated by hand.
    E.g. if an endpoint has a `scale_factor` of 10 and the value 55 should be set, write 550 to the endpoint.

## `Set scaled value`

Sets the value of a writable entity. In contrast to `Set value`, this service works on the writable entities instead of the low-level endpoint URIs, and it applies the `scale_factor` and `dec_places` attributes before writing the value to the ETA unit.

The optional field `Force decimals` ignores the `dec_places` attribute and writes the value as entered. Use it if the ETA API reports wrong `dec_places`, i.e. if it says an endpoint only supports whole numbers although it also accepts decimals.

## `Update a timeslot`

Updates the begin and end times of timeslot endpoints. The service is only available once at least one timeslot entity has been selected as writable.

## `Update a timeslot and its target temperature`

Works like [`Update a timeslot`](#update-a-timeslot), with an additional temperature field to set the target temperature within the timeslot (e.g. the target temperature for hot water timeslots).

This service is also only available once at least one of the respective entities has been selected as writable.

## Testing a service

1. Open Home Assistant.
1. Go to `Settings → Tools → Actions`.
1. Select the `ETA Heating: Set value` action.
1. Enter the endpoint URI (e.g. `/40/10021/0/0/12080`, which should be the on/off button of the ETA unit).
1. Enter the value to write (e.g. `1803` to turn on the heating unit).
1. Some endpoints, such as the heating times, need a begin and end time in addition to the value.
    - Use the respective timeslot services to write these endpoints.

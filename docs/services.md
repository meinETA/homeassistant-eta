# Services

!!! note
    These services only work if the **read-only** mode is deactivated, otherwise they throw an error!

## `Set Value` Service

This integration implements a custom service to write values to ETA endpoints.

!!!warning
    This service is very low-level and does not respect the `scale_factor` and other attributes of the endpoints! You have to calculate the correct raw value yourself!
    E.g. If an endpoint has a `scale_factor` of 10 and you want set the value 55, you have to write 550 to the endpoint.

## `Set Scaled Value` Service

This service can be used to set a value to a writable sensor. In contrast to the `Set Value` service, this service operates on the writable sensors, and not on the actual low-level urls. It also automatically applies the `scale_factor` and `dec_places` attributes before writing the value to the ETA unit.

It has an additional boolean argument, `Force decimals`, which can be set to ignore the `dec_places` attribute and force the API to write the actual value to the ETA unit. Use this if the ETA API provides wrong values for `dec_places`, i.e. if it says an endpoint only supports whole numbers when in reality is also supports decimal numbers.

## `Update Timeslot` Service

This service can be used to update the begin and end times of timeslot endpoints. To enable this service the timeslot sensors have to be added to the list of writable sensors first!

## `Update Timeslot and its Temperature` Service

This service is the same as the [Update Timeslot Service](#update-timeslot-service) but it has an extra temperature field to set the target temperature within the timeslot (e.g. target temperature for water heating timeslots).

This service is also only enabled if the respective sensors have been added to the list of writable sensors.

## Testing a Service

1. Open Home Assistant
1. Go to `Settings` -> `Tools` -> `Actions`
1. Select the `Eta Sensors: Set value` service
1. Enter the numeric part of the endpoint URI (e.g. `/40/10021/0/0/12080`, which should represent the On/Off button of the ETA unit)
1. Enter the value you want to write (e.g. `1803` to turn on the heating unit)
1. Some endpoints, such as the heating windows, require a begin and end time in addition to the value
    - Choose the respective services to write these endpoints

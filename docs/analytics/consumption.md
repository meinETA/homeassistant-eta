# Consumption

The view **Consumption** switches between **Months** and **Days**.

![Analytics: consumption per month](../images/analytics-consumption.png)

## Months

Twelve months of consumption (kg, or kWh for heat), with last year as a line and the **value expected by the energy signature** as a mark. The arrows page back by twelve months (as far as the history goes).

Next to it, **Deviation from the energy signature** compares each complete month with the expected consumption, computed from the curve and the daily mean outside temperature of every single day of the month:

- **above:** more used than the weather explains, e.g. higher room temperatures, more hot water, a changed heating curve or a defect;
- **below:** less, e.g. solar gains, absence or a second heat source;
- within **±5 %** it counts as *as expected*.

## Days

One calendar month with a bar per day; the arrows step through the history month by month.

- **Yellow line:** moving average of the last 7 days. In summer a boiler often fires only every two or three days (hot water charged via the buffer), so single days jump between zero and several kilograms; the average smooths this.
- **Orange line:** the value expected by the energy signature, also as a 7-day average. Yellow above orange means more was used than the outside temperature explains.
- **Grey line at 0:** a day without burner operation.
- **Burner days:** days with consumption in the month, with the average per burner day.

The tooltip of a day shows the mean outside temperature, the expected value and the ignitions.

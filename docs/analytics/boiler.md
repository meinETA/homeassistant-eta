# Boiler

The view **Boiler** shows how the boiler operates, per month for the last twelve months with last year as a dashed line, and the current figures as tiles.

![Analytics: boiler view](../images/analytics-boiler.png)

## Utilisation

Full-load hours per hour of the period, i.e. the mean output relative to the nominal power. If it stays low even in winter, the boiler is generously sized for the heat demand; long burn phases with sufficient buffer volume compensate for this.

## Flue gas temperature and residual oxygen

Means over the hours with burner operation only, **weighted by the full-load share** of each hour; stand-by hours do not count. An hour counts as operation from 6 minutes of full-load equivalent.

- If the flue gas temperature is higher than last year at comparable utilisation, deposits reduce the heat transfer of the heat exchanger; cleaning lowers flue gas temperature and flue gas loss. The tile shows the difference to the same period last year.
- Residual oxygen shows the excess air of the combustion; the lambda probe controls it depending on the load.

## Ignitions

From the boiler's ignition counter (`0/0/12018`): ignitions per day and **full-load hours per ignition**, the mean operating time per burn phase converted to nominal power.

- Every ignition causes start-up losses and higher emissions during the start phase.
- Few ignitions with long burn phases indicate a suitable power setting and sufficient buffer volume.
- Many short burn phases (cycling) indicate too high power, too small switching differentials or too little buffer capacity.

## Service and cleaning

**Full-load hours in total** (also in days of 24 hours), **since service** and **since cleaning**: the counters of the boiler since they were last reset. A date appears when the reset lies within the history.

## Auxiliary power

Electrical energy of the boiler (fans, feed system, ignition and control) per month and for the last 30 days, where the boiler measures it.

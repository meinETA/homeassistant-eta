# Analytics

The analytics compute values that the ETA unit does not offer itself: an energy signature of your building, forecasts for store and ash box, the cost of the fuel actually burnt, consumption per day and month, and insights into the operation of the boiler.

They appear in two places:

- **Sensors** on an extra device **ETA > [name] > Auswertung** (named in the language of the ETA terminal, e.g. *Analytics* for English).
- The **Analytics** tab of the [plant card](../plant-card.md) with the views *Energy signature*, *Costs*, *Consumption*, *Boiler* and *Deliveries*. Every view has a **?** with an explanation.

## How it works

The analytics read nothing extra from the ETA unit. They work on the values Home Assistant already has: the current states and the **long-term statistics** of the selected entities. Light work runs every 5 minutes; the expensive part (energy signature, delivery search, boiler statistics of a bit more than a year) runs once a day, after midnight or after a restart.

## Requirements

Long-term statistics only exist for **selected** entities, and only **from the moment they were selected**. So the analytics need:

1. **The right values selected.** The *Recommended* preset includes all of them. If some are missing, the repair **Select recommended values** (Settings → Repairs) adds them with one click; the analytics tab lists what is missing, too.
2. **Some history.** Until there is enough, the tab says *The analytics are collecting data* and shows when a result is expected.

| Result | Needs |
| --- | --- |
| Consumption per day and month | one complete day |
| Energy signature | 21 days, 14 of them heating days, and a fit of at least 50 % |
| Forecast with the signature | the energy signature |
| Comparison with last year | a year of history |
| Boiler insights | full-load hours (others: flue gas, residual oxygen, ignitions, auxiliary power) |
| Costs | a fuel counter in kg and the store level, plus delivery prices |

## Sources

The analytics use the best source the plant offers:

| Source | Address | Unit | Used for |
| --- | --- | --- | --- |
| Total pellet consumption | `0/0/12016` | kg | everything, incl. store forecast and costs |
| Heat meter | `14877/0/2273` | kWh | energy signature, consumption |
| Consumption since the ash box was emptied (wood chips) | `0/0/12013` | kg | energy signature, consumption, costs |
| Full-load hours × nominal power | `0/0/12153` × `0/0/12026` | kWh (estimated) | energy signature, consumption, boiler insights |
| Outside temperature | system block | °C | energy signature (the candidate with the longest history wins) |
| Store level | `0/0/12015` (store) | kg | deliveries, costs, store forecast |

Every ETA boiler counts full-load hours, so every plant gets at least an energy signature of the estimated heat.

## Sensors

| Sensor | Unit | Notes |
| --- | --- | --- |
| Ash box fill level, full in, full on | %, d, date | from the ash box counter and its limit |
| Pellet consumption today, yesterday, per day (14-day average) | kg | |
| Pellet store lasts, empty on | d, date | see [Forecasts](forecasts.md) |
| Forecast method | | energy signature, last year (seasonal) or 14-day average |
| Heating limit, slope, base consumption, coefficient of determination | °C, kg/°C or kWh/°C, kg/d or kWh/d | see [Energy signature](energy-signature.md) |
| Deviation from the energy signature (last month) | % | |
| Heating costs this month and year, average fuel price, stock value, last delivery | currency, date | see [Deliveries and costs](deliveries-costs.md) |
| Consumption this month | kg or rm | |
| Ignitions today, yesterday, per day; full-load hours per ignition | | see [Boiler](boiler.md) |
| Boiler utilisation, flue gas temperature and residual oxygen while firing | %, °C, % | 30-day averages |
| Pellet energy total | kWh | for the [energy dashboard](../energy-dashboard.md) |
| Wood consumption this heating season | rm | log wood only, see [Wood](wood.md) |

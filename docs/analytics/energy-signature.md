# Energy signature

The energy signature describes how much fuel (or heat) your plant uses per day depending on the outside temperature. It is learned from your own data, so it reflects your building, your heating curve and your habits.

<figure markdown>
  ![Energy signature: consumption per day over the daily mean outside temperature, with heating limit, slope and base consumption](../assets/energy-signature.svg){ width="560" }
  <figcaption>Sketch of the model: every dot is a day; the curve is the energy signature.</figcaption>
</figure>

## Model

The signature is a **change-point model**. Above the heating limit only the base consumption remains; below it the consumption rises linearly with every degree it is colder:

$$
E(T) = E_0 + s \cdot \max(0,\ T_H - T)
$$

| Symbol | Name | Meaning |
| --- | --- | --- |
| $T$ | outside temperature | daily mean of the outside temperature |
| $E(T)$ | consumption per day | fuel (kg) or heat (kWh) per day |
| $T_H$ | **heating limit** | daily mean above which no temperature-dependent consumption occurs |
| $s$ | **slope** | extra consumption per day for each °C the daily mean is below the heating limit; proportional to the specific heat loss of the building (transmission and ventilation) |
| $E_0$ | **base consumption** | consumption above the heating limit: hot water and storage, distribution and standby losses |

## How it is learned

Once a day, from the daily values of the last 12 months:

1. **Daily values.** Consumption per day is the difference of the counter at the end of two days; the outside temperature is the daily mean of its statistics.
2. **Weights.** Recent days count more: a day's weight halves every **90 days**, so the curve follows changes such as insulation or rooms no longer heated.
3. **Change point.** For every candidate heating limit from **8 °C to 22 °C** in steps of **0.5 °C**, a weighted least-squares line is fitted to $\max(0, T_H - T)$. The candidate with the smallest weighted error wins.
4. **Outliers.** Days that deviate by more than three robust standard deviations ($3 \times 1.4826 \times$ the median absolute residual), such as holidays, a switched-off boiler or counter jumps, are dropped once and the fit is repeated.
5. **Checks.** The signature is used only with at least **21 days**, at least **14 heating days** (below the heating limit), a positive slope and a coefficient of determination of at least **50 %**.

Nothing is stored: the curve is computed fresh from the statistics every day, so corrections of the history take effect the next day.

## Coefficient of determination R²

$$
R^2 = 1 - \frac{\sum w_i\,(y_i - E(T_i))^2}{\sum w_i\,(y_i - \bar{y})^2}
$$

The share of the (weighted) variance of the daily consumption that the curve explains. From about 80 % the curve describes the plant very well; below 50 % it is not used. Typical causes of a low value:

- solar thermal with heating support
- a second heat source that heats irregularly (wood stove, heat pump)
- strongly varying hot water demand
- a poorly placed outside sensor (sunlight, heat from the house wall)
- structural or control changes within the last 12 months

Deviations of single days come from influences the model does not represent: solar and internal gains, wind, hot water and buffer charging across midnight.

## Estimated heat

Without a fuel counter and without a heat meter, the heat is computed from the **full-load hours × nominal power**. Full-load hours are the boiler's operating time converted to nominal power: one full-load hour equals one hour at nominal power, two hours at half power count as one as well. Efficiency and actual heat output are not included, so absolute values may deviate by several tens of percent. Heating limit, course and comparisons between months remain meaningful.

## In the card

![Analytics: energy signature view](../images/analytics-signature.png)


The view **Energy signature** shows the daily values of the last year (the last 30 days highlighted), the curve, the heating limit, slope, base consumption and R², and the [store forecast](forecasts.md).

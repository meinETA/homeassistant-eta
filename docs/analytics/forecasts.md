# Forecasts

The analytics forecast when the **pellet store** is empty and when the **ash box** is full.

## With the energy signature

When an [energy signature](energy-signature.md) exists, every coming day uses the consumption the signature gives for the **expected outside temperature** of that day:

1. the temperature of the same day last year;
2. if not recorded, the mean of that calendar month over all recorded days;
3. otherwise the mean of the last 14 days.

The remaining stock is used up day by day until it reaches zero.

### Range

The card also shows a range ("with approx. 90 % between …"). Daily deviations from the curve partly cancel out over many days, so the range grows with the square root of the days; on top comes the error of the model itself:

$$
r = 0.1 + 1.64 \cdot \frac{\sigma \sqrt{n}}{S}
$$

with $\sigma$ the weighted standard deviation of the daily values around the curve, $n$ the forecast days and $S$ the remaining stock; $r$ is capped at 50 %. The forecast is repeated with the consumption scaled by $1 \pm r$.

## Fallbacks

| Method | Used when |
| --- | --- |
| Energy signature | a signature exists |
| Last year (seasonal) | no signature, but at least 300 days of history: every coming day uses last year's consumption of the same day, scaled by how the last 14 days compare to the same 14 days last year |
| 14-day average | otherwise |

The sensor **Forecast method** shows which one is used.

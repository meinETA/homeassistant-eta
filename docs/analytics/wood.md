# Wood chips and log wood

## Wood chips

Wood chip boilers have no total fuel counter. The analytics use the **consumption since the ash box was emptied** (kg): when the ash box is emptied, the counter starts again from zero and the day counts what was counted since. This gives daily consumption, an energy signature in kg, the ash box forecast, deliveries and costs (wood chips can be entered in srm).

## Log wood

Log wood boilers have no fuel counter either. The heat comes from a heat meter or from the full-load hours × nominal power, and is converted to **stacked cubic metres (rm)**:

$$
\text{rm} = \frac{\text{heat (kWh)}}{\text{kWh per rm} \times 0.9}
$$

| Wood type (select entity) | kWh per rm |
| --- | --- |
| Hardwood (beech, oak) | 1,900 |
| Softwood (spruce, pine) | 1,400 |
| Mixed (default) | 1,650 |

The values are for air-dry wood (about 20 % water); 0.9 is the share of it the boiler turns into heat. Wood purchases and costs are counted per rm, and **Wood consumption this heating season** sums up from 1 July.

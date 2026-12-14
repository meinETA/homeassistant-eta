# Deliveries and costs

## Deliveries

Deliveries are **detected from the store level**: its hourly maximum is searched for rises. Rises within 24 hours are merged (a delivery set in steps), and a delivery counts from **150 kg** or **5 % of the store size**, whichever is larger. The whole history is searched on the first run, then the last days once a day.

Each new delivery raises a repair **Pellet delivery on …: enter price** (Settings → Repairs): enter the total price, correct the amount if needed, or untick *This was a delivery*.

In the card, the view **Deliveries** lists all deliveries:

- **Add** deliveries, above all the last one before the history starts: then the initial stock is valued at its purchase price as well.
- **Edit** day, amount and price; wood chips can be entered in **srm** (with the kg per srm of your fuel), log wood in **rm**.
- **Delete** a delivery; a detected one is remembered as ignored and not detected again.
- **Search history** looks for deliveries again and restores ignored ones.

![Analytics: deliveries view](../images/analytics-deliveries.png)

## Costs

Costs follow the **FIFO principle** (first in, first out): the daily consumption is always assigned to the oldest delivery not yet used up. If older, cheaper fuel is still in the store after a new delivery, it counts first.

!!! example
    The store holds 1,000 kg from a delivery at 300 €/t; 4,000 kg at 400 €/t are added. The next 1,000 kg burnt cost 300 €/t, only then 400 €/t.

- **Stock value:** the rest of each delivery times its price.
- **Average price:** quantity-weighted mean of all deliveries with a price.
- **Partly estimated:** fuel without a known price (the initial stock before the history starts, or deliveries without a price) is valued at the nearest known price in time. With the missing prices the valuation is exact.

The view **Costs** shows the costs per month with last year, average price, all deliveries, last delivery and stock value.

![Analytics: costs view](../images/analytics-costs.png)

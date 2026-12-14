# Hackgut und Stückholz

## Hackgut

Hackgutkessel haben keinen Gesamtzähler für den Brennstoff. Die Auswertung nutzt den **Verbrauch seit Aschebox leeren** (kg): Wird die Aschebox geleert, beginnt der Zähler wieder bei null; für diesen Tag zählt dann der Stand seit dem Leeren. Daraus ergeben sich Tagesverbrauch, eine Energiesignatur in kg, die Aschebox-Prognose, Lieferungen und Kosten (Hackgut lässt sich in srm eingeben).

## Stückholz

Auch Stückholzkessel haben keinen Brennstoffzähler. Die Wärme kommt aus einem Wärmemengenzähler oder aus Volllaststunden × Nennleistung und wird in **Raummeter (rm)** umgerechnet:

$$
\text{rm} = \frac{\text{Wärme (kWh)}}{\text{kWh je rm} \times 0{,}9}
$$

| Holzart (Auswahl-Entität) | kWh je rm |
| --- | --- |
| Hartholz (Buche, Eiche) | 1.900 |
| Weichholz (Fichte, Kiefer) | 1.400 |
| Gemischt (Standard) | 1.650 |

Die Werte gelten für lufttrockenes Holz (etwa 20 % Wassergehalt); 0,9 ist der Anteil, den der Kessel davon in Wärme umsetzt. Holzkäufe und Kosten werden je rm gerechnet, und **Holzverbrauch diese Heizsaison** summiert ab 1. Juli.

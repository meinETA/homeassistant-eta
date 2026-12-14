# Kessel

Die Ansicht **Kessel** zeigt, wie der Kessel arbeitet: links den Verlauf über die letzten zwölf Monate (Vorjahr gestrichelt), rechts die aktuellen Werte als Kacheln.

![Auswertung: Ansicht Kessel](../images/analytics-boiler.png)

## Auslastung

Volllaststunden je Stunde des Zeitraums, also die mittlere Leistung bezogen auf die Nennleistung. Bleibt sie auch im Winter dauerhaft niedrig, ist der Kessel für den Wärmebedarf groß ausgelegt; lange Brennphasen über ausreichend Puffervolumen gleichen das aus.

## Abgastemperatur und Restsauerstoff

Mittelwerte nur über Stunden mit Brennerbetrieb, **gewichtet mit dem Volllastanteil** der Stunde; Stillstand zählt nicht. Eine Stunde gilt ab 6 Minuten Volllast-Äquivalent als Betrieb.

- Liegt die Abgastemperatur bei vergleichbarer Auslastung höher als im Vorjahr, gibt der Wärmetauscher durch Belag weniger Wärme ab; eine Reinigung senkt Abgastemperatur und Abgasverlust. Die Kachel zeigt den Unterschied zum gleichen Zeitraum im Vorjahr.
- Der Restsauerstoff zeigt den Luftüberschuss der Verbrennung; die Lambdasonde regelt ihn lastabhängig.

## Zündungen

Grundlage ist der Zündungszähler des Kessels (`0/0/12018`): Zündungen pro Tag und **Volllaststunden je Zündung**, die mittlere auf Nennleistung umgerechnete Betriebsdauer pro Brennphase.

- Jede Zündung bringt Anfahrverluste und erhöhte Emissionen in der Startphase.
- Wenige Zündungen mit langen Brennphasen sprechen für eine passend eingestellte Leistung und ausreichend Puffervolumen.
- Viele kurze Brennphasen (Takten) deuten auf zu hohe Leistung, zu kleine Schaltdifferenzen oder zu wenig Pufferkapazität.

## Wartung und Reinigung

**Volllaststunden gesamt** (auch in Tagen à 24 Stunden), **seit Wartung** und **seit Reinigung**: die Zähler des Kessels seit dem letzten Zurücksetzen. Ein Datum erscheint, wenn das Zurücksetzen in der Historie liegt.

## Hilfsstrom

Elektrische Energie des Kessels (Gebläse, Austragung, Zündung und Regelung) je Monat und für die letzten 30 Tage, sofern der Kessel sie misst.

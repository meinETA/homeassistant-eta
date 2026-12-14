# Lieferungen und Kosten

## Lieferungen

Lieferungen werden **am Lagervorrat erkannt**: Dazu wird sein stündlicher Höchstwert nach Anstiegen durchsucht. Anstiege innerhalb von 24 Stunden werden zusammengefasst (eine Lieferung in mehreren Schritten); als Lieferung zählt ein Anstieg ab **150 kg** bzw. **5 % der Lagergröße**, je nachdem, was größer ist. Beim ersten Lauf wird die ganze Historie durchsucht, danach einmal am Tag die letzten Tage.

Jede neue Lieferung erzeugt eine Reparatur **Pelletslieferung am …: Preis eintragen** (Einstellungen → Reparaturen): Gesamtpreis eintragen, bei Bedarf die Menge korrigieren oder den Haken *Das war eine Lieferung* entfernen.

In der Karte listet die Ansicht **Lieferungen** alle Lieferungen:

- **Hinzufügen**, vor allem die letzte vor Beginn der Historie: Damit wird auch der Anfangsbestand mit seinem Einkaufspreis bewertet.
- **Ändern** von Tag, Menge und Preis; Hackgut lässt sich in **srm** eingeben (mit den kg je srm deines Brennstoffs), Stückholz in **rm**.
- **Löschen**; eine erkannte Lieferung wird als ignoriert gemerkt und nicht erneut erkannt.
- **In der Historie suchen** sucht erneut nach Lieferungen und stellt ignorierte wieder her.

![Analytics: deliveries view](../images/analytics-deliveries.png)

## Kosten

Die Kosten werden nach dem **FIFO-Prinzip** (first in, first out) bewertet: Der Tagesverbrauch wird immer der ältesten noch nicht aufgebrauchten Lieferung zugeordnet. Liegt nach einer neuen Lieferung noch älterer, günstigerer Brennstoff im Lager, zählt zuerst dieser.

!!! example "Beispiel"
    Im Lager liegen noch 1.000 kg aus einer Lieferung zu 300 €/t; 4.000 kg zu 400 €/t kommen dazu. Die nächsten 1.000 kg kosten 300 €/t, erst danach 400 €/t.

- **Lagerwert:** die Restmenge jeder Lieferung mal ihr Preis.
- **Durchschnittspreis:** mengengewichtetes Mittel aller Lieferungen mit Preis.
- **Teilweise geschätzt:** Brennstoff ohne bekannten Preis (der Anfangsbestand vor Beginn der Historie oder Lieferungen ohne Preis) wird mit dem zeitlich nächsten bekannten Preis bewertet. Sind die fehlenden Preise eingetragen, ist die Bewertung exakt.

Die Ansicht **Kosten** zeigt die Kosten je Monat mit Vorjahresvergleich sowie Durchschnittspreis, Summe aller Lieferungen, letzte Lieferung und Lagerwert.

![Analytics: costs view](../images/analytics-costs.png)

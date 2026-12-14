# Auswertung

Die Auswertung berechnet Werte, die das ETA-Gerät selbst nicht liefert: eine Energiesignatur deines Gebäudes, Prognosen für Lager und Aschebox, die Kosten des tatsächlich verheizten Brennstoffs, den Verbrauch pro Tag und Monat und Kennzahlen zum Betrieb des Kessels.

Sie erscheint an zwei Stellen:

- **Sensoren** im eigenen Gerät **ETA > [Name] > Auswertung** (benannt in der Sprache des ETA-Terminals, auf Englisch *Analytics*).
- Der Reiter **Auswertung** der [Anlagenkarte](../plant-card.md) mit den Ansichten *Energiesignatur*, *Kosten*, *Verbrauch*, *Kessel* und *Lieferungen*. Jede Ansicht hat ein **?** mit einer Erklärung.

## Funktionsweise

Die Auswertung liest nichts zusätzlich vom ETA-Gerät. Sie arbeitet mit den Werten, die Home Assistant schon hat: den aktuellen Zuständen und der **Langzeitstatistik** der ausgewählten Entitäten. Leichte Berechnungen laufen alle 5 Minuten; der aufwendige Teil (Energiesignatur, Suche nach Lieferungen, Kesselstatistik von gut einem Jahr) einmal am Tag, nach Mitternacht oder nach einem Neustart.

## Voraussetzungen

Langzeitstatistik gibt es nur für **ausgewählte** Entitäten und erst **ab dem Zeitpunkt ihrer Auswahl**. Die Auswertung braucht daher:

1. **Die passenden Werte ausgewählt.** Die Vorauswahl *Empfohlen* enthält alle. Fehlen welche, fügt die Reparatur **Empfohlene Werte auswählen** (Einstellungen → Reparaturen) sie mit einem Klick hinzu; der Reiter Auswertung listet die fehlenden ebenfalls auf.
2. **Etwas Historie.** Solange sie nicht reicht, zeigt der Reiter *Die Auswertung sammelt Daten* und wann ein Ergebnis zu erwarten ist.

| Ergebnis | Braucht |
| --- | --- |
| Verbrauch pro Tag und Monat | einen vollständigen Tag |
| Energiesignatur | 21 Tage, davon 14 Heiztage, und ein Bestimmtheitsmaß von mindestens 50 % |
| Prognose mit der Energiesignatur | die Energiesignatur |
| Vergleich mit dem Vorjahr | ein Jahr Historie |
| Kesselwerte | Volllaststunden (dazu: Abgas, Restsauerstoff, Zündungen, Hilfsstrom) |
| Kosten | einen Brennstoffzähler in kg und den Lagervorrat, dazu die Preise der Lieferungen |

## Quellen

Die Auswertung nutzt die beste Quelle, die die Anlage bietet:

| Quelle | Adresse | Einheit | Wofür |
| --- | --- | --- | --- |
| Pelletsverbrauch gesamt | `0/0/12016` | kg | alles, inkl. Lagerprognose und Kosten |
| Wärmemengenzähler | `14877/0/2273` | kWh | Energiesignatur, Verbrauch |
| Verbrauch seit Aschebox leeren (Hackgut) | `0/0/12013` | kg | Energiesignatur, Verbrauch, Kosten |
| Volllaststunden × Nennleistung | `0/0/12153` × `0/0/12026` | kWh (geschätzt) | Energiesignatur, Verbrauch, Kesselwerte |
| Außentemperatur | Systemblock | °C | Energiesignatur (die mit der längsten Historie gewinnt) |
| Lagervorrat | `0/0/12015` (Lager) | kg | Lieferungen, Kosten, Lagerprognose |

Jeder ETA-Kessel zählt Volllaststunden, daher bekommt jede Anlage zumindest eine Energiesignatur auf Basis der geschätzten Wärme.

## Sensoren

| Sensor | Einheit | Hinweis |
| --- | --- | --- |
| Aschebox Füllstand, voll in, voll am | %, d, Datum | aus dem Aschebox-Zähler und seiner Grenze |
| Pelletsverbrauch heute, gestern, pro Tag (Ø 14 Tage) | kg | |
| Pelletslager reicht noch, leer am | d, Datum | siehe [Prognosen](forecasts.md) |
| Prognose-Methode | | Energiesignatur, Vorjahr (saisonal) oder Ø 14 Tage |
| Heizgrenze, Steigung, Grundverbrauch, Bestimmtheitsmaß | °C, kg/°C bzw. kWh/°C, kg/d bzw. kWh/d | siehe [Energiesignatur](energy-signature.md) |
| Abweichung von der Energiesignatur (Vormonat) | % | |
| Heizkosten diesen Monat und dieses Jahr, Durchschnittspreis, Lagerwert, letzte Lieferung | Währung, Datum | siehe [Lieferungen und Kosten](deliveries-costs.md) |
| Verbrauch diesen Monat | kg bzw. rm | |
| Zündungen heute, gestern, pro Tag; Volllaststunden je Zündung | | siehe [Kessel](boiler.md) |
| Kesselauslastung, Abgastemperatur und Restsauerstoff im Betrieb | %, °C, % | Ø 30 Tage |
| Pelletsenergie gesamt | kWh | für das [Energie-Dashboard](../energy-dashboard.md) |
| Holzverbrauch diese Heizsaison | rm | nur Stückholz, siehe [Hackgut und Stückholz](wood.md) |

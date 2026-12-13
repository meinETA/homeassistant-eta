# Verbrauch

Die Ansicht **Verbrauch** lässt sich zwischen **Monate** und **Tage** umschalten.

![Auswertung: Verbrauch je Monat](../images/analytics-consumption.png)

## Monate

Der Verbrauch von zwölf Monaten (kg, bzw. kWh bei Wärme), mit dem Vorjahr als Linie und dem **Sollwert laut Energiesignatur** als Markierung. Die Pfeile blättern um zwölf Monate zurück (so weit die Historie reicht).

Daneben vergleicht die Liste **Abweichung von der Energiesignatur** jeden vollständigen Monat mit dem Sollverbrauch, berechnet aus der Kurve und dem Tagesmittel der Außentemperatur jedes einzelnen Tages:

- **darüber:** mehr verbraucht, als die Witterung erklärt, z. B. durch höhere Raumtemperaturen, mehr Warmwasser, eine geänderte Heizkurve oder einen Defekt;
- **darunter:** weniger, z. B. durch solare Gewinne, Abwesenheit oder einen zweiten Wärmeerzeuger;
- bis **±5 %** gilt das als *wie erwartet*.

## Tage

Zeigt einen Kalendermonat mit einem Balken pro Tag; die Pfeile blättern monatsweise durch die Historie.

- **Gelbe Linie:** gleitender Mittelwert der letzten 7 Tage. Im Sommer heizt ein Kessel oft nur alle zwei bis drei Tage (Warmwasserladung über den Puffer), einzelne Tage springen daher zwischen null und mehreren Kilogramm; der Mittelwert glättet das.
- **Orange Linie:** der Sollwert laut Energiesignatur, ebenfalls als 7-Tage-Mittel. Liegt Gelb über Orange, wurde mehr verbraucht, als die Außentemperatur erklärt.
- **Grauer Strich bei 0:** ein Tag ohne Brennerbetrieb.
- **Brennertage:** Tage mit Verbrauch im Monat, mit dem Mittel je Brennertag.

Der Tooltip eines Tages zeigt das Tagesmittel der Außentemperatur, den Sollwert und die Zündungen.

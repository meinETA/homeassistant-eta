# Energiesignatur

Die Energiesignatur beschreibt, wie viel Brennstoff (oder Wärme) deine Anlage pro Tag abhängig von der Außentemperatur braucht. Sie wird aus deinen eigenen Daten gelernt und bildet so dein Gebäude, deine Heizkurve und deine Gewohnheiten ab.

<figure markdown>
  ![Energiesignatur: Verbrauch pro Tag über dem Tagesmittel der Außentemperatur, mit Heizgrenze, Steigung und Grundverbrauch](../assets/energy-signature.svg){ width="560" }
  <figcaption>Skizze des Modells: jeder Punkt ist ein Tag, die Kurve ist die Energiesignatur.</figcaption>
</figure>

## Modell

Die Energiesignatur ist ein **Knickpunktmodell**. Oberhalb der Heizgrenze bleibt nur der Grundverbrauch; darunter steigt der Verbrauch mit jedem Grad, um das es kälter ist, linear an:

$$
E(T) = E_0 + s \cdot \max(0,\ T_H - T)
$$

| Symbol | Name | Bedeutung |
| --- | --- | --- |
| $T$ | Außentemperatur | Tagesmittel der Außentemperatur |
| $E(T)$ | Verbrauch pro Tag | Brennstoff (kg) oder Wärme (kWh) pro Tag |
| $T_H$ | **Heizgrenze** | Tagesmittel, ab dem kein temperaturabhängiger Verbrauch mehr auftritt |
| $s$ | **Steigung** | Mehrverbrauch pro Tag je °C, um den das Tagesmittel unter der Heizgrenze liegt; proportional zum spezifischen Wärmeverlust des Gebäudes (Transmission und Lüftung) |
| $E_0$ | **Grundverbrauch** | Verbrauch oberhalb der Heizgrenze: Warmwasser sowie Speicher-, Leitungs- und Bereitschaftsverluste |

## So wird sie gelernt

Einmal am Tag, aus den Tageswerten der letzten 12 Monate:

1. **Tageswerte.** Der Verbrauch pro Tag ist die Differenz der Zählerstände am Ende zweier Tage; die Außentemperatur ist das Tagesmittel ihrer Statistik.
2. **Gewichtung.** Neuere Tage zählen mehr: Das Gewicht eines Tages halbiert sich alle **90 Tage**. So folgt die Kurve Änderungen wie einer Dämmung oder Räumen, die nicht mehr beheizt werden.
3. **Knickpunkt.** Für jede mögliche Heizgrenze von **8 °C bis 22 °C** in Schritten von **0,5 °C** wird eine gewichtete Ausgleichsgerade über $\max(0, T_H - T)$ gelegt. Die Heizgrenze mit dem kleinsten gewichteten Fehler gewinnt.
4. **Ausreißer.** Tage, die um mehr als drei robuste Standardabweichungen abweichen ($3 \times 1{,}4826 \times$ Median der absoluten Abweichungen), etwa Urlaub, ein abgeschalteter Kessel oder Zählersprünge, werden einmal entfernt und die Berechnung wiederholt.
5. **Prüfung.** Verwendet wird die Energiesignatur nur mit mindestens **21 Tagen**, mindestens **14 Heiztagen** (unter der Heizgrenze), positiver Steigung und einem Bestimmtheitsmaß von mindestens **50 %**.

Gespeichert wird nichts: Die Kurve wird jeden Tag neu aus der Statistik berechnet, Korrekturen der Historie wirken also am nächsten Tag.

## Bestimmtheitsmaß R²

$$
R^2 = 1 - \frac{\sum w_i\,(y_i - E(T_i))^2}{\sum w_i\,(y_i - \bar{y})^2}
$$

Der Anteil der (gewichteten) Varianz der Tagesverbräuche, den die Kurve erklärt. Ab etwa 80 % beschreibt die Kurve die Anlage sehr gut; unter 50 % wird sie nicht verwendet. Typische Ursachen für einen niedrigen Wert:

- Solaranlage mit Heizungsunterstützung
- ein zweiter Wärmeerzeuger, der unregelmäßig mitheizt (Kaminofen, Wärmepumpe)
- stark schwankender Warmwasserbedarf
- ein ungünstig platzierter Außenfühler (Sonneneinstrahlung, Wärmeabgabe der Hauswand)
- bauliche oder regelungstechnische Änderungen in den letzten 12 Monaten

Abweichungen einzelner Tage entstehen durch Einflüsse, die das Modell nicht abbildet: solare und innere Wärmegewinne, Wind, Warmwasser und Pufferladungen über den Tageswechsel.

## Geschätzte Wärme

Ohne Brennstoffzähler und ohne Wärmemengenzähler wird die Wärme aus **Volllaststunden × Nennleistung** berechnet. Volllaststunden sind die auf Nennleistung umgerechnete Betriebszeit des Kessels: Eine Volllaststunde entspricht einer Stunde mit Nennleistung, zwei Stunden mit halber Leistung zählen ebenfalls als eine. Wirkungsgrad und tatsächliche Wärmeabgabe gehen nicht ein, die Absolutwerte können daher um mehrere zehn Prozent abweichen. Heizgrenze, Verlauf und der Vergleich zwischen Monaten bleiben aussagekräftig.

## In der Karte

![Auswertung: Ansicht Energiesignatur](../images/analytics-signature.png)


Die Ansicht **Energiesignatur** zeigt die Tageswerte des letzten Jahres (die letzten 30 Tage hervorgehoben), die Kurve, Heizgrenze, Steigung, Grundverbrauch und R² sowie die [Lagerprognose](forecasts.md).

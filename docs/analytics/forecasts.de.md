# Prognosen

Die Auswertung sagt voraus, wann das **Pelletslager** leer und die **Aschebox** voll ist.

## Mit der Energiesignatur

Gibt es eine [Energiesignatur](energy-signature.md), verwendet jeder kommende Tag den Verbrauch, den die Energiesignatur für die **erwartete Außentemperatur** dieses Tages ergibt:

1. die Temperatur desselben Tages im Vorjahr;
2. fehlt sie, das Mittel dieses Kalendermonats über alle aufgezeichneten Tage;
3. sonst das Mittel der letzten 14 Tage.

Der Restbestand wird Tag für Tag aufgebraucht, bis er null erreicht.

### Bandbreite

Die Karte zeigt auch eine Bandbreite („mit ca. 90 % zwischen …“). Die Abweichungen einzelner Tage von der Kurve gleichen sich über viele Tage teilweise aus, daher wächst die Bandbreite mit der Wurzel der Tage; dazu kommt der Fehler des Modells selbst:

$$
r = 0{,}1 + 1{,}64 \cdot \frac{\sigma \sqrt{n}}{S}
$$

mit $\sigma$ der gewichteten Standardabweichung der Tageswerte um die Kurve, $n$ den Prognosetagen und $S$ dem Restbestand; $r$ ist auf 50 % begrenzt. Die Prognose wird mit dem Verbrauch mal $1 \pm r$ wiederholt.

## Rückfallebenen

| Methode | Wann |
| --- | --- |
| Energiesignatur | eine Energiesignatur ist vorhanden |
| Vorjahr (saisonal) | keine Energiesignatur, aber mindestens 300 Tage Historie: Jeder kommende Tag verwendet den Verbrauch desselben Tages im Vorjahr, skaliert danach, wie die letzten 14 Tage zu denselben 14 Tagen im Vorjahr stehen |
| Ø 14 Tage | sonst |

Der Sensor **Prognose-Methode** zeigt, welche verwendet wird.

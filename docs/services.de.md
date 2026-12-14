# Dienste

!!! note "Hinweis"
    Diese Dienste funktionieren nur, wenn der **Nur-Lese-Modus** ausgeschaltet ist; andernfalls melden sie einen Fehler.

## Wert setzen

Schreibt einen Rohwert auf einen ETA-Endpunkt.

!!! warning "Warnung"
    Dieser Dienst arbeitet auf sehr niedriger Ebene und berücksichtigt weder den `scale_factor` noch andere Attribute des Endpunkts. Der Rohwert muss selbst berechnet werden.
    Z. B.: Hat ein Endpunkt den `scale_factor` 10 und soll der Wert 55 gesetzt werden, muss 550 geschrieben werden.

## Skalierten Wert setzen

Setzt den Wert einer schreibbaren Entität. Im Gegensatz zu `Wert setzen` arbeitet dieser Dienst mit den schreibbaren Entitäten statt mit den Endpunkt-URIs und berücksichtigt automatisch die Attribute `scale_factor` und `dec_places`, bevor der Wert an das ETA-Gerät gesendet wird.

Das optionale Feld `Dezimalstellen erzwingen` ignoriert das Attribut `dec_places` und schreibt den Wert so, wie er eingegeben wurde. Sinnvoll, wenn die ETA-API ein falsches `dec_places` liefert, z. B. wenn sie meldet, dass ein Endpunkt nur ganze Zahlen unterstützt, obwohl er auch Dezimalzahlen annimmt.

## Aktualisiere eine Zeitspanne

Setzt die Start- und Endzeiten von Zeitfenster-Endpunkten. Der Dienst steht erst zur Verfügung, wenn mindestens eine Zeitfenster-Entität als schreibbar ausgewählt ist.

## Aktualisiere eine Zeitspanne und die Zieltemperatur

Funktioniert wie [`Aktualisiere eine Zeitspanne`](#aktualisiere-eine-zeitspanne), hat aber zusätzlich ein Feld für die Zieltemperatur im Zeitfenster (z. B. die Zieltemperatur für Warmwasser-Zeitfenster).

Auch dieser Dienst steht erst zur Verfügung, wenn mindestens eine der jeweiligen Entitäten als schreibbar ausgewählt ist.

## Einen Dienst testen

1. Home Assistant öffnen.
1. `Einstellungen → Werkzeuge → Aktionen` öffnen.
1. Die Aktion `ETA Heating: Wert setzen` auswählen.
1. Die Endpunkt-URI eingeben (z. B. `/40/10021/0/0/12080`, das sollte der Ein/Aus-Schalter der ETA-Anlage sein).
1. Den Wert eingeben, der geschrieben werden soll (z. B. `1803`, um die Anlage einzuschalten).
1. Manche Endpunkte, z. B. die Heizzeiten, benötigen zusätzlich Start- und Endzeiten.
    - Dafür die jeweiligen Zeitspannen-Dienste verwenden.

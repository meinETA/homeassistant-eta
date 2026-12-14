# Dienste

!!! note
    Diese Dienste funktionieren nur wenn der **Nur lesen** Modus ausgeschaltet ist, andernfalls werfen sie einen Fehler!

## `Set Value` Dienst

Dieser Dienst kann verwendet werden, um manuell Werte auf das Gerät schreiben zu können.

!!! warning
    Dieser Dienst arbeitet auf einer sehr niedrigen Ebene und achtet nicht auf den `scale_factor` oder andere Attribute der Endpunkte! Du musst die korrekten Rohwerte selbst berechnen!
    Z.B. Falls ein Endpunkt den `scale_factor` 10 hat und du den Wert 55 schreiben willst, musst du den Wert 550 an das Gerät senden.

## `Set Scaled Value` Dienst

Dieser Dienst kann verwendet werden um schreibbare Sensoren zu ändern. Im Gegensatz zum `Set Value` Dienst, arbeitet dieser Dienst mit Entitäten, und nicht der eigentlichen Endpunkt-URL.
Außerdem berücksichtigt er automstisch die `scale_factor` und `dec_places` Attribute bevor der Wert ans ETA Gerät gesendet wird.

Der Dienst hat ein optinales boolsches Argument, `Force decimals`, welches gesetzt werden kann, um das `dec_places` Attribute zu ignorieren und den eigentlichen Wert an das Gert zu senden.
Benutze den Dienst falls die ETA API ein falsches `dec_places` Attribut liefert, z.B. falls die APi sagt, dass ein Endpunkt nur ganze Zahlen unterstützt, obwohl er in Wirklichkeit auch Dezimalzahlen versteht.

## `Update Timeslot` Dienst

Dieser Dienst kann verwendet werden, um die Start- und Endzeiten von Zeitfenster Endpunkten zu setzen. Um diesen Dienst zu aktivieren muss mindestens eine jeweilige schreibbare Entität aktiviert werden!

## `Update Timeslot and its Temperature` Dienst

Dieser Dienst funkioniert wie der [Update Timeslot Dienst](#update-timeslot-dienst) aber er hat ein extra Feld um die Zieltemperatur im Zeitfenster setzen zu können (z.B. Zieltemperatur für Heißwasser Zeitfenster).

Auch dieser Dienst wird nur aktiviert wenn mindestens einer der jeweiligen schreibbaren Entitäten zu Home Assistant hinzugefügt ist.

## Einen Dienst testen

1. Öffne Home Assistant
1. Gehe zu `Einstellungen` -> `Werkzeuge` -> `Aktionen`
1. Wähle den `Eta Sensors: Set value` Dienst
1. Gib den numerischen Teil der Endpunkt URI ein (z.B. `/40/10021/0/0/12080`, welche den Ein/Aus Schalter der ETA Anlage representieren sollte)
1. Gib den Wert ein, den du schreiben willst (z.B. `1803` um die Anlage einzuschalten)
1. Einige Endpunkte, wie zum Beispiel die Heuzzeiten, benötigen zusätzlich Start- und Endzeiten
    - Wähle die jeweiligen Dienste, um diese Endpunkte zu schreiben

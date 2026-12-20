# Entitäten-Editor

Der Entitäten-Editor zeigt den Menübaum des ETA-Terminals mit einer Suche, sodass du einzelne Werte oder ganze Gruppen anhaken kannst. Geöffnet wird er (nur für Administratoren) über die Listen-Schaltfläche neben dem Zahnrad der Anlagenkarte in der Seitenleiste, oder als eigener Eintrag in der Seitenleiste, wenn die Anlagenkarte ausgeschaltet ist. Beides wird unter `Konfigurieren` → **ETA in der Seitenleiste** eingestellt und ist standardmäßig an.

![Entitäten-Editor: Menübaum des Terminals mit Suche, Vorauswahl und Filtern](../images/entity-editor.png)

- **Empfohlen** wählt jeden Wert aus, den Anlagenkarte und Auswertung nutzen. Sind Werte daraus nicht ausgewählt, bietet die Reparatur **Empfohlene Werte auswählen** an, sie mit einem Klick hinzuzufügen (Einstellungen → Reparaturen). Abgelehnte Werte werden nicht erneut vorgeschlagen, neue nach einem Update schon.
- Ältere Werte im Baum werden beim Öffnen des Editors im Hintergrund aktualisiert.
- Erst ab der Auswahl zeichnet Home Assistant die Historie eines Werts auf; die [Auswertung](../analytics/index.md) baut darauf auf.
- Der **Nur-Lese-Modus** kann in der rechten oberen Ecke aktiviert werden. Wird er aktiviert, werden automatisch alle ausgewählten schreibbaren Werte entfernt und alle Schalter werden zu Binärsensoren.
- Wenn ein Wert mehrere Varianten hat, wie der `Vorlauf Max` im Bild, kann die gewünschte Variante auf der rechten Seite ausgewählt werden. Wird solch ein Wert über die Checkbox aktiviert, werden alle verfügbaren Varianten ausgewählt.

## Werte neu suchen

Ändern sich die Werte am ETA-Gerät (z. B. neue Hardware), das Terminal neu durchsuchen: unten im Entitäten-Editor **Neu suchen** drücken. Die Suche läuft im Hintergrund und dauert einige Minuten; die Fußleiste zeigt den Fortschritt, der Editor ist währenddessen gesperrt, kann aber geschlossen werden; die Suche läuft im Hintergrund weiter. Ist sie beendet, zeigt eine Benachrichtigung das Ergebnis. Danach lädt die Integration neu und der Editor zeigt das Ergebnis:

- Neue Werte erscheinen im Editor, sind aber nicht ausgewählt; die gewünschten können angehakt und gespeichert werden.
- Werte, die das Terminal nicht mehr anbietet, werden entfernt. Ihre Entitäten bleiben in Home Assistant als *nicht verfügbar*, bis du sie unter Einstellungen → Entitäten löschst.
- Werte, die das Terminal nur gerade nicht liefert (z. B. die angeforderte Leistung eines Puffers, der nicht lädt), bleiben erhalten und, falls ausgewählt, ausgewählt.
- Ein ausgewählter Wert, der in eine andere Kategorie gewandert ist (z. B. von Sensor zu Schalter), bleibt in der neuen Kategorie ausgewählt.

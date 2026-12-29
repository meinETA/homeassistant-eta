# Anlagenkarte

Die Integration bringt eine Dashboard-Karte mit, die die Anlage wie am ETA-Touch-Display zeigt: Lager, Kessel, Puffer, Heizkreise, Frischwassermodul und Pool mit Live-Werten und animierten Leitungen. Eine zusätzliche Installation ist nicht nötig; die Karte wird automatisch geladen.

![Anlagenkarte: Pelletskessel mit Lager, Puffer, Heizkreis und Frischwassermodul](images/plant-card-pellets.png)

- **Hinzufügen:** ein Dashboard bearbeiten, eine Karte hinzufügen und **ETA Plant** wählen. Eine Panel-Ansicht ergibt das beste Bild.
- **Seitenleiste:** alternativ die Karte als eigenen Eintrag in der Seitenleiste zeigen, ohne Dashboard: `Konfigurieren` → **ETA in der Seitenleiste** → *Anlagenkarte*. Standardmäßig an. Admins ändern dort Name, Sprache und Symbole über das Zahnrad und die Entitäten über die Listen-Schaltfläche.
- **Erkennung:** der Aufbau der Anlage wird aus den ausgewählten Werten erkannt. Fehlt ein Wert auf der Karte, den passenden Wert im [Entitäten-Editor](getting-started/entity-editor.md) auswählen oder die Reparatur **Empfohlene Werte auswählen** bestätigen.
- **Werte von Hand zuordnen:** fehlt ein Wert dann noch oder ist er falsch, in den Karteneinstellungen die richtige Entität je Wert wählen (aus einer Liste oder per eingefügter Entity-ID), Anlagenteile umbenennen, ausblenden oder hinzufügen. **Alles zurücksetzen** kehrt zur automatischen Erkennung zurück.
- **Live-Werte:** Werte der Karte werden alle 10 Sekunden gelesen (siehe [schnellere Aktualisierung](getting-started/options.md#schnellere-aktualisierung)).
- **Aschebox:** Füllstand als Balken über dem Kessel (orange ab 80 %, rot ab 100 %, wenn ETA zum Leeren auffordert) und im Reiter Bedienung mit dem voraussichtlichen Datum.
- **Saugsonden:** ein Pelletslager mit Umschalteinheit (3, 4 oder 8 Sonden) wird mit seinen Sonden gezeichnet, die aktive gelb und gesperrte rot, wie am ETAtouch. Dafür müssen die Werte *Umschalteinheit*, *Typ der Umschalteinheit* und *Position 1*, *Position 2*, … im Entitäten-Editor ausgewählt sein; sie gehören zu den empfohlenen Werten.
- **Heizstab:** ein elektrischer Heizstab im Puffer (z. B. für PV-Überschuss) lässt sich in den Karteneinstellungen als Anlagenteil **Heizstab** hinzufügen, auch mit Werten anderer Integrationen (Entity-ID einfügen). Er erscheint im Reiter Bedienung und leuchtet, solange seine Leistung über 0 W liegt.
- **Karteneinstellungen:** Anlage (wenn mehrere eingerichtet sind), Name, Sprache und ein Symbol je Anlagenteil (z. B. das genaue Kesselmodell).

## Reiter

- **Anlage:** die Anlage mit Live-Werten.
- **Bedienung:** Kessel und Heizkreise ein- oder ausschalten und Heizen, Absenken oder Zeitprogramm wählen. **Sofort laden** lädt Puffer oder Warmwasserspeicher einmalig, ohne die Ladezeiten zu ändern; bei einem Puffer mit Warmwasserbereich lädt **WW laden** nur diesen. Dafür müssen die passenden Schalter (z. B. *Ein/Aus-Taste*) im Entitäten-Editor ausgewählt sein. Im Nur-Lese-Modus heißt der Reiter **Betrieb** und zeigt nur die Zustände.
- **Auswertung:** Energiesignatur, Kosten, Verbrauch, Kessel und Lieferungen; siehe [Auswertung](analytics/index.md). Lässt sich unter `Konfigurieren` → **ETA in der Seitenleiste** ausblenden.

## Am Handy oder Tablet

Im Hochformat zeigt die Karte die Anlagenteile untereinander statt als Zeichnung, in derselben Reihenfolge und mit denselben Bildern. Links leuchtet die Linie, wo gerade Wärme fließt. Bedienung und Auswertung sind ebenfalls an den schmalen Bildschirm angepasst. Mit dem Finger über ein Diagramm wischen, um die Werte durchzugehen. Ein Tablet im Hochformat zeigt dieselbe Ansicht mit zwei Kacheln nebeneinander. Im Querformat und auf größeren Bildschirmen erscheint die Zeichnung; die Karte wechselt von selbst.

## Heizzeiten und Ladezeiten

Auf den Zeitbalken eines Heizkreises, Warmwasserspeichers oder Frischwassermoduls klicken, um seine drei Zeitfenster pro Tag zu bearbeiten, für einen Tag, Mo–Fr, Sa–So oder alle Tage. Haben die Zeitfenster eine Zieltemperatur, lässt sich auch die Absenktemperatur außerhalb davon einstellen. Voraussetzung sind die als schreibbare Werte ausgewählten Zeitfenster; sonst sind sie nur lesbar.

| Heizzeiten | Karteneinstellungen |
| --- | --- |
| ![Heizzeiten eines Heizkreises bearbeiten](images/plant-card-times.png) | ![Karteneinstellungen: Name, Sprache, Symbole und zugeordnete Werte](images/plant-card-settings.png) |

## Problem melden

Wird die Anlage nicht richtig dargestellt, am ETA-Gerät **Anlagendaten hochladen** drücken (siehe [Anlagendaten hochladen](plant-data-upload.md)) und dann in den Karteneinstellungen **GitHub-Issue öffnen** verwenden. Das öffnet das Formular mit eingetragener Instanz-UUID; einen Screenshot anhängen. Die Anlagendaten bleiben verschlüsselt bei den Entwicklern, nichts davon landet im öffentlichen Issue.

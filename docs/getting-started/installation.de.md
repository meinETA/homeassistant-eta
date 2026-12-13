# Installation

## Voraussetzungen

- **Kompatibilität:** funktioniert mit jedem ETA-Gerät, das die lokalen Webservices bzw. die REST-API anbietet: Pellets-, Hackgut-, Stückholz- und Kombikessel.
- **Zuerst die Webservices am ETA-Gerät aktivieren** (siehe die offizielle [Dokumentation](https://www.meineta.at/javax.faces.resource/downloads/ETA-RESTful-v1.2.pdf.xhtml?ln=default&v=0)):
    - bei `meinETA` anmelden
    - `Einstellungen` in der **Mitte** der Seite öffnen (nicht die am Seitenende)
    - `Webservices aktivieren` klicken und den Anweisungen folgen
- **API-Version 1.2 oder neuer wird empfohlen.** Mit älterer Firmware nutzt die Integration einen Kompatibilitätsmodus, in dem manche Werte nicht oder falsch erkannt werden und schreibbare Werte nicht zuverlässig funktionieren. Firmware-Dateien gibt es bei `meinETA` (`Einstellungen unten → Installation & Software`).
- **Feste Adresse für das Gerät verwenden.** Eine feste DHCP-Zuweisung (oder ein DNS-Name) sorgt dafür, dass es erreichbar bleibt.

## Installieren

=== "Home Assistant Marketplace (2026.11 und neuer)"

    1. **Einstellungen → Marketplace** öffnen und nach **ETA Heating** suchen.
    2. **Installieren** klicken.
    3. Home Assistant neu starten.

=== "HACS (2026.10 und älter)"

    Die Integration ist im **HACS-Standardkatalog**.

    1. **HACS** öffnen und nach **ETA Heating** suchen.
    2. **Herunterladen** klicken.
    3. Home Assistant neu starten.

=== "Manuell"

    1. Den Ordner `custom_components/eta_webservices` in das Verzeichnis `config/custom_components` von Home Assistant kopieren.
    2. Home Assistant neu starten.

## Integration hinzufügen

**Einstellungen → Geräte & Dienste → Integration hinzufügen**, nach **ETA Heating** suchen und den Schritten folgen.

**Namen** für das Gerät, Host und Port eingeben. Der Name bildet den Anfang der Entity-IDs und Gerätenamen, z. B. `sensor.keller_kessel` und „ETA > Keller > Kessel“.

Nach der Verbindungsprüfung auswählen, welche Entitäten die Integration anlegt:

- **Vorauswahl**: *Empfohlen* (die Werte, die Anlagenkarte und Auswertung nutzen; Standard), *Alle* (jeder gefundene Wert, bei großen Anlagen mehrere hundert Entitäten) oder *Keine* (danach selbst auswählen).
- **Nur-Lese-Modus**: keine schreibbaren Entitäten, Schalter werden zu Binärsensoren, und es wird nie etwas an das Terminal geschrieben. Die Anlagenkarte zeigt die Zustände im Reiter **Betrieb**, ohne Bedienung.

Die Einrichtung ist sofort abgeschlossen; danach durchsucht die Integration einmal alle Werte des Geräts im Hintergrund. Bei großen Anlagen (~800 Entitäten) dauert das **8–15 Minuten**; eine Benachrichtigung zeigt den Fortschritt, und die Anlagenkarte zeigt *Anlage wird durchsucht und eingerichtet …*, bis es fertig ist. Im normalen Betrieb werden danach nur die ausgewählten Entitäten abgefragt.

Nach der Suche speichert die Integration die Rohantworten der API für das optionale [Hochladen der Anlagendaten](../plant-data-upload.md); ohne Knopfdruck wird nichts gesendet.

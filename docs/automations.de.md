# Automationen

## Fehler-Ereignisse

Die Integration löst ein Ereignis aus, sobald das ETA-Terminal einen neuen Fehler meldet oder ein aktiver Fehler behoben ist:

- Neuer Fehler → `eta_webservices_error_detected`
- Behobener Fehler → `eta_webservices_error_cleared`

Jedes Ereignis enthält diese Daten:

| Name | Bedeutung | Beispiel |
| --- | --- | --- |
| `msg` | Kurze Fehlermeldung | Wasserdruck zu gering 0,00 bar |
| `priority` | Priorität des Fehlers | Störung |
| `time` | Zeitpunkt laut ETA-Terminal | 2011-06-29T12:48:12 |
| `text` | Ausführliche Fehlermeldung | Heizungswasser nachfüllen! … |
| `fub` | Funktionsblock des Fehlers | Kessel |
| `host` | Adresse der Verbindung zum ETA-Terminal | 0.0.0.0 |
| `port` | Port der Verbindung zum ETA-Terminal | 8080 |

### Ein echtes Ereignis ansehen

Nur möglich, solange das ETA-Terminal tatsächlich einen aktiven Fehler meldet.

1. Home Assistant in zwei Tabs öffnen.
2. Tab 1: `Einstellungen → Geräte & Dienste → Geräte → ETA`.
3. Tab 2: `Entwicklerwerkzeuge → Ereignisse`, `eta_webservices_error_detected` abonnieren.
4. Tab 1: die Schaltfläche `Fehler-Ereignisse neu senden` drücken.
5. Tab 2: die Details des Ereignisses erscheinen.

### Test-Ereignis senden

1. `Entwicklerwerkzeuge → Ereignisse`.
2. Ereignistyp: `eta_webservices_error_detected`.
3. Ereignisdaten:
   ```yaml
   msg: Test
   priority: Error
   time: "2023-11-06T12:48:12"
   text: Das ist ein Testfehler.
   fub: Kessel
   host: 0.0.0.0
   port: 8080
   ```
4. `Ereignis auslösen` klicken; die Automation sollte reagieren.

## Schreibbare Werte

Parameter mit der Einheit `°C`, `kg` oder `%` können an das Gerät zurückgeschrieben werden. Nach der Auswahl als *Schreibbar* im Entitäten-Editor erscheinen sie auf der Geräteseite unter **Konfiguration**. Der Nur-Lese-Modus schaltet das ab.

- **Nachkommastellen:** manche schreibbaren Werte sendet und zeigt das Terminal ohne Nachkommastellen. Unter `Konfigurieren` → **Dezimalstellen schreibbarer Werte** die Werte wählen, deren Nachkommastellen trotzdem berücksichtigt werden sollen.
- **API v1.1:** v1.1 fehlen die Schnittstellen, um gültige Wertebereiche abzufragen und zu erkennen, ob ein Wert überhaupt schreibbar ist. Im Kompatibilitätsmodus schätzt die Integration die Bereiche und bietet alle Werte als möglicherweise schreibbar an; du wählst die, die es wirklich sind.

!!! warning "Achtung"
    Ein ungültiger Wert kann das ETA-Gerät unbrauchbar machen. Die Autoren haften nicht für Schäden durch falsch geschriebene Werte.

## Dienste

Die Integration stellt Dienste bereit, um Werte an das Gerät zu schreiben. Details im [Wiki](https://github.com/meinETA/homeassistant-eta/wiki/Custom-Services).

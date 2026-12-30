# Optionen

`Einstellungen → Geräte & Dienste → ETA Heating` → Zahnrad (`Konfigurieren`):

- **API- & Aktualisierungseinstellungen**: ändert die Anfragegrenze und das Abfrageintervall.
- **Dezimalstellen schreibbarer Werte**: nur sichtbar, wenn schreibbare Werte ausgewählt sind; siehe [schreibbare Werte](../automations.md#schreibbare-werte).
- **ETA in der Seitenleiste** zeigt die [Anlagenkarte](../plant-card.md) als eigenen Eintrag in der Seitenleiste. *Entitäten-Editor* fügt der Karte die Listen-Schaltfläche hinzu oder zeigt den Editor bei deaktivierter Karte als eigenen Eintrag.
- **Benutzerverwaltung** legt fest, wer Bedienung und Auswertung für diese Anlage sieht. Admins können die Auswahl auch bei deaktivierter Seitenleiste ändern. Siehe [Sichtbarkeit und Standardwerte](../plant-card.md#benutzerverwaltung).
- **Status der hochgeladenen Anlagendaten**: zeigt die Instanz-UUID, den Löschcode und den letzten [Upload](../plant-data-upload.md).
- **Auf das namensbasierte Schema migrieren**: nur für Installationen von vor 2.0: ändert die Entity-IDs von `sensor.eta_<ip>_…` auf `sensor.<name>_…`. Die Historie bleibt erhalten; Automationen und Dashboards mit Entity-IDs müssen angepasst werden.

## Anfragegrenze

**Maximale parallele API-Anfragen** legt fest, wie viele Anfragen gleichzeitig gesendet werden. Höhere Werte sind schneller, belasten das Gerät aber stärker und können bei älteren Geräten zu Zeitüberschreitungen führen.

- Ältere ETA-Geräte: `3–5`
- Neuere ETA-Geräte: `8–15` (wenn stabil)
- Bei API-Fehlern oder Zeitüberschreitungen den Wert schrittweise senken.

## Abfrageintervall

Das **Sensor-Aktualisierungsintervall** legt fest, wie oft die Entitäten aktualisiert werden. Kürzere Intervalle führen zu öfteren Aktualisierungen, können das Gerät aber mehr belasten.

- Standard: 60 s
- Auswahl: 20, 30, 60, 90 oder 120 s

Jede Aktualisierung liest ihre Werte, bis das Intervall abgelaufen ist. Bis dahin nicht gelesene Werte behalten ihren letzten Wert und werden in der nächsten Aktualisierung zuerst gelesen; nach drei Aktualisierungen in Folge ohne Wert wird die Entität nicht verfügbar, bis der Wert wieder gelesen wird. Eine Warnung wie `Sensor update: 12 of 340 values could not be read within 60 s` im Protokoll bedeutet, dass das Intervall für die Anzahl der ausgewählten Werte zu kurz ist: das Intervall erhöhen oder weniger Werte auswählen.

## Schnellere Aktualisierung

Werte der [Anlagenkarte](../plant-card.md) werden alle 10 Sekunden gelesen, ausgenommen Werte, die sich selten ändern (Lagervorrat, Pelletsbehälter, Aschebox-Zähler, Druck, Außen- und Raumtemperatur, Wärmezähler-Stände, Ein/Aus-Tasten, Heizkurven-Schieber); sie werden im normalen Abfrageintervall gelesen.

Soll eine weitere Entität so oft gelesen werden (z. B. der Durchfluss des Frischwassermoduls), in den Entitäts-Einstellungen das Label **ETA Fast Update** vergeben. Die Integration legt dieses Label automatisch an. Jede markierte Entität erzeugt zusätzliche Anfragen an das Gerät, daher nur für wenige Werte verwenden. Höchstens 50 Werte werden so schnell gelesen (Werte der Anlagenkarte zuerst); weitere markierte Entitäten behalten das normale Intervall, und eine Warnung wird protokolliert. Die Integration markiert die Entitäten der Anlagenkarte mit dem Label **ETA Fast Update Card**; ein Filter der Entitätenliste nach beiden Labels zeigt alle Werte, die so schnell gelesen werden.

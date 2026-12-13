# Anlagendaten hochladen

Nach der Einrichtung liest die Integration einmal alle Werte des ETA-Geräts und speichert die Antworten (die vollständigen Rohdaten des Geräts). **Anlagendaten hochladen** sendet sie an die Entwickler, damit weitere ETA-Anlagen unterstützt und getestet werden können. Das ist freiwillig; ohne Knopfdruck wird nichts gesendet.

- **Wo:** Einstellungen → Geräte & Dienste → ETA Heating → das ETA-Gerät → **Diagnose** → **Anlagendaten hochladen**. Eine Benachrichtigung bestätigt den Upload.
- **Was:** Menü, Einheiten und aktuelle Werte des Geräts, die Einstellungen der Integration (ausgewählte Entitäten, Optionen), die Version der Integration und von Home Assistant; keine IP-Adresse und keine Namen, die du in Home Assistant vergeben hast. Die Daten werden verschlüsselt, bevor sie Home Assistant verlassen; nur die Entwickler können sie lesen.
- **Prüfen:** die Diagnose (Einstellungen → Geräte & Dienste → ETA Heating → ⋮ → Diagnose herunterladen) enthält dieselben Daten unverschlüsselt.
- **Instanz-UUID und Löschcode:** Einstellungen → Geräte & Dienste → ETA Heating → Konfigurieren → Anlagendaten hochladen. Die UUID kennzeichnet deinen Upload in einem Issue; den Löschcode behältst du für dich.
- **Problem melden:** nach dem Upload ein [Issue](https://github.com/meinETA/homeassistant-eta/issues/new/choose) mit der Instanz-UUID eröffnen (oder **GitHub-Issue öffnen** in den Karteneinstellungen, das die UUID einträgt). Issues sind öffentlich: die Diagnose nie anhängen.
- **Löschen:** um hochgeladene Daten löschen zu lassen, ein Issue mit Instanz-UUID und Löschcode eröffnen.

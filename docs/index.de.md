# ETA Heating für Home Assistant

Home-Assistant-Integration für **ETA-Heizungen** (Pellets, Hackgut, Stückholz und Kombikessel). Sie liest Sensoren, Zustände und Zähler deines ETA-Geräts und kann Werte schalten und einstellen. Alles wird über die lokale ETA-REST-API automatisch erkannt, eine Cloud ist nicht nötig.

![Anlagenkarte: Pelletskessel mit Lager, Puffer, Heizkreis und Frischwassermodul](images/plant-card-pellets.png)

## Funktionen

- **Automatische Erkennung** aller Werte deines Geräts im Hintergrund, mit Vorauswahl und einem [Entitäten-Editor](getting-started/entity-editor.md), um die gewünschten Werte auszuwählen.
- **Sensoren, Zustände, Schalter und schreibbare Parameter** für alles, was das Gerät anbietet; Zeitprogramme als `time`-Entitäten (API 1.2+).
- **[Anlagenkarte](plant-card.md)**: deine Anlage wie am ETA-Touch-Display, mit Live-Werten, animierten Leitungen und einem Reiter zur Bedienung.
- **[Auswertung](analytics/index.md)**: Energiesignatur, Prognosen für Lager und Aschebox, Lieferungen und Kosten, Verbrauch pro Tag und Monat, Kesselwerte.
- **[Energie-Dashboard](energy-dashboard.md)** und **[Fehler-Ereignisse](automations.md)** für Automationen.
- **[Anlagendaten hochladen](plant-data-upload.md)**: die Daten deines Geräts verschlüsselt an die Entwickler senden, damit weitere ETA-Anlagen unterstützt werden können.
- **Stabile Entity-IDs**: Sie bleiben bei Firmware-Updates, einem Sprachwechsel am Terminal und einer neuen IP-Adresse gleich.

| Bedienung | Energiesignatur |
| --- | --- |
| ![Bedienung](images/plant-card-control.png) | ![Energiesignatur](images/analytics-signature.png) |
| **Verbrauch** | **Kessel** |
| ![Verbrauch](images/analytics-consumption.png) | ![Kessel](images/analytics-boiler.png) |

## Loslegen

1. [Integration installieren und Gerät hinzufügen](getting-started/installation.md).
2. Im [Entitäten-Editor](getting-started/entity-editor.md) die gewünschten Werte auswählen oder die Vorauswahl *Empfohlen* behalten.
3. Die [Anlagenkarte](plant-card.md) in der Seitenleiste öffnen.

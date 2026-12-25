# Fehlersuche

## Protokolle

Im Einrichtungsdialog (wo Host und Port eingegeben werden) ausführliche Protokolle einschalten, um die gesamte Kommunikation zu protokollieren. Nach der Einrichtung unter Einstellungen → Geräte & Dienste → ETA Heating *Debug-Protokollierung aktivieren*, das Problem nachstellen und das Protokoll unter `Einstellungen → System → Protokolle → Vollständiges Protokoll herunterladen` speichern.

!!! note "Hinweis"
    Protokolle können groß sein und Daten anderer Integrationen enthalten. Vor dem öffentlichen Teilen kürzen.

## Fehlende oder falsche Entitäten

[Anlagendaten hochladen](plant-data-upload.md) und die Instanz-UUID ins Issue schreiben, statt die Diagnose anzuhängen: Issues sind öffentlich, der Upload ist verschlüsselt. Um die Rohdaten der API neu einzulesen (z. B. nach einem Firmware-Update), am ETA-Gerät **Anlagendaten zusammentragen** aktivieren und drücken, danach erneut hochladen.

## Die Auswertung zeigt „sammelt Daten“

Die Auswertung arbeitet mit der Langzeitstatistik von Home Assistant. Diese gibt es nur für ausgewählte Entitäten und erst ab dem Zeitpunkt ihrer Auswahl. Siehe [Auswertung → Voraussetzungen](analytics/index.md#voraussetzungen).

## Einzelne Werte ohne Entität abfragen

Um einige Werte der Anlage zu prüfen, ohne Sensoren anzulegen, kann ein Admin sie einmalig über den Websocket-Befehl `eta_webservices/entity_values/read` lesen. Er erwartet die ID des Konfigurationseintrags (in der URL des Eintrags unter Einstellungen → Geräte & Dienste → ETA Heating) und höchstens 20 URIs aus dem Menü der Anlage, egal ob als Entität ausgewählt oder nicht. Jeder Wert wird frisch vom Terminal gelesen (`GET /user/var/<uri>`); nichts wird geschrieben, gespeichert oder geändert. Ausführen in der Browser-Konsole eines Home-Assistant-Tabs:

```js
await document.querySelector("home-assistant").hass.callWS({
  type: "eta_webservices/entity_values/read",
  entry_id: "01JF8Z6T2W3K5Q9V7M4N0P1R2S",
  uris: ["/120/10111/0/0/12169", "/40/10211/0/11133/0", "/40/10021", "/999/1/0/0/1"],
});
```

```json
{
  "entry_id": "01JF8Z6T2W3K5Q9V7M4N0P1R2S",
  "results": [
    {"uri": "/120/10111/0/0/12169", "value": 75, "unit": "°C", "fetched_at": "2026-12-25T13:52:08.412345+00:00"},
    {"uri": "/40/10211/0/11133/0", "value": "Aus", "unit": null, "fetched_at": "2026-12-25T13:52:08.398102+00:00"},
    {"uri": "/40/10021", "error": "invalid_response", "message": "The terminal returned no value"},
    {"uri": "/999/1/0/0/1", "error": "unknown_uri", "message": "Not a value of the plant's menu"}
  ]
}
```

`fetched_at` ist der Zeitpunkt der Antwort des Terminals. Ein Wert, der nicht gelesen werden konnte, hat stattdessen einen `error` (`unknown_uri`, `timeout`, `invalid_response`, `request_failed`), nie einen älteren Wert. Werte, die nicht innerhalb von 30 s gelesen sind, werden als `timeout` gemeldet; die übrigen kommen trotzdem zurück.

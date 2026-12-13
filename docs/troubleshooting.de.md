# Fehlersuche

## Protokolle

Im Einrichtungsdialog (wo Host und Port eingegeben werden) ausführliche Protokolle einschalten, um die gesamte Kommunikation zu protokollieren. Nach der Einrichtung unter Einstellungen → Geräte & Dienste → ETA Heating *Debug-Protokollierung aktivieren*, das Problem nachstellen und das Protokoll unter `Einstellungen → System → Protokolle → Vollständiges Protokoll herunterladen` speichern.

!!! note "Hinweis"
    Protokolle können groß sein und Daten anderer Integrationen enthalten. Vor dem öffentlichen Teilen kürzen.

## Fehlende oder falsche Entitäten

[Anlagendaten hochladen](plant-data-upload.md) und die Instanz-UUID ins Issue schreiben, statt die Diagnose anzuhängen: Issues sind öffentlich, der Upload ist verschlüsselt. Um die Rohdaten der API neu einzulesen (z. B. nach einem Firmware-Update), am ETA-Gerät **Anlagendaten zusammentragen** aktivieren und drücken, danach erneut hochladen.

## Die Auswertung zeigt „sammelt Daten“

Die Auswertung arbeitet mit der Langzeitstatistik von Home Assistant. Diese gibt es nur für ausgewählte Entitäten und erst ab dem Zeitpunkt ihrer Auswahl. Siehe [Auswertung → Voraussetzungen](analytics/index.md#voraussetzungen).

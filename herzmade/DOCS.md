# Einrichtung

Nach der Installation in Home Assistant die Konfiguration öffnen. Die Angaben werden lokal gespeichert. Konfiguration und Backups schützen. Keine persönlichen Daten in GitHub, Issues oder Screenshots veröffentlichen.

- **whapi_token** enthält den eigenen Whapi-Zugang ohne das Wort Bearer.
- **quelle** ist die mit Whapi verbundene WhatsApp-Nummer.
- **ziel** ist die private Nummer, die Weiterleitungen bekommen soll. Deutsche Mobilnummern können mit 015, 016 oder 017 beginnen. Internationales Format mit Landesvorwahl, + oder 00 ist ebenfalls möglich. Bei internationaler Eingabe die nationale Null weglassen. In YAML beide Nummern in Anführungszeichen setzen.
- **aktiv** bleibt für den ersten Test ausgeschaltet. **fehler_webhook** ist optional.

Speichern und starten. Im Protokoll muss „Prüfmodus OK“ erscheinen. Das prüft das Quellkonto und den Zugriff auf die Verläufe. Die Inhaberschaft der Zielnummer lässt sich damit nicht prüfen. Vor dem Versand die Zielnummer kontrollieren.

## Wechsel

Bisherige Weiterleitungen vor dem Wechsel deaktivieren und laufende Aufträge fertig werden lassen. Dann aktiv einschalten, speichern und die App neu starten. „Beim Booten starten“ kontrollieren. Die App beginnt standardmäßig beim ersten aktiven Start. Wer vorherige Eingänge nachholen will, kann vor der ersten Aktivierung unter **nachholen_minuten** bis zu 10080 Minuten eintragen. Das kann auch den Versand bereits zitierter Antworten aus diesem Zeitraum auslösen. Der Wert wird nur beim ersten aktiven Start pro Nummernpaar verwendet.

Die App prüft alle fünf Minuten. Nach Unterbrechungen holt sie ab dem letzten erfolgreichen Durchlauf mit Überlappung nach. Eine feste historische Untergrenze gilt ab 19. Dezember 2026 um 11:31:47 Uhr Berliner Zeit. Die Laufzeit einzelner Abfragen und die Verfügbarkeit des Dienstes beeinflussen die Zustellung.

## Antworten und Test

Von einem dritten Telefon eine harmlose Testnachricht senden. Auf dem Zieltelefon die weitergeleitete Herzmade-Nachricht direkt zitieren und mit Text antworten. Die App sendet diesen Text über das Quellkonto an den Absender des Originals. Keine vertraulichen internen Notizen als zitierte Antwort senden. Ein wa.me-Link öffnet das aktive WhatsApp-Konto des Telefons.

Nur Einzelchats werden berücksichtigt. Unterstützte Medien werden per Whapi-Medien-ID weitergereicht. Einmalansichten und Sonderformate können ausgelassen werden. WhatsApp-Verläufe für den Abgleich aufbewahren. Gelöschte oder unvollständige Verläufe können zu fehlenden Zuordnungen oder Doppelversand führen. Bei unbestätigtem Versand den Kundenchat kontrollieren.

## Fehlerhinweise

Für eine optionale Push-Nachricht eine lokale Home-Assistant-Automation mit Webhook-Auslöser und Handy-Benachrichtigung einrichten. POST zulassen und auf das lokale Netzwerk beschränken. Nur eine zufällige Webhook-ID aus 24 bis 128 Buchstaben, Ziffern, Bindestrichen oder Unterstrichen in fehler_webhook eintragen. Die App sendet bei neuen Fehlern oder Warnungen ein leeres JSON-Objekt an den internen Home-Assistant-Dienst per HTTP auf Port 8123. Ohne kompatiblen Webhook das Feld leer lassen. Ein kompletter Ausfall des Geräts kann so nicht gemeldet werden.

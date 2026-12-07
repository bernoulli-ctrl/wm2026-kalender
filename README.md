# Unihockey-WM 2026 – Kalender, der sich selbst aktualisiert

Ein abonnierbarer iPhone-Kalender mit allen 48 Spielen der Männer-WM in Tampere
(5.–13.12.2026). Eine GitHub Action läuft vom 4. bis 14. Dezember alle 30 Minuten.
Sie trägt Resultate ein und ersetzt Platzhalter wie «3. Gr. A – 2. Gr. D» durch
Teamnamen, sobald sie feststehen.

## Abo-Adresse

- Seite zum Abonnieren: https://bernoulli-ctrl.github.io/wm2026-kalender/
- Direkte Kalender-Adresse: https://bernoulli-ctrl.github.io/wm2026-kalender/wm.ics

Auf dem iPhone die Seite in Safari öffnen und auf **«Kalender auf dem iPhone
abonnieren»** tippen. Oder von Hand: *Einstellungen → Apps → Kalender →
Kalenderaccounts → Account hinzufügen → Andere → Kalenderabo hinzufügen* →
direkte Kalender-Adresse einfügen.

Das iPhone holt Abos nach eigenem Rhythmus neu (meist etwa stündlich).

Manuell neu erzeugen: *Actions → Kalender aktualisieren → Run workflow*.

## Woher die Daten kommen

- **Spielplan:** `schedule.json`, abgetippt aus dem offiziellen IFF-Spielplan
  (Zeiten = Lokalzeit Tampere, UTC+2).
- **Resultate und Paarungen:** automatisch aus dem deutschen Wikipedia-Artikel
  «Unihockey-Weltmeisterschaft 2026», über die öffentliche Wikipedia-API.
- **Selbst berechnet:** Gruppentabellen (2 Punkte Sieg, 1 Unentschieden, bei
  Punktgleichheit zuerst Direktbegegnung, dann Tordifferenz und Tore). Daraus
  ergeben sich die Playoff- und Platzierungsspiele. Sieger und Verlierer werden
  über die Runden weitergereicht.
- **Feste Zeitfenster laut Spielplan:** Schweiz → QF3, Finnland → QF1 und SF1,
  Schweden → QF2, Tschechien → QF4, jeweils falls direkt qualifiziert.
- Wikipedia hat Vorrang vor der eigenen Berechnung, `overrides.json` hat Vorrang vor allem.

## Korrigieren, falls die Automatik etwas nicht erkennt

Datei `overrides.json` auf GitHub öffnen → Stift-Symbol → bearbeiten → *Commit changes*.
Das geht auch in der GitHub-App auf dem iPhone. Der Kalender wird sofort neu erzeugt.

```json
{
  "matches": {
    "34": { "teams": ["Schweiz", "Japan"] },
    "28": { "score": "6:4" },
    "47": { "time": "14:30" },
    "38": { "note": "Live auf SRF zwei" }
  }
}
```

Die Zahl ist die Spiel-ID aus `schedule.json`. Wichtige IDs: 25–30 Playoffs und
13–16 (9.12.), 34/36/39/40 Viertelfinals QF3/QF1/QF4/QF2, 43/44 Halbfinals,
47 Bronze, 48 Final. Teamnamen auf Deutsch schreiben, genau so wie in `update.py`
(z. B. «Dänemark», «Tschechien»).

Bei Spielen mit Penaltyschiessen, die Wikipedia mit gleichem Resultat einträgt,
erkennt das Skript keinen Sieger. Dann die nächste Runde in `overrides.json`
von Hand eintragen.

## Lokal testen (optional)

```bash
python3 update.py          # schreibt docs/wm.ics
```

Es wird nur Python 3 gebraucht, keine zusätzlichen Pakete.

# Unihockey-WM 2026 – Kalender, der sich selbst aktualisiert

Ein abonnierbarer iPhone-Kalender mit allen 48 Spielen der Männer-WM in Tampere
(5.–13.12.2026). Eine GitHub Action läuft vom 4. bis 14. Dezember alle 30 Minuten.
Sie trägt Resultate ein und ersetzt Platzhalter wie «3. Gr. A – 2. Gr. D» durch
Teamnamen, sobald sie feststehen.

## Abo-Adresse

- Seite zum Abonnieren: https://mgemperle-ctrl.github.io/wm2026-kalender/
- Direkte Kalender-Adresse: https://mgemperle-ctrl.github.io/wm2026-kalender/wm.ics

Auf dem iPhone die Seite in Safari öffnen und auf **«Kalender auf dem iPhone
abonnieren»** tippen. Oder von Hand: *Einstellungen → Apps → Kalender →
Kalenderaccounts → Account hinzufügen → Andere → Kalenderabo hinzufügen* →
direkte Kalender-Adresse einfügen.

Das iPhone holt Abos nach eigenem Rhythmus neu (meist etwa stündlich).

Manuell neu erzeugen: *Actions → Kalender aktualisieren → Run workflow*.

## Woher die Daten kommen

- **Spielplan:** `schedule.json`, abgetippt aus dem offiziellen IFF-Spielplan
  (Zeiten = Lokalzeit Tampere, UTC+2).
- **Alles andere von Wikipedia:** Das Skript liest den Quelltext des deutschen
  Artikels «Unihockey-Weltmeisterschaft 2026» (Vorlagen `{{Unihockeyspiel}}`)
  über die öffentliche Wikipedia-API. Teams, Resultate und Paarungen der
  Finalrunde werden 1:1 übernommen. Solange ein Gegner offen ist, steht der
  Platzhalter von Wikipedia im Kalender (z. B. «Sieger 3. Gruppe B/2. Gruppe C»).
  Es wird nichts selbst berechnet.
- `overrides.json` hat Vorrang vor Wikipedia.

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

## Lokal testen (optional)

```bash
python3 update.py          # schreibt docs/wm.ics
```

Es wird nur Python 3 gebraucht, keine zusätzlichen Pakete.

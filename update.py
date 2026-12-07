#!/usr/bin/env python3
"""
Erzeugt docs/wm.ics für die Unihockey-WM 2026 (Tampere).

Ablauf:
 1. Spielplan aus schedule.json laden (Lokalzeit Tampere, UTC+2).
 2. Alle Spiele aus dem deutschen Wikipedia-Artikel holen (Quelltext der
    Vorlagen {{Unihockeyspiel}}): Teams, Platzhalter wie «3. Gruppe A» oder
    «Sieger 1. Viertelfinale» und Resultate. Welche Teams weiterkommen,
    übernimmt der Kalender direkt von Wikipedia. Es wird nichts selbst berechnet.
 3. Manuelle Korrekturen aus overrides.json darüberlegen (haben Vorrang).
 4. Kalender schreiben. Jedes Spiel behält seine UID -> das iPhone
    aktualisiert die Einträge, statt Duplikate anzulegen.

Ohne Netz oder bei Fehlern im Abruf läuft das Skript trotzdem durch und
verwendet nur schedule.json + overrides.json.
"""
import json
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "docs" / "wm.ics"

# Länderkürzel der Wikipedia-Flaggenvorlagen -> Teamname im Kalender
CODES = {"FIN": "Finnland", "SUI": "Schweiz", "NOR": "Norwegen", "LAT": "Lettland",
         "GER": "Deutschland", "SVK": "Slowakei", "CZE": "Tschechien", "SWE": "Schweden",
         "SVN": "Slowenien", "SGP": "Singapur", "THA": "Thailand", "EST": "Estland",
         "CAN": "Kanada", "JPN": "Japan", "PHI": "Philippinen", "DEN": "Dänemark"}
TEAMS = list(CODES.values())
MY_TEAM = "Schweiz"

WIKI_TITLE = "Unihockey-Weltmeisterschaft_2026"
SRF_TV = {6: "TV: SRF info ab 17:50 Uhr", 10: "TV: SRF zwei ab 13:45 Uhr",
          17: "TV: SRF zwei ab 15:45 Uhr"}


# --------------------------------------------------------------------------
# Wikipedia
# --------------------------------------------------------------------------
def fetch_wikitext():
    url = ("https://de.wikipedia.org/w/api.php?action=parse&format=json"
           "&formatversion=2&prop=wikitext&redirects=1&page="
           + urllib.parse.quote(WIKI_TITLE))
    req = urllib.request.Request(url, headers={
        "User-Agent": "wm2026-kalender/2.0 (privater Kalender, GitHub Actions)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)["parse"]["wikitext"]


def templates(text, name="Unihockeyspiel"):
    """Liefert den Inhalt jeder Vorlage {{name ...}} (verschachtelte {{}} erlaubt)."""
    i = 0
    while True:
        i = text.find("{{" + name, i)
        if i < 0:
            return
        depth, k = 0, i
        while k < len(text):
            if text.startswith("{{", k):
                depth += 1; k += 2; continue
            if text.startswith("}}", k):
                depth -= 1; k += 2
                if depth == 0:
                    break
                continue
            k += 1
        yield text[i + 2 + len(name):k - 2]
        i = k


def fields(body):
    """Zerlegt '| key = value' auf Top-Ebene (Pipes in {{...}} und [[...]] ignorieren)."""
    out, cur, depth = [], "", 0
    i = 0
    while i < len(body):
        two = body[i:i + 2]
        if two in ("{{", "[["):
            depth += 1; cur += two; i += 2; continue
        if two in ("}}", "]]"):
            depth -= 1; cur += two; i += 2; continue
        if body[i] == "|" and depth == 0:
            out.append(cur); cur = ""; i += 1; continue
        cur += body[i]; i += 1
    out.append(cur)
    d = {}
    for part in out:
        if "=" in part:
            k, v = part.split("=", 1)
            d[k.strip()] = v.strip()
    return d


def plain(s):
    """Wiki-Markup grob entfernen."""
    s = re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", s, flags=re.S)
    s = re.sub(r"\[\[(?:[^|\]]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"\{\{[^{}]*\}\}", "", s)
    s = s.replace("'''", "").replace("''", "")
    return re.sub(r"\s+", " ", s).strip()


def team_of(value):
    """(Teamname | None, Platzhaltertext | None, fett=Sieger?)"""
    bold = "'''" in value
    m = re.search(r"\{\{\s*([A-Z]{3})\s*[|}]", value)
    if m and m.group(1) in CODES:
        return CODES[m.group(1)], None, bold
    txt = plain(value)
    for t in TEAMS:
        if t in txt:
            return t, None, bold
    return None, (txt or None), bold


def parse_wiki(text):
    """{(tag, 'HH:MM'): {'teams': [a, b], 'ph': [pa, pb], 'score': (x, y)|None,
                        'result': '5:4 n. V.'|None, 'winner': 0|1|None}}"""
    found = {}
    for body in templates(text):
        f = fields(body)
        dm = re.match(r"(\d{4})-(\d{2})-(\d{2})", f.get("datum", ""))
        tm = re.match(r"(\d{1,2})[:.](\d{2})", f.get("zeit", ""))
        if not dm or not tm:
            continue
        key = (int(dm.group(3)), f"{int(tm.group(1)):02d}:{tm.group(2)}")
        a, pa, ba = team_of(f.get("team1", ""))
        b, pb, bb = team_of(f.get("team2", ""))
        res = plain(f.get("ergebnis", ""))
        sm = re.match(r"(\d{1,2})\s*:\s*(\d{1,2})", res)
        score = (int(sm.group(1)), int(sm.group(2))) if sm else None
        winner = 0 if ba and not bb else 1 if bb and not ba else None
        found[key] = {"teams": [a, b], "ph": [pa, pb], "score": score,
                      "result": res if score else None, "winner": winner}
    return found


# --------------------------------------------------------------------------
# Kalender
# --------------------------------------------------------------------------
def esc(s):
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def fold(line):
    if len(line.encode()) <= 74:
        return line
    out, cur = [], b""
    for ch in line:
        c = ch.encode()
        if len(cur) + len(c) > 74:
            out.append(cur.decode()); cur = b" "
        cur += c
    out.append(cur.decode())
    return "\r\n".join(out)


def pretty(src):
    """Platzhalter aus schedule.json, falls Wikipedia nichts liefert."""
    if not src:
        return "?"
    if re.fullmatch(r"[ABCD][1-4]", src):
        return f"{src[1]}. Gruppe {src[0]}"
    kind, code = src.split(":")
    names = {"P13A": "13–16 #1", "P13B": "13–16 #2", "P9A": "9–12 #1",
             "P9B": "9–12 #2", "P5A": "5–8 #1", "P5B": "5–8 #2"}
    return ("Sieger " if kind == "W" else "Verlierer ") + names.get(code, code)


def write_ics(matches, tz_offset):
    now_dt = datetime.now(timezone.utc)
    now = now_dt.strftime("%Y%m%dT%H%M%SZ")
    seq = max(0, int((now_dt - datetime(2026, 12, 1, tzinfo=timezone.utc)).total_seconds() // 60))
    L = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//wm2026-kalender//DE",
         "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
         "X-WR-CALNAME:Unihockey-WM 2026 Tampere", "X-WR-TIMEZONE:Europe/Zurich",
         "REFRESH-INTERVAL;VALUE=DURATION:PT30M", "X-PUBLISHED-TTL:PT30M"]
    for m in matches:
        local = datetime(2026, 12, m["day"], *map(int, m["time"].split(":")))
        start = local - timedelta(hours=tz_offset)
        ch = local - timedelta(hours=tz_offset - 1)
        a, b = m.get("home"), m.get("away")
        sa = a or m.get("home_ph") or pretty(m.get("home_src"))
        sb = b or m.get("away_ph") or pretty(m.get("away_src"))
        if m["code"] == "G":
            name = f"{sa} – {sb} (Gruppe {m['group']})"
        else:
            label = re.sub(r"\s+(QF|SF|PO)\d$", "", m["label"])
            name = f"{label}: {sa} – {sb}"
        if m.get("result") and a and b:
            name += f"  {m['result']}"
        swiss = MY_TEAM in (a, b)
        icon = "🇨🇭 " if swiss else "🏑 "
        desc = [f"Lokalzeit Tampere {m['time']} (CH {ch:%H:%M})"]
        if m["id"] in SRF_TV: desc.append(SRF_TV[m["id"]])
        if m.get("note"): desc.append(m["note"])
        desc.append("Datenquelle: Wikipedia. Änderungen vorbehalten.")
        L += ["BEGIN:VEVENT", f"UID:wfc2026-{m['id']:02d}@wm2026-kalender",
              f"DTSTAMP:{now}", f"LAST-MODIFIED:{now}", f"SEQUENCE:{seq}",
              f"DTSTART:{start:%Y%m%dT%H%M%SZ}",
              f"DTEND:{start + timedelta(hours=2):%Y%m%dT%H%M%SZ}",
              fold("SUMMARY:" + esc(icon + name)),
              fold("LOCATION:" + esc(m["venue"] + ", Tampere (FIN)")),
              fold("DESCRIPTION:" + esc("\n".join(desc)))]
        if swiss or m["code"] in ("SF1", "SF2", "BRONZE", "FINAL"):
            L += ["BEGIN:VALARM", "ACTION:DISPLAY", fold("DESCRIPTION:" + esc(name)),
                  "TRIGGER:-PT15M", "END:VALARM"]
        L.append("END:VEVENT")
    L.append("END:VCALENDAR")
    content = "\r\n".join(L) + "\r\n"
    # Nur schreiben, wenn sich inhaltlich etwas geändert hat (Zeitstempel ignorieren)
    strip = lambda s: re.sub(r"(DTSTAMP|LAST-MODIFIED|SEQUENCE):[^\r\n]*", "", s)
    if OUT.exists() and strip(OUT.read_bytes().decode("utf-8")) == strip(content):
        print("Keine Änderungen.")
        return False
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(content, encoding="utf-8", newline="")
    print(f"{OUT} geschrieben.")
    return True


def swap_result(res):
    return re.sub(r"^(\d{1,2})\s*:\s*(\d{1,2})", r"\2:\1", res)


# --------------------------------------------------------------------------
def main(wiki_file=None):
    sched = json.loads((ROOT / "schedule.json").read_text(encoding="utf-8"))
    matches = sched["matches"]
    for m in matches:
        if m["code"] != "G":
            m["home_src"], m["away_src"] = m["home"], m["away"]
            m["home"] = m["away"] = None

    # 1) Wikipedia
    try:
        text = (Path(wiki_file).read_text(encoding="utf-8") if wiki_file
                else fetch_wikitext())
        wiki = parse_wiki(text)
        print(f"Wikipedia: {len(wiki)} Spiele, "
              f"{sum(1 for w in wiki.values() if w['score'])} mit Resultat.")
    except Exception as e:  # Netz/Format-Probleme dürfen nichts kaputt machen
        print(f"Wikipedia nicht verfügbar: {e}", file=sys.stderr)
        wiki = {}

    for m in matches:
        w = wiki.get((m["day"], m["time"]))
        if not w:
            continue
        ta, tb = w["teams"]
        if m["code"] == "G":
            if {ta, tb} != {m["home"], m["away"]}:
                continue
            if w["result"]:
                m["result"] = w["result"] if ta == m["home"] else swap_result(w["result"])
        else:
            m["home"], m["away"] = ta, tb
            m["home_ph"], m["away_ph"] = w["ph"]
            if w["result"]:
                m["result"] = w["result"]

    # 2) Manuelle Korrekturen
    ov_path = ROOT / "overrides.json"
    ov = json.loads(ov_path.read_text(encoding="utf-8")) if ov_path.exists() else {}
    for sid, o in ov.get("matches", {}).items():
        m = next((x for x in matches if str(x["id"]) == sid), None)
        if not m:
            continue
        if "teams" in o: m["home"], m["away"] = o["teams"]
        if "score" in o: m["result"] = o["score"]
        if "time" in o: m["time"] = o["time"]
        if "day" in o: m["day"] = int(o["day"])
        if "note" in o: m["note"] = o["note"]

    write_ics(matches, sched.get("tz_offset_hours", 2))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)

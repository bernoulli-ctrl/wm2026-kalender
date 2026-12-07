#!/usr/bin/env python3
"""
Erzeugt docs/wm.ics für die Unihockey-WM 2026 (Tampere).

Ablauf:
 1. Spielplan aus schedule.json laden (Lokalzeit Tampere, UTC+2).
 2. Resultate und bekannte Paarungen automatisch aus dem deutschen
    Wikipedia-Artikel holen (öffentliche API, kein Schlüssel nötig).
 3. Manuelle Korrekturen aus overrides.json darüberlegen (haben Vorrang).
 4. Gruppentabellen berechnen und Platzhalter (A3, W:PO1, L:QF2 ...) durch
    Teamnamen ersetzen, sobald sie feststehen.
 5. Kalender schreiben. Jedes Spiel behält seine UID -> das iPhone
    aktualisiert die Einträge, statt Duplikate anzulegen.

Ohne Netz oder bei Fehlern im Abruf läuft das Skript trotzdem durch und
verwendet nur schedule.json + overrides.json.
"""
import html
import json
import re
import sys
import urllib.parse
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "docs" / "wm.ics"

TEAMS = ["Finnland", "Schweiz", "Norwegen", "Lettland", "Deutschland", "Slowakei",
         "Tschechien", "Schweden", "Slowenien", "Singapur", "Thailand", "Estland",
         "Kanada", "Japan", "Philippinen", "Dänemark"]
MY_TEAM = "Schweiz"

# Aus den Fussnoten des offiziellen Spielplans: diese Teams spielen den
# Viertel-/Halbfinal in einem festen Zeitfenster, falls qualifiziert.
FIXED_SLOTS = {"QF1": "Finnland", "QF3": "Schweiz", "QF4": "Tschechien",
               "QF2": "Schweden", "SF1": "Finnland"}

WIKI_TITLE = "Unihockey-Weltmeisterschaft_2026"
SRF_TV = {1: "TV: SRF info ab 17:50 Uhr", 10: "TV: SRF zwei ab 13:45 Uhr",
          17: "TV: SRF zwei ab 15:45 Uhr"}


# --------------------------------------------------------------------------
# Daten holen
# --------------------------------------------------------------------------
def fetch_wikipedia_text():
    url = ("https://de.wikipedia.org/w/api.php?action=parse&format=json"
           "&formatversion=2&prop=text&redirects=1&page="
           + urllib.parse.quote(WIKI_TITLE))
    req = urllib.request.Request(url, headers={
        "User-Agent": "wm2026-kalender/1.0 (privater Kalender, GitHub Actions)"})
    with urllib.request.urlopen(req, timeout=30) as r:
        data = json.load(r)
    raw = data["parse"]["text"]
    raw = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", raw, flags=re.S)
    raw = re.sub(r"<[^>]+>", " ", raw)
    text = html.unescape(raw).replace("\xa0", " ")
    return re.sub(r"\s+", " ", text)


DATE_RE = re.compile(r"\b(\d{1,2})\.\s*Dezember\s*2026,?\s*(?:um\s*)?(\d{1,2})[:.](\d{2})")
SCORE_RE = re.compile(r"(?<![\d(,])(\d{1,2})\s*:\s*(\d{1,2})(?![\d)])")
TEAM_RE = re.compile("|".join(sorted(TEAMS, key=len, reverse=True)))


def parse_wiki(text):
    """Liefert {(tag, 'HH:MM'): {'teams': [a, b], 'score': (x, y) | None}}."""
    found = {}
    hits = list(DATE_RE.finditer(text))
    for i, m in enumerate(hits):
        end = hits[i + 1].start() if i + 1 < len(hits) else len(text)
        seg = text[m.end():min(end, m.end() + 400)]
        seg = re.sub(r"^\s*Uhr\s*(OEZ|EET|MEZ)?", "", seg)
        teams = []
        for t in TEAM_RE.findall(seg):
            if t not in teams:
                teams.append(t)
            if len(teams) == 2:
                break
        if len(teams) < 2:
            continue
        # Resultat: erstes x:y vor der ersten Klammer (Drittelresultate)
        head = seg.split("(")[0]
        s = SCORE_RE.search(head)
        score = (int(s.group(1)), int(s.group(2))) if s else None
        key = (int(m.group(1)), f"{int(m.group(2)):02d}:{m.group(3)}")
        found[key] = {"teams": teams, "score": score}
    return found


# --------------------------------------------------------------------------
# Tabellen und Platzhalter
# --------------------------------------------------------------------------
def group_table(group, matches):
    games = [m for m in matches if m["code"] == "G" and m["group"] == group]
    if any(m.get("score") is None for m in games):
        return None  # Gruppe noch nicht fertig
    teams = sorted({m["home"] for m in games} | {m["away"] for m in games})

    def stats(subset, among):
        s = {t: [0, 0, 0] for t in among}  # Punkte, Tordifferenz, Tore
        for m in subset:
            a, b = m["home"], m["away"]
            if a not in among or b not in among:
                continue
            x, y = m["score"]
            s[a][1] += x - y; s[a][2] += x
            s[b][1] += y - x; s[b][2] += y
            if x > y: s[a][0] += 2
            elif y > x: s[b][0] += 2
            else: s[a][0] += 1; s[b][0] += 1
        return s

    total = stats(games, teams)

    def key(t):
        tied = [u for u in teams if total[u][0] == total[t][0]]
        h2h = stats(games, tied)[t]
        return (total[t][0], h2h[0], h2h[1], h2h[2], total[t][1], total[t][2])

    return sorted(teams, key=key, reverse=True)


def winner_loser(m):
    if not m.get("home") or not m.get("away") or m.get("score") is None:
        return None, None
    x, y = m["score"]
    if x == y:
        return None, None  # Penaltyschiessen nicht erkennbar -> overrides.json
    return (m["home"], m["away"]) if x > y else (m["away"], m["home"])


def resolve(matches):
    by_code = {m["code"]: m for m in matches if m["code"] != "G"}
    tables = {g: group_table(g, matches) for g in "ABCD"}

    def ref(r):
        if r is None:
            return None
        if r in TEAMS:
            return r
        if re.fullmatch(r"[ABCD][1-4]", r):
            t = tables[r[0]]
            return t[int(r[1]) - 1] if t else None
        kind, code = r.split(":")
        w, l = winner_loser(by_code[code])
        return w if kind == "W" else l

    # Mehrfach durchlaufen, damit Folgerunden nachziehen
    for _ in range(6):
        for m in matches:
            if m["code"] == "G":
                continue
            for side in ("home", "away"):
                src = m.get(side + "_src")
                if src and not (m.get(side) in TEAMS):
                    m[side] = ref(src)
            # Fixe Zeitfenster (Fussnoten): Team einsetzen, wenn direkt qualifiziert
            fixed = FIXED_SLOTS.get(m["code"])
            if fixed and m["code"].startswith("QF") and not m.get("home"):
                top = [t for g in "ABCD" if tables[g] for t in tables[g][:2]]
                if fixed in top:
                    m["home"] = fixed


# --------------------------------------------------------------------------
# Kalender
# --------------------------------------------------------------------------
def esc(s):
    return s.replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")


def fold(line):
    b = line.encode()
    if len(b) <= 74:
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
    if not src:
        return "?"
    if re.fullmatch(r"[ABCD][1-4]", src):
        return f"{src[1]}. Gr. {src[0]}"
    kind, code = src.split(":")
    names = {"P13A": "13–16 #1", "P13B": "13–16 #2", "P9A": "9–12 #1",
             "P9B": "9–12 #2", "P5A": "5–8 #1", "P5B": "5–8 #2"}
    return ("Sieger " if kind == "W" else "Verlierer ") + names.get(code, code)


def write_ics(matches, tz_offset):
    now = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    L = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//wm2026-kalender//DE",
         "CALSCALE:GREGORIAN", "METHOD:PUBLISH",
         "X-WR-CALNAME:Unihockey-WM 2026 Tampere", "X-WR-TIMEZONE:Europe/Zurich",
         "REFRESH-INTERVAL;VALUE=DURATION:PT30M", "X-PUBLISHED-TTL:PT30M"]
    for m in matches:
        local = datetime(2026, 12, m["day"], *map(int, m["time"].split(":")))
        start = local - timedelta(hours=tz_offset)
        ch = local - timedelta(hours=tz_offset - 1)
        a, b = m.get("home"), m.get("away")
        if m["code"] == "G":
            name = f"{a} – {b} (Gruppe {m['group']})"
        else:
            sa = a or pretty(m.get("home_src"))
            sb = b or pretty(m.get("away_src"))
            name = f"{m['label']}: {sa} – {sb}"
        if m.get("score") and a and b:
            name += f"  {m['score'][0]}:{m['score'][1]}"
        swiss = MY_TEAM in (a, b)
        icon = "🇨🇭 " if swiss else "🏑 "
        desc = [f"Lokalzeit Tampere {m['time']} (CH {ch:%H:%M})"]
        if m["id"] in SRF_TV: desc.append(SRF_TV[m["id"]])
        if m.get("note"): desc.append(m["note"])
        desc.append("Automatisch aktualisiert. Änderungen vorbehalten.")
        L += ["BEGIN:VEVENT", f"UID:wfc2026-{m['id']:02d}@wm2026-kalender",
              f"DTSTAMP:{now}", f"LAST-MODIFIED:{now}",
              f"SEQUENCE:{max(0, int((datetime.now(timezone.utc) - datetime(2026, 12, 1, tzinfo=timezone.utc)).total_seconds() // 60))}",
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
                else fetch_wikipedia_text())
        wiki = parse_wiki(text)
        print(f"Wikipedia: {len(wiki)} Spiele erkannt.")
    except Exception as e:  # Netz/Format-Probleme dürfen nichts kaputt machen
        print(f"Wikipedia nicht verfügbar: {e}", file=sys.stderr)
        wiki = {}
    for m in matches:
        w = wiki.get((m["day"], m["time"]))
        if not w:
            continue
        ta, tb = w["teams"]
        sc = w["score"]
        if m["code"] == "G":
            if {ta, tb} != {m["home"], m["away"]}:
                continue
        else:
            m["home"], m["away"] = ta, tb
        if sc:
            m["score"] = sc if ta == m["home"] else (sc[1], sc[0])

    # 2) Manuelle Korrekturen
    ov_path = ROOT / "overrides.json"
    ov = json.loads(ov_path.read_text(encoding="utf-8")) if ov_path.exists() else {}
    for sid, o in ov.get("matches", {}).items():
        m = next((x for x in matches if str(x["id"]) == sid), None)
        if not m:
            continue
        if "teams" in o: m["home"], m["away"] = o["teams"]
        if "score" in o:
            x, y = re.split(r"\s*:\s*", o["score"])
            m["score"] = (int(x), int(y))
        if "time" in o: m["time"] = o["time"]
        if "day" in o: m["day"] = int(o["day"])
        if "note" in o: m["note"] = o["note"]

    resolve(matches)
    write_ics(matches, sched.get("tz_offset_hours", 2))


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else None)

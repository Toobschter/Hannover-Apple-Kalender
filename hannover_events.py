"""Erzeugt einen Kalender (docs/hannover.ics) mit Hannover-Events.

- Feste Termine stehen unten in FESTE_EVENTS (hier selbst ergänzbar).
- Ticketmaster-Konzerte werden nur geholt, wenn ein API-Key vorhanden ist.
"""
import hashlib
import json
import os
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone

# ---------------------------------------------------------------
# FESTE TERMINE: (Titel, Start, Ende, Ort, Link)
# Ende ist der LETZTE Tag der Veranstaltung (einschließlich).
# Weitere Zeilen einfach nach demselben Muster hinzufügen.
# ---------------------------------------------------------------
FESTE_EVENTS = [
    # --- Messen auf dem Messegelände Hannover 2027 ---
    ("ABF Hannover 2027", date(2027, 2, 10), date(2027, 2, 14),
     "Messegelände Hannover", "https://www.messe.de"),
    ("B.I.G. Hannover 2027 (Bauen, Interieur, Garten)", date(2027, 2, 10), date(2027, 2, 14),
     "Messegelände Hannover", "https://www.messe.de"),
    ("Passion Pferd 2027", date(2027, 2, 10), date(2027, 2, 14),
     "Messegelände Hannover", "https://www.messe.de"),
    ("didacta 2027 (Bildungsmesse)", date(2027, 2, 23), date(2027, 2, 27),
     "Messegelände Hannover", "https://www.messe.de"),
    ("DSEI Germany 2027 (Verteidigung, nur Fachbesucher)", date(2027, 3, 9), date(2027, 3, 12),
     "Messegelände Hannover", "https://www.dsei-germany.com"),
    ("HANNOVER MESSE 2027", date(2027, 4, 5), date(2027, 4, 8),
     "Messegelände Hannover", "https://www.hannovermesse.de"),
    ("LIGNA 2027 (Holzbearbeitung)", date(2027, 5, 10), date(2027, 5, 14),
     "Messegelände Hannover", "https://www.messe.de"),
    ("ITMA 2027 (Textilmaschinen)", date(2027, 9, 16), date(2027, 9, 22),
     "Messegelände Hannover", "https://www.messe.de"),
    ("infa 2027 (Erlebnis- und Einkaufsmesse)", date(2027, 10, 16), date(2027, 10, 24),
     "Messegelände Hannover", "https://www.meine-infa.de"),
    ("AGRITECHNICA 2027 (Landtechnik)", date(2027, 11, 14), date(2027, 11, 20),
     "Messegelände Hannover", "https://www.agritechnica.com"),
    # --- Stadtfeste ---
    ("Maschseefest 2027", date(2027, 7, 28), date(2027, 8, 15),
     "Maschsee, Hannover", "https://www.maschseefest.de"),
    # ("Weihnachtsmarkt Hannover 2027", date(2027, 11, 24), date(2027, 12, 22),
    #  "Altstadt Hannover", "https://www.hannover.de"),  # Termine prüfen!
]


def ics_text(s):
    """Sonderzeichen für das ICS-Format maskieren."""
    return (str(s).replace("\\", "\\\\").replace(";", "\\;")
            .replace(",", "\\,").replace("\n", "\\n"))


def stamp():
    return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")


def ganztag_event(uid, titel, start, ende, ort, link):
    return [
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"DTSTAMP:{stamp()}",
        f"DTSTART;VALUE=DATE:{start:%Y%m%d}",
        f"DTEND;VALUE=DATE:{ende + timedelta(days=1):%Y%m%d}",
        f"SUMMARY:{ics_text(titel)}",
        f"LOCATION:{ics_text(ort)}",
        f"URL:{link}",
        "END:VEVENT",
    ]


def zeit_event(uid, titel, start_utc, ort, link):
    ende = start_utc + timedelta(hours=3)
    return [
        "BEGIN:VEVENT",
        f"UID:{uid}",
        f"DTSTAMP:{stamp()}",
        f"DTSTART:{start_utc:%Y%m%dT%H%M%SZ}",
        f"DTEND:{ende:%Y%m%dT%H%M%SZ}",
        f"SUMMARY:{ics_text(titel)}",
        f"LOCATION:{ics_text(ort)}",
        f"URL:{link}",
        "END:VEVENT",
    ]


def ticketmaster_events(api_key):
    zeilen, seite = [], 0
    while seite < 5:
        params = urllib.parse.urlencode({
            "apikey": api_key, "city": "Hannover", "countryCode": "DE",
            "size": 200, "page": seite, "sort": "date,asc", "locale": "*",
        })
        url = f"https://app.ticketmaster.com/discovery/v2/events.json?{params}"
        with urllib.request.urlopen(url, timeout=30) as r:
            daten = json.load(r)
        events = daten.get("_embedded", {}).get("events", [])
        for e in events:
            start = e.get("dates", {}).get("start", {}).get("dateTime")
            if not start:
                continue
            start_utc = datetime.strptime(start, "%Y-%m-%dT%H:%M:%SZ")
            venues = e.get("_embedded", {}).get("venues", [{}])
            ort = venues[0].get("name", "Hannover")
            zeilen += zeit_event(f"tm-{e['id']}@hannover-kalender",
                                 e["name"], start_utc, ort, e.get("url", ""))
        seite += 1
        if seite >= daten.get("page", {}).get("totalPages", 0):
            break
    return zeilen


def main():
    zeilen = [
        "BEGIN:VCALENDAR", "VERSION:2.0",
        "PRODID:-//Hannover Events//DE",
        "X-WR-CALNAME:Hannover Events",
        "X-WR-TIMEZONE:Europe/Berlin",
        "REFRESH-INTERVAL;VALUE=DURATION:PT12H",
    ]
    for titel, start, ende, ort, link in FESTE_EVENTS:
        uid = "fest-" + hashlib.md5(titel.encode("utf-8")).hexdigest()[:10] + "@hannover-kalender"
        zeilen += ganztag_event(uid, titel, start, ende, ort, link)

    key = os.environ.get("TM_API_KEY", "").strip()
    if key:
        try:
            zeilen += ticketmaster_events(key)
            print("Ticketmaster-Events geladen.")
        except Exception as fehler:
            print("Ticketmaster-Abruf fehlgeschlagen:", fehler)
    else:
        print("Kein TM_API_KEY gesetzt: nur feste Termine.")

    zeilen.append("END:VCALENDAR")
    os.makedirs("docs", exist_ok=True)
    with open("docs/hannover.ics", "w", encoding="utf-8", newline="") as f:
        f.write("\r\n".join(zeilen) + "\r\n")
    print("docs/hannover.ics geschrieben.")


if __name__ == "__main__":
    main()

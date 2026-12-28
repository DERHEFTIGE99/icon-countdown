"""Event-Countdown fuer das Spiel-Icon (Sink an Egg).

Aktuelles Event: ADMIN ABUSE, Start Di 29.12.2026 16:00 deutsche Zeit (15:00 UTC), Ende 19:00.
Gleiche Technik wie icon_countdown.py (Farm Aura), aber eigenes Spiel, eigene Bilder, eigener Workflow.
Berechnet aus der Uhrzeit, welches Countdown-Bild gerade dran ist, und setzt es per
Open Cloud als Place-Icon, falls es nicht schon gesetzt ist.

Ablauf (deutsche Zeit):
  vor Mo 28.12. 16:00: normales Icon
  volle Stunden: 24 HOURS ... 1 HOUR, dann Di 15:30 30 MINUTES, 15:45 15 MINUTES,
  15:55 5 MINUTES, 16:00-19:00 NOW, danach wieder das normale Icon.
"""
import json
import math
import os
import sys
import time
import urllib.error
import urllib.request
import uuid
from datetime import datetime, timezone

PLACE_ID = "72098120726883"
EVENT_START = datetime(2026, 12, 29, 15, 0, 0, tzinfo=timezone.utc)  # Di 29.12. 16:00 deutsche Zeit
NOW_DURATION = 3 * 3600          # "NOW" so lange wie das Event (3 Stunden)
MAX_HOURS = 24                   # Countdown beginnt 24 h vorher
ORIGINAL_ICON = "104869326634071"  # normales Icon (ICON_FINAL, OpenUse - Pflicht fuer Icons!)

ICONS = {
    "24H": "116541494757763", "23H": "110972063179383", "22H": "90931173412782",
    "21H": "113612009461148", "20H": "128267403711783", "19H": "121438679499189",
    "18H": "114765011196543", "17H": "91132501905609", "16H": "140450127629655",
    "15H": "75727574066824", "14H": "101268920359779", "13H": "118477876322638",
    "12H": "118427069677585", "11H": "121362617332707", "10H": "85269581229711",
    "9H": "140136549144957", "8H": "119557937876845", "7H": "88654189198029",
    "6H": "98831850823749", "5H": "111545861409019", "4H": "124408042868069",
    "3H": "76471537854003", "2H": "87585734929689", "1H": "120588985105356",
    "30M": "138034562643438", "15M": "110516112469260", "5M": "124219276002420",
    "NOW": "132416567024724", "ORIGINAL": ORIGINAL_ICON, "BEFORE": ORIGINAL_ICON,
}

API = "https://apis.roblox.com/assets/v1/assets/" + PLACE_ID
EARLY = 0  # Sekunden Toleranz (0 = Wechsel exakt zur vollen Stunde)
# Dauerlauf max. 5,5 h (GitHub-Limit pro Job: 6 h); per LOOP_MINUTES kuerzer zum Testen
LOOP_SECONDS = int(os.environ.get("LOOP_MINUTES") or 330) * 60
LEAD = 60  # Sekunden frueher wechseln: Roblox braucht ~30-90 s, bis das neue Icon ueberall sichtbar ist


def now() -> float:
    """'Countdown-Uhr': LEAD Sekunden vor der echten Zeit."""
    return time.time() + LEAD


def stage_at(t: float) -> str:
    r = EVENT_START.timestamp() - t  # Sekunden bis Eventstart
    if r <= -NOW_DURATION:
        return "ORIGINAL"
    if r <= 0:
        return "NOW"
    if r <= 5 * 60:
        return "5M"
    if r <= 15 * 60:
        return "15M"
    if r <= 30 * 60:
        return "30M"
    if r > MAX_HOURS * 3600:
        return "BEFORE"  # Countdown hat noch nicht begonnen: normales Icon
    hours = math.ceil((r - EARLY) / 3600)
    return f"{max(1, min(MAX_HOURS, hours))}H"


def next_change(t: float) -> float:
    """Zeitpunkt des naechsten Stufenwechsels (Sekunden-Suche, max. 2 h voraus)."""
    cur = stage_at(t)
    step = int(t) + 1
    while step < t + 7200:
        if stage_at(step) != cur:
            return step
        step += 1
    return t + 7200


def api_key() -> str:
    key = os.environ.get("ROBLOX_API_KEY", "").strip()
    if not key:
        sys.exit("ROBLOX_API_KEY fehlt (GitHub Secret anlegen).")
    return key


def current_icon() -> str:
    key = api_key()
    print(f"Key: Laenge {len(key)} Zeichen")
    req = urllib.request.Request(API + "?readMask=icon", headers={"x-api-key": key})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            data = json.load(resp)
    except urllib.error.HTTPError as e:
        sys.exit(f"GET fehlgeschlagen: {e.code} {e.read().decode()[:500]}")
    return data.get("icon", "").replace("assets/", "")


def operation_result(op_path: str) -> str:
    """Liest das Ergebnis der (asynchronen) PATCH-Operation - zeigt Fehler, die PATCH 200 verschweigt."""
    req = urllib.request.Request("https://apis.roblox.com/assets/v1/" + op_path, headers={"x-api-key": api_key()})
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            return resp.read().decode()[:500]
    except urllib.error.HTTPError as e:
        return f"{e.code} {e.read().decode()[:300]}"


LAST_OP = ""
LAST_OK = True


def set_icon(asset_id: str) -> None:
    global LAST_OP
    # Update Asset verlangt multipart/form-data mit dem Feld "request" (ohne fileContent!)
    boundary = uuid.uuid4().hex
    payload = json.dumps({"assetId": PLACE_ID, "icon": f"assets/{asset_id}"})
    body = (
        f"--{boundary}\r\n"
        'Content-Disposition: form-data; name="request"\r\n'
        "Content-Type: application/json\r\n\r\n"
        f"{payload}\r\n--{boundary}--\r\n"
    ).encode()
    req = urllib.request.Request(
        API + "?updateMask=icon", data=body, method="PATCH",
        headers={"x-api-key": api_key(), "Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    try:
        with urllib.request.urlopen(req, timeout=30) as resp:
            text = resp.read().decode()[:300]
            print("PATCH", resp.status, text)
            try:
                LAST_OP = json.loads(text).get("path", "")
            except ValueError:
                LAST_OP = ""
    except urllib.error.HTTPError as e:
        sys.exit(f"PATCH fehlgeschlagen: {e.code} {e.read().decode()[:500]}")


def apply(dry: bool) -> str:
    global LAST_OK
    LAST_OK = True
    stage = stage_at(now())
    want = ICONS[stage]
    if dry:
        print(f"[dry-run] Stufe {stage} -> assets/{want}")
        return stage
    if stage == "BEFORE":
        # Countdown hat noch nicht begonnen: Icon NICHT anfassen (der User darf es bis dahin frei aendern)
        print("Stufe BEFORE: Countdown beginnt erst", EVENT_START.strftime("%d.%m. %H:%M UTC"), "- 24 h vorher; Icon bleibt unberuehrt.")
        return stage
    have = current_icon()
    if have == want:
        print(f"Stufe {stage}: Icon ist schon gesetzt ({want}).")
    else:
        print(f"Stufe {stage}: setze Icon {have} -> {want}")
        set_icon(want)
        time.sleep(10)  # PATCH ist asynchron: kurz warten, dann nachlesen
        check = current_icon()
        if check != want:  # beim Boss-Event: PATCH 200, aber Icon blieb -> 2. Versuch nach 20 s
            time.sleep(20)
            check = current_icon()
        LAST_OK = check == want
        print("Kontrolle:", "OK, Icon ist gesetzt" if LAST_OK else f"Roblox meldet noch {check}")
        if not LAST_OK and LAST_OP:
            print("Operation:", operation_result(LAST_OP))
    return stage


def write_output(line: str) -> None:
    with open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a") as fh:
        fh.write(line + "\n")


def run_loop(dry: bool) -> None:
    """Bleibt bis zu LOOP_SECONDS wach und setzt jeden Wechsel selbst.
    Danach meldet es 'restart=true', damit der Workflow sich neu startet
    (GitHub-Cron ist bei neuen Repos unzuverlaessig)."""
    start = now()
    fails = 0
    while True:
        try:
            stage = apply(dry)
        except (SystemExit, Exception) as e:  # einzelner API-/Netzfehler: kurz warten, nochmal
            print("Fehler:", e, "- neuer Versuch in 60 s", flush=True)
            time.sleep(60)
            continue
        if stage == "ORIGINAL" and not LAST_OK and fails < 15:
            # Original-Icon kam nicht an (Boss-Event 25.11.!) -> NICHT abschalten, nochmal versuchen
            fails += 1
            print(f"Original-Icon nicht bestaetigt - Versuch {fails}/15, neuer Versuch in 120 s", flush=True)
            time.sleep(120)
            continue
        if stage == "ORIGINAL":  # Event + NOW vorbei, Original-Icon ist wieder drin
            print("FERTIG" if LAST_OK else "FERTIG (Original-Icon NICHT bestaetigt - bitte von Hand pruefen!)")
            write_output("finished=true")
            return
        nxt = next_change(now())
        if not LAST_OK and not dry:
            # Stufe kam nicht an -> nicht bis zum naechsten Wechsel (bis zu 1 h) warten, in 60 s nochmal
            print("Icon nicht bestaetigt - neuer Versuch in 60 s", flush=True)
            nxt = min(nxt, now() + 60)
        if nxt - start > LOOP_SECONDS:
            # naechster Wechsel liegt hinter diesem Lauf: bis zum Ende des Fensters schlafen, DANN neu starten
            # (sonst startet er sich in der BEFORE-Phase sofort und endlos neu)
            rest = start + LOOP_SECONDS - now()
            if rest > 0:
                print(f"Naechster Wechsel erst {datetime.fromtimestamp(nxt, timezone.utc):%d.%m. %H:%M} UTC - schlafe {int(rest)} s bis zum Neustart.", flush=True)
                time.sleep(rest)
            print("Laufzeit fast um - starte neuen Lauf.")
            write_output("restart=true")
            return
        wait = max(1, nxt - now() + 2)
        print(f"Naechster Wechsel in {int(wait)} s ({datetime.fromtimestamp(nxt, timezone.utc):%H:%M:%S} UTC).", flush=True)
        time.sleep(wait)


def test_icons(stages) -> None:
    """Setzt jede Stufe einmal echt (prueft Open Use / Freigabe) und geht danach aufs Original zurueck."""
    bad = []
    for st in stages:
        want = ICONS[st]
        set_icon(want)
        ok = False
        for _ in range(8):
            time.sleep(4)
            res = operation_result(LAST_OP) if LAST_OP else ""
            if '"done":true' in res.replace(" ", ""):
                ok = '"error"' not in res
                break
        print(f"TEST {st} ({want}):", "OK" if ok else "FEHLER " + res[:300], flush=True)
        if not ok:
            bad.append(st)
    set_icon(ORIGINAL_ICON)
    time.sleep(12)
    back = current_icon() == ORIGINAL_ICON
    print("Zurueck aufs Original:", "OK" if back else "NEIN - bitte pruefen")
    print("ERGEBNIS:", "ALLES OK" if not bad and back else f"FEHLER bei {bad}")


def main() -> None:
    dry = "--dry-run" in sys.argv
    if "--check" in sys.argv:  # nur lesen: gilt der Key noch, welches Icon ist gesetzt?
        print("Aktuelles Icon:", current_icon())
        return
    if "--test-icons" in sys.argv:
        test_icons(["24H"])  # nur die erste Stufe: falsche Zeiten (5 MINUTES, NOW) sollen nie live zu sehen sein
        return
    if "--table" in sys.argv:  # Kontrolle: alle Wechselzeiten ausgeben
        t = EVENT_START.timestamp() - (MAX_HOURS + 1) * 3600
        end = EVENT_START.timestamp() + NOW_DURATION + 60
        while t < end:
            n = next_change(t)
            print(datetime.fromtimestamp(n, timezone.utc).strftime("%d.%m. %H:%M:%S UTC"), "->", stage_at(n))
            t = n
        return

    if "--loop" in sys.argv:
        run_loop(dry)
        return

    stage = apply(dry)
    # Steht ein Wechsel in den naechsten ~10 Minuten an? Dann bis dahin warten
    # und direkt umstellen (GitHub-Cron ist sonst ungenau).
    nxt = next_change(now())
    wait = nxt - now()
    if 0 < wait <= 600 and stage != "ORIGINAL":
        print(f"Naechster Wechsel in {int(wait)} s - warte.")
        time.sleep(wait + 2)
        apply(dry)

    if stage == "ORIGINAL" and LAST_OK and time.time() > EVENT_START.timestamp() + NOW_DURATION + 900:
        print("FERTIG")  # Signal fuer den Workflow, sich selbst abzuschalten
        with open(os.environ.get("GITHUB_OUTPUT", os.devnull), "a") as fh:
            fh.write("finished=true\n")


if __name__ == "__main__":
    main()

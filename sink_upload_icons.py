"""Laedt sink_icons/*.png als Bilder der Gruppe hoch (Icons muessen demselben Besitzer gehoeren wie das Spiel, OpenUse)."""
import json, os, time, urllib.error, urllib.request, uuid
from concurrent.futures import ThreadPoolExecutor

GROUP = "960447531"
KEY = os.environ["ROBLOX_API_KEY"].strip()
BASE = "https://apis.roblox.com/assets/v1/"


def call(req):
    for wait in (3, 6, 12, 20, 0):
        try:
            with urllib.request.urlopen(req, timeout=40) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            text = e.read().decode()[:300]
            if e.code not in (429, 500, 502, 503) or not wait:
                return {"error": f"{e.code} {text}"}
            time.sleep(wait)


def upload(name):
    b = uuid.uuid4().hex
    meta = json.dumps({"assetType": "Image", "displayName": f"Icon {name}", "description": "Game icon",
                       "creationContext": {"creator": {"groupId": GROUP}, "assetPrivacy": "OpenUse"}})
    png = open(f"sink_icons/{name}.png", "rb").read()
    body = (f'--{b}\r\nContent-Disposition: form-data; name="request"\r\nContent-Type: application/json\r\n\r\n{meta}\r\n'
            f'--{b}\r\nContent-Disposition: form-data; name="fileContent"; filename="{name}.png"\r\nContent-Type: image/png\r\n\r\n').encode() + png + f"\r\n--{b}--\r\n".encode()
    r = call(urllib.request.Request(BASE + "assets", data=body, method="POST",
                                    headers={"x-api-key": KEY, "Content-Type": f"multipart/form-data; boundary={b}"}))
    if "error" in r:
        return name, None, r["error"]
    for _ in range(15):
        time.sleep(2)
        o = call(urllib.request.Request(BASE + r["path"], headers={"x-api-key": KEY}))
        if o.get("done"):
            a = o.get("response", {})
            return name, a.get("assetId"), a.get("moderationResult", {}).get("moderationState") or str(o)[:200]
    return name, None, "Zeit um: " + r["path"]


names = os.environ.get("ONLY", "").split(",") if os.environ.get("ONLY") else sorted(f[:-4] for f in os.listdir("sink_icons"))
with ThreadPoolExecutor(6) as ex:
    res = list(ex.map(upload, names))
for n, i, s in res:
    print("BILD", n, i, s)
print("IDS " + json.dumps({n: i for n, i, _ in res if i}))

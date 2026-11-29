"""Holt die Besucherzahlen von GoatCounter und speichert sie verschluesselt.

Benoetigt die GitHub-Secrets GOATCOUNTER_TOKEN und STATISTIK_PASSWORT.
Die Datei statistik/daten.json kann nur mit dem Passwort gelesen werden.
"""
import base64
import datetime as dt
import json
import os
import time
import urllib.parse
import urllib.request

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from cryptography.hazmat.primitives.kdf.pbkdf2 import PBKDF2HMAC

SITE = "https://tgn-app.goatcounter.com/api/v0"
START = "2026-11-29T00:00:00Z"  # Tag, an dem der Zaehler eingebaut wurde
TOKEN = os.environ["GOATCOUNTER_TOKEN"].strip()
PASSWORD = os.environ["STATISTIK_PASSWORT"]


def api(path, **params):
    url = f"{SITE}{path}?{urllib.parse.urlencode(params)}"
    req = urllib.request.Request(url, headers={
        "Authorization": f"Bearer {TOKEN}",
        "Content-Type": "application/json",
    })
    for attempt in range(4):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                time.sleep(0.4)  # GoatCounter erlaubt 4 Anfragen pro Sekunde
                return json.load(r)
        except urllib.error.HTTPError as e:
            if e.code == 429 and attempt < 3:
                time.sleep(3)
                continue
            body = e.read().decode("utf-8", "replace")[:300]
            print(f"FEHLER {e.code} bei {path}: {body}")
            raise


now = dt.datetime.now(dt.timezone.utc).replace(minute=0, second=0, microsecond=0)
end = (now + dt.timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%SZ")
last30 = max(dt.datetime.fromisoformat(START.replace("Z", "+00:00")),
             now - dt.timedelta(days=30)).strftime("%Y-%m-%dT%H:%M:%SZ")

total = api("/stats/total", start=START, end=end)
daily = api("/stats/total", start=last30, end=end)

lists = {}
for page in ("locations", "systems", "browsers", "sizes", "toprefs"):
    try:
        lists[page] = api(f"/stats/{page}", start=START, end=end, limit=10).get("stats", [])
    except Exception as e:  # eine fehlende Liste soll die Seite nicht kaputt machen
        print(f"{page}: {e}")
        lists[page] = []

data = {
    "stand": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
    "seit": START[:10],
    "insgesamt": total.get("total", 0),
    "tage": [
        {"tag": s.get("day"), "besucher": s.get("daily", 0), "stunden": s.get("hourly") or []}
        for s in daily.get("stats", [])
    ],
    "listen": {k: [{"id": x.get("id"), "name": x.get("name"), "anzahl": x.get("count", 0)} for x in v]
               for k, v in lists.items()},
}

salt, iv = os.urandom(16), os.urandom(12)
key = PBKDF2HMAC(algorithm=hashes.SHA256(), length=32, salt=salt, iterations=250_000).derive(PASSWORD.encode())
cipher = AESGCM(key).encrypt(iv, json.dumps(data, ensure_ascii=False).encode(), None)

os.makedirs("statistik", exist_ok=True)
with open("statistik/daten.json", "w") as f:
    json.dump({
        "salt": base64.b64encode(salt).decode(),
        "iv": base64.b64encode(iv).decode(),
        "daten": base64.b64encode(cipher).decode(),
    }, f)
print("Gespeichert:", data["stand"], "insgesamt", data["insgesamt"])

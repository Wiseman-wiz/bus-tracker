import json, os, urllib.request, urllib.error
from datetime import datetime, timedelta, timezone

DATES = ["2027-01-02", "2027-01-03", "2027-01-04"]
LINERS = ["alps", "dltb"]
BICOL = {"bulan","daet","donsol","donsol, sorsogon","goa","gubat",
         "guinobatan","iriga","lagonoy","legazpi","matnog","naga",
         "polangui","sorsogon","sta. magdalena sorsogon","tabaco",
         "pili","daraga","ligao","libmanan","masbate","virac","labo"}
NTFY = os.environ.get("NTFY_TOPIC")
SEEN = "seen.json"

def fetch(liner, d):
    url = (f"https://easybus.ph/api/v2/trips?liner_name={liner}"
           f"&date={d}T00:00:00.000Z&hide_full=true")
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    try:
        with urllib.request.urlopen(req, timeout=20) as r:
            data = json.loads(r.read())
    except urllib.error.HTTPError as e:
        if e.code == 404:
            return None  # not open for booking yet
        raise
    return data if isinstance(data, list) else None

seen = set(json.load(open(SEEN))) if os.path.exists(SEEN) else set()
new = []
for liner in LINERS:
    for d in DATES:
        trips = fetch(liner, d)
        if trips is None:
            print(f"{liner} {d}: not open yet")
            continue
        hits = [t for t in trips
                if t.get("origin", "").lower() in BICOL
                and t.get("active") and t.get("isAvailableOnline")
                and f"{d}T00:00:00.000Z" not in t.get("disabled_online_dates", [])
                and f"{d}T00:00:00.000Z" not in t.get("disabled_dates", [])]
        print(f"{liner} {d}: {len(trips)} trips, {len(hits)} from Bicol")
        print("   origins:", sorted({t.get("origin","") for t in trips}))
        for t in hits:
            tm = datetime.fromisoformat(t["time"].replace("Z", "+00:00")) + timedelta(hours=8)
            key = f'{t["_id"]}|{d}'
            line = f'{liner.upper()} {d} {t["origin"]} -> {t["destination"]} {tm:%H:%M} P{t.get("fare")}'
            print("  ", line)
            if key not in seen:
                seen.add(key)
                new.append(line)
now = datetime.now(timezone.utc) + timedelta(hours=8)
hb = f"hb|{now:%Y-%m-%d}"
if now.hour >= 8 and hb not in seen:
    seen.add(hb)
    new.insert(0, "Tracker still running. Checked all dates.")
json.dump(sorted(seen), open(SEEN, "w"))
if new and NTFY:
    urllib.request.urlopen(urllib.request.Request(
        f"https://ntfy.sh/{NTFY}", data="\n".join(new).encode(), method="POST"))
    print("sent alert")

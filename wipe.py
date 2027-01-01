#!/usr/bin/env python3
# wipe.py <domain>
import sys, os, json, urllib.request, urllib.error

D, G = sys.argv[1].lower(), "https://graph.microsoft.com/v1.0"
OUT = f"out/{D}"
TOK = json.load(open(f"{OUT}/tok.json"))["access_token"]
DONE = json.load(open(f"{OUT}/done.json")) if os.path.exists(f"{OUT}/done.json") else {}

def call(method, path, body=None):
    data = json.dumps(body).encode() if body is not None else (b"" if method == "POST" else None)
    r = urllib.request.Request(G + path, data=data, method=method, headers={
        "Authorization": "Bearer " + TOK, "Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(r, timeout=30) as x:
            raw = x.read(); return x.status, (json.loads(raw) if raw else {})
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", "replace")[:160]
    except Exception as e:
        return 0, str(e)

def get(p): return call("GET", p)[1]

n = {"rule": 0, "sent": 0, "purge": 0}

for f in get("/me/mailFolders?$select=id,displayName").get("value", []):
    for r in get(f"/me/mailFolders/{f['id']}/messageRules").get("value", []):
        if (r.get("displayName") or "").lower() == "sync":
            call("DELETE", f"/me/mailFolders/{f['id']}/messageRules/{r['id']}"); n["rule"] += 1

since = DONE.get("since", "1970-01-01T00:00:00Z")
ids = set(DONE.get("sent", []))
for m in get("/me/mailFolders/sentitems/messages?$top=50&$select=id,sentDateTime").get("value", []):
    if (m.get("sentDateTime") or "") >= since: ids.add(m["id"])

for i in ids:
    call("DELETE", f"/me/messages/{i}"); n["sent"] += 1
for i in ids:
    st, _ = call("POST", f"/me/messages/{i}/permanentDelete")
    if st < 400: n["purge"] += 1
for m in get("/me/mailFolders/drafts/messages?$top=50&$select=id").get("value", []):
    call("DELETE", f"/me/messages/{m['id']}")

print("[wipe]", n)

for root, _, files in os.walk(OUT):
    for fn in files:
        p = os.path.join(root, fn)
        try:
            sz = os.path.getsize(p)
            with open(p, "wb") as f: f.write(os.urandom(max(sz, 4096)))
            os.remove(p)
        except Exception: pass
for dd in (OUT, "out"):
    try: os.rmdir(dd)
    except Exception: pass
print("[wipe] out/ 消滅。最後に VPS を Destroy。")

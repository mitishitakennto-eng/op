#!/usr/bin/env python3
# r.py <domain> [seeduser...]  →  out/<domain>/env.json + logo.bin
import sys, os, json, re, ssl, time, urllib.request, urllib.parse

UA  = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36 Edg/131.0.0.0"}
CTX = ssl.create_default_context()

def http(url, data=None, hdr=None, t=20, tries=3):
    err = None
    for i in range(tries):
        h = dict(UA); h.update(hdr or {})
        try:
            with urllib.request.urlopen(urllib.request.Request(url, data=data, headers=h), timeout=t, context=CTX) as r:
                return r.read()
        except Exception as e:
            err = e; time.sleep(1.5 * (i + 1))
    raise err

def text(url, **k): return http(url, **k).decode("utf-8", "replace")

def dns(name, typ):
    want = {"MX": 15, "TXT": 16}[typ]
    try:
        j = json.loads(http(f"https://dns.google/resolve?name={urllib.parse.quote(name)}&type={typ}"))
        return [a["data"].strip('"') for a in j.get("Answer", []) if a.get("type") == want]
    except Exception:
        return []

def get_tenant(domain):
    try:
        j = json.loads(http(f"https://login.microsoftonline.com/{domain}/v2.0/.well-known/openid-configuration"))
        return j["token_endpoint"].split("/")[3]
    except Exception:
        return ""

def get_logo(tid, domain, out):
    logo = ""
    try:
        u = (f"https://login.microsoftonline.com/{tid}/oauth2/v2.0/authorize?client_id=d3590ed6-52b3-4102-aeff-aad2292ab01c"
             f"&response_type=code&redirect_uri=https%3A%2F%2Flocalhost&scope=openid&domain_hint={domain}")
        h = text(u)
        m = (re.search(r'"BannerLogo"\s*:\s*"([^"]+)"', h)
             or re.search(r'ext-banner-logo[^{]*\{[^}]*url\(\s*["\']?(https://[^)"\']+)', h))
        if m: logo = m.group(1).replace("\\u0026", "&")
    except Exception:
        pass
    if not logo:
        try:
            m = re.search(r'og:image[^>]*content=["\']([^"\']+)', text("https://" + domain + "/"))
            if m: logo = m.group(1)
        except Exception:
            pass
    if logo:
        try: open(os.path.join(out, "logo.bin"), "wb").write(http(logo))
        except Exception: logo = ""
    return logo

def subs(domain):
    try:
        arr = json.loads(text(f"https://crt.sh/?q=%25.{urllib.parse.quote(domain)}&output=json&exclude=expired", t=60))
        s = set()
        for c in arr:
            for n in str(c.get("name_value", "")).split("\n"): s.add(n.strip().lower())
        return sorted(x for x in s if x and "*" not in x)
    except Exception:
        return []

def user_exists(user):
    body = json.dumps({"username": user, "isOtherIdpSupported": True, "checkPhish": False, "copyPasteSupport": True}).encode()
    try:
        j = json.loads(http("https://login.microsoftonline.com/common/GetCredentialType", body, {"Content-Type": "application/json"}))
        return j.get("IfExistsResult") == 0
    except Exception:
        return False

HOT = re.compile(r"sso|vpn|mail|autodiscover|owa|remote|vdi|rdweb|gitlab|jenkins|jira|intranet|portal|adfs|login|auth|wiki|test|dev|api|mypage|career|recruit", re.I)

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("usage: python3 r.py <domain> [user...]"); sys.exit(1)
    d   = sys.argv[1].lower().strip()
    out = f"out/{d}"; os.makedirs(out, exist_ok=True)
    seeds = sys.argv[2:] or ["info", "sales", "it", "keiri"]
    tid = get_tenant(d)
    env = {"domain": d, "tid": tid, "logo": get_logo(tid or d, d, out),
           "mx": dns(d, "MX"), "dmarc": dns("_dmarc." + d, "TXT"),
           "spf": [t for t in dns(d, "TXT") if "v=spf1" in t],
           "subs": subs(d),
           "users": [f"{u}@{d}" for u in seeds if user_exists(f"{u}@{d}")]}
    env["hot"] = [x for x in env["subs"] if HOT.search(x)]
    json.dump(env, open(f"{out}/env.json", "w"), ensure_ascii=False, indent=1)
    print(json.dumps(env, ensure_ascii=False, indent=1))
    print(f"\n[+] {out}/env.json 保存。次: python3 dc.py {d} --client auto")

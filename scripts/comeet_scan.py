#!/usr/bin/env python3
"""Scan Comeet company career pages for relevant, recent positions in the Tel Aviv district.

Usage: python3 scripts/comeet_scan.py [companies.txt]   (one comeet.com/jobs/<slug>/<uid> URL per line)
Prints JSON lines: company, title, location, workplace, updated, age_days, url.
Comeet embeds all positions (with time_updated) in COMPANY_POSITIONS_DATA on the company page.
"""
import json, re, ssl, sys, urllib.request
from roles import track as role_track, JUNIOR, api_signal, is_lead
from datetime import datetime, timezone

# Data-leadership track (data quality / data operations / annotation / analytics team leads); NOT data engineering or infra/biz ops
CITIES = re.compile(r"tel[ -]?aviv|ramat[ -]?gan|givatayim|bnei[ -]?brak|holon|bat[ -]?yam|herzliyy?a|petah|petach|or yehuda|kiryat ono|rishon|yafo|jaffa", re.I)

def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    return urllib.request.urlopen(req, timeout=30, context=ssl.create_default_context()).read().decode("utf-8", "ignore")

def positions(url):
    t = fetch(url)
    key = "COMPANY_POSITIONS_DATA = "
    i = t.find(key)
    if i < 0:
        return []
    return json.JSONDecoder().raw_decode(t[i + len(key):])[0] or []

def main():
    path = sys.argv[1] if len(sys.argv) > 1 else "scripts/comeet_companies.txt"
    now = datetime.now(timezone.utc)
    st = {"source": "Comeet", "companies_ok": 0, "companies_failed": 0, "positions_listed": 0, "relevant": 0}
    for line in open(path):
        url = line.split("#")[0].strip()
        if not url:
            continue
        try:
            pos = positions(url)
            st["companies_ok"] += 1; st["positions_listed"] += len(pos)
        except Exception as e:
            st["companies_failed"] += 1
            print(json.dumps({"company_url": url, "error": str(e)[:100]})); continue
        for p in pos:
            loc = p.get("location") or {}
            locs = json.dumps(loc, ensure_ascii=False)
            title = p.get("name", "")
            track = role_track(title)
            if not track or not CITIES.search(locs):
                continue
            upd = p.get("time_updated") or ""
            try:
                age = (now - datetime.fromisoformat(upd.replace("Z", "+00:00"))).days
            except Exception:
                age = None
            try:
                import html as _h
                det = (p.get("custom_fields") or {}).get("details") or []
                desc = re.sub(r"\s+", " ", " ".join(_h.unescape(re.sub(r"<[^>]+>", " ", str(x.get("value") or ""))) for x in det))
            except Exception:
                desc = ""
            st["relevant"] += 1
            print(json.dumps({"desc": desc[:4000], "company": p.get("company_name"), "title": title, "track": track, "lead": is_lead(title), "api_signal": api_signal(desc), "junior_flag": bool(JUNIOR.search(title)),
                              "location": loc.get("name") if isinstance(loc, dict) else loc,
                              "workplace": p.get("workplace_type"), "updated": upd, "age_days": age,
                              "url": p.get("url_comeet_hosted_page")}, ensure_ascii=False))
    print("SOURCE_SUMMARY " + json.dumps(st), file=sys.stderr)

if __name__ == "__main__":
    main()

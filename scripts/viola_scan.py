#!/usr/bin/env python3
"""Scan the Viola Group job board (careers.viola-group.com, a Getro board) for relevant Tel Aviv-area jobs.

The /jobs page embeds results as __NEXT_DATA__ and supports ?q=<keywords> server-side. Each job has createdAt
(Getro's first-seen date, used as the posting date), locations, workMode and a source url.
Polite: one request every 10 seconds. Prints JSON lines: company, title, track, location, work_mode, age_days, url.
Usage: python3 scripts/viola_scan.py [max_age_days]
"""
import json, re, sys, time, urllib.parse, urllib.request
from datetime import datetime, timezone

BASE = "https://careers.viola-group.com/jobs?q="
QUERIES = ["technical support", "support engineer", "customer success engineer", "escalation engineer",
           "support team lead", "technical account manager", "solutions engineer", "implementation engineer",
           "data operations", "data quality", "data annotation", "analytics team lead"]
AREA = re.compile(r"tel[ -]?aviv|ramat[ -]?gan|herzliya|petah|givatayim|bnei[ -]?brak|holon|rishon|yafo|jaffa|or yehuda|israel", re.I)
ROLE = re.compile(r"support|success|escalation|solutions? engineer|implementation|integration|technical account|customer engineer|deployment|onboarding", re.I)
DATA_ROLE = re.compile(r"data[ -]?(operations?|ops|quality|annotation|labell?ing|services|delivery|governance)|analytics? (team|manager|lead)|annotation|labell?ing|kpi", re.I)
DATA_LEAD = re.compile(r"lead|manager|head|senior|director|supervisor", re.I)
EXCL = re.compile(r"data engineer|etl|mlops|devops|platform|software|backend|full[ -]?stack|scientist|researcher|bizops|sales ops|revops|marketing ops|student|intern|sales|account executive|recruiter|it support", re.I)
JUNIOR = re.compile(r"\b(junior|intern|student|entry|tier ?1)\b", re.I)

def page(url):
    t = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"}), timeout=40).read().decode("utf-8", "ignore")
    m = re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', t, re.S)
    return json.loads(m.group(1)) if m else {}

def jobs(d):
    out = []
    def walk(o):
        if isinstance(o, dict):
            if "title" in o and "organization" in o and "createdAt" in o:
                out.append(o); return
            for v in o.values(): walk(v)
        elif isinstance(o, list):
            for v in o: walk(v)
    walk(d); return out

def main(max_age=None):
    seen, now = set(), datetime.now(timezone.utc)
    st = {"source": "Viola", "queries_ok": 0, "queries_failed": 0, "jobs_seen": 0, "relevant": 0}
    for i, q in enumerate(QUERIES):
        if i: time.sleep(10)
        try:
            js = jobs(page(BASE + urllib.parse.quote_plus(q)))
            st["queries_ok"] += 1
        except Exception as e:
            st["queries_failed"] += 1
            print(json.dumps({"error": f"query '{q}' failed: {e}"[:150]}), file=sys.stderr); continue
        for j in js:
            if j["id"] in seen: continue
            seen.add(j["id"]); st["jobs_seen"] += 1
            title = j["title"]; locs = " ".join(j.get("searchableLocations") or []) + " " + " ".join(j.get("locations") or [])
            if not AREA.search(locs) or EXCL.search(title): continue
            track = "support" if ROLE.search(title) else ("data" if DATA_ROLE.search(title) and DATA_LEAD.search(title) else None)
            if not track: continue
            age = (now - datetime.fromtimestamp(int(j["createdAt"]), timezone.utc)).days
            if max_age is not None and age > max_age: continue
            st["relevant"] += 1
            print(json.dumps({"company": j["organization"]["name"], "title": title, "track": track,
                              "junior_flag": bool(JUNIOR.search(title)), "location": ", ".join(j.get("locations") or []),
                              "work_mode": j.get("workMode"), "seniority": j.get("seniority"), "age_days": age,
                              "url": j.get("url")}, ensure_ascii=False))
    print("SOURCE_SUMMARY " + json.dumps(st), file=sys.stderr)

if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else None)

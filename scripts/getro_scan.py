#!/usr/bin/env python3
"""Scan Getro-powered VC job boards (Viola, TLV Partners, Greenfield, ...) for relevant Tel Aviv-area jobs.

Boards are listed in scripts/getro_boards.txt ("<host> <label>"). Each /jobs?q=<keywords> page embeds its results as
__NEXT_DATA__ (20 per query) with createdAt (Getro's first-seen date, used as the posting date), locations, work mode and
the source career-page url. Besides printing relevant roles, the scan HARVESTS company boards: for every Israel-located job
whose source url is a Greenhouse / Lever / Ashby / Comeet page, the company is appended to scripts/ats_companies.txt or
scripts/comeet_companies.txt (no guessing needed). Polite: one request every 2 seconds per board (the boards ask for 1).

Prints JSON lines: board, company, title, track, location, work_mode, age_days, url.
SOURCE_SUMMARY lines (one per board, stderr) give the counts for the status email.
Usage: python3 scripts/getro_scan.py [max_age_days]
"""
import json, os, re, sys, time, urllib.parse, urllib.request
from datetime import datetime, timezone
sys.path.insert(0, os.path.dirname(__file__))
from roles import track as role_track, JUNIOR

BOARDS_FILE = "scripts/getro_boards.txt"
RELEVANT_QUERIES = ["technical support", "support engineer", "customer success", "escalation engineer", "support team lead",
                    "technical account manager", "solutions engineer", "implementation", "data operations", "data quality",
                    "data annotation", "analytics team lead"]
HARVEST_QUERIES = ["tel aviv", "israel", "engineer", "manager", "customer", "lead", "data"]
DELAY = 2
AREA = re.compile(r"tel[ -]?aviv|ramat[ -]?gan|herzliyy?a|petah|givatayim|bnei[ -]?brak|holon|rishon|yafo|jaffa|or yehuda|israel", re.I)
ATS_URL = [
    (re.compile(r"https?://(?:boards|job-boards)\.greenhouse\.io/([^/?#]+)"), "greenhouse"),
    (re.compile(r"https?://job-boards\.eu\.greenhouse\.io/([^/?#]+)"), "greenhouse-eu"),
    (re.compile(r"https?://jobs\.lever\.co/([^/?#]+)"), "lever"),
    (re.compile(r"https?://jobs\.eu\.lever\.co/([^/?#]+)"), "lever-eu"),
    (re.compile(r"https?://jobs\.ashbyhq\.com/([^/?#]+)"), "ashby"),
]
COMEET = re.compile(r"https?://www\.comeet\.com/jobs/([^/?#]+)/([^/?#]+)")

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

def read_lines(path):
    try:
        return {l.split("#")[0].strip() for l in open(path) if l.split("#")[0].strip()}
    except Exception:
        return set()

def main(max_age=None):
    boards = [l.split(None, 1) for l in read_lines(BOARDS_FILE)]
    ats, comeet, removed = read_lines("scripts/ats_companies.txt"), read_lines("scripts/comeet_companies.txt"), read_lines("scripts/ats_removed.txt")
    comeet_slugs = {re.search(r"/jobs/([^/]+)/", c).group(1).lower() for c in comeet if re.search(r"/jobs/([^/]+)/", c)}
    now, harvested = datetime.now(timezone.utc), []
    for host, label in sorted(boards):
        st = {"source": f"Getro board: {label}", "queries_ok": 0, "queries_failed": 0, "jobs_seen": 0, "relevant": 0, "boards_harvested": 0}
        seen = set()
        for i, q in enumerate(RELEVANT_QUERIES + HARVEST_QUERIES):
            if i: time.sleep(DELAY)
            try:
                js = jobs(page(f"https://{host}/jobs?q={urllib.parse.quote_plus(q)}"))
                st["queries_ok"] += 1
            except Exception as e:
                st["queries_failed"] += 1
                print(json.dumps({"error": f"{host} query '{q}' failed: {e}"[:150]}), file=sys.stderr); continue
            for j in js:
                if j["id"] in seen:
                    continue
                seen.add(j["id"]); st["jobs_seen"] += 1
                locs = " ".join(j.get("searchableLocations") or []) + " " + " ".join(j.get("locations") or [])
                if not AREA.search(locs):
                    continue
                url = j.get("url") or ""
                # harvest the company's ATS board (no guessing)
                for rx, kind in ATS_URL:
                    m = rx.match(url)
                    if m:
                        key = f"{kind} {m.group(1)}"
                        if key not in ats and key not in removed:
                            ats.add(key); harvested.append(("ats", key)); st["boards_harvested"] += 1
                        break
                else:
                    m = COMEET.match(url)
                    if m and m.group(1).lower() not in comeet_slugs:
                        line = f"https://www.comeet.com/jobs/{m.group(1)}/{m.group(2)}"
                        comeet_slugs.add(m.group(1).lower()); harvested.append(("comeet", line)); st["boards_harvested"] += 1
                title = j["title"]
                tr = role_track(title)
                if not tr:
                    continue
                age = (now - datetime.fromtimestamp(int(j["createdAt"]), timezone.utc)).days
                if max_age is not None and age > max_age:
                    continue
                st["relevant"] += 1
                print(json.dumps({"board": label, "company": j["organization"]["name"], "title": title, "track": tr,
                                  "junior_flag": bool(JUNIOR.search(title)), "location": ", ".join(j.get("locations") or []),
                                  "work_mode": j.get("workMode"), "seniority": j.get("seniority"), "age_days": age, "url": url}, ensure_ascii=False))
        print("SOURCE_SUMMARY " + json.dumps(st), file=sys.stderr)
    with open("scripts/ats_companies.txt", "a") as fa, open("scripts/comeet_companies.txt", "a") as fc:
        for kind, line in harvested:
            (fa if kind == "ats" else fc).write(line + "\n")
    if harvested:
        print("HARVESTED " + json.dumps([h[1] for h in harvested]), file=sys.stderr)

if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else None)

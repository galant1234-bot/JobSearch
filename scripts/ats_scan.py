#!/usr/bin/env python3
"""Scan Greenhouse, Lever and Ashby company boards for relevant Tel Aviv-area jobs (support/success + data track).

Company list: scripts/ats_companies.txt, one per line: "<kind> <slug>" with kind in
  greenhouse | greenhouse-eu | lever | lever-eu | ashby     (lines starting with # are comments)
Dates: Greenhouse boards embed published_at/updated_at for every job. Lever and Ashby list pages have no dates, so
only matching jobs are opened (datePosted from the posting page). Polite: ~1.5 s between requests.
Prints JSON lines: company, kind, title, track, location, workplace, age_days (posted), updated_days, url.
Usage: python3 scripts/ats_scan.py [companies_file] [max_age_days]
"""
import html, json, re, sys, time, urllib.request
from datetime import datetime, timezone

UA = {"User-Agent": "Mozilla/5.0"}
HOSTS = {"greenhouse": "https://job-boards.greenhouse.io/{s}", "greenhouse-eu": "https://job-boards.eu.greenhouse.io/{s}",
         "lever": "https://jobs.lever.co/{s}", "lever-eu": "https://jobs.eu.lever.co/{s}", "ashby": "https://jobs.ashbyhq.com/{s}"}
AREA = re.compile(r"tel[ -]?aviv|ramat[ -]?gan|herzliya|petah|givatayim|bnei[ -]?brak|holon|rishon|yafo|jaffa|or yehuda|israel", re.I)
ROLE = re.compile(r"support|success|escalation|solutions? engineer|implementation|integration (support|specialist|consultant|manager)|technical account|customer engineer|deployment|onboarding", re.I)
DATA_ROLE = re.compile(r"data[ -]?(operations?|ops|quality|annotation|labell?ing|services|delivery|governance)|analytics? (team|manager|lead)|annotation|labell?ing|kpi", re.I)
DATA_LEAD = re.compile(r"lead|manager|head|senior|director|supervisor", re.I)
EXCL = re.compile(r"developer|c\+\+|validation|embedded|fpga|firmware|system integration|data engineer|etl|mlops|devops|platform|software|backend|full[ -]?stack|scientist|researcher|bizops|sales ops|revops|marketing ops|student|intern\b|sales|account executive|recruit|it support|data cent(er|re)|project manager|hardware", re.I)
JUNIOR = re.compile(r"\b(junior|intern|student|entry|tier ?1)\b", re.I)
NOT_AREA = re.compile(r"jerusalem|haifa|beer[ -]?sheva|be'er|netanya|rehovot|yokneam|nazareth|kfar saba|raanana|ra'anana|modiin|ashdod|ashkelon|hadera|caesarea", re.I)
NOW = datetime.now(timezone.utc)

def get(url):
    return urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=40).read().decode("utf-8", "ignore")

def days(iso):
    try:
        d = datetime.fromisoformat(iso.replace("Z", "+00:00"))
        if d.tzinfo is None:
            d = d.replace(tzinfo=timezone.utc)
        return (NOW - d).days
    except Exception:
        return None

def track(title):
    if EXCL.search(title):
        return None
    if ROLE.search(title):
        return "support"
    if DATA_ROLE.search(title) and DATA_LEAD.search(title):
        return "data"
    return None

def date_from_page(url):
    try:
        t = get(url)
    except Exception:
        return None
    m = re.search(r'datePosted"?\s*[:=]\s*"([^"]+)"', t)
    return m.group(1) if m else None

def greenhouse(kind, slug):
    base = HOSTS[kind].format(s=slug); page, out = 1, []
    while page <= 6:
        t = get(base + (f"?page={page}" if page > 1 else "")).replace('\\"', '"')
        i = t.find('"jobPosts":{')
        if i < 0:
            break
        obj = json.JSONDecoder().raw_decode(t[i + len('"jobPosts":'):])[0]
        out += obj.get("data", [])
        if page >= int(obj.get("total_pages", 1)):
            break
        page += 1; time.sleep(1.5)
    for j in out:
        yield {"title": j["title"], "location": j.get("location") or "", "url": j["absolute_url"],
               "posted": j.get("published_at"), "updated": j.get("updated_at"), "workplace": None}

def lever(kind, slug):
    t = get(HOSTS[kind].format(s=slug))
    for blk in re.split(r'(?=<div class="posting" data-qa-posting-id)', t)[1:]:
        m = re.search(r'class="posting-title" href="([^"]+)"', blk) or re.search(r'href="([^"]+)" class="posting-title"', blk)
        ti = re.search(r'data-qa="posting-name">(.*?)</h5>', blk, re.S)
        lo = re.search(r'class="[^"]*location[^"]*">(.*?)</span>', blk, re.S)
        wm = re.search(r'class="[^"]*workplaceTypes[^"]*">(.*?)</span>', blk, re.S)
        if m and ti:
            yield {"title": html.unescape(re.sub(r"<[^>]+>", "", ti.group(1))).strip(), "url": m.group(1),
                   "location": html.unescape(re.sub(r"<[^>]+>", "", lo.group(1))).strip() if lo else "",
                   "workplace": html.unescape(re.sub(r"<[^>]+>", "", wm.group(1))).strip() if wm else None, "posted": "FETCH", "updated": None}

def ashby(kind, slug):
    t = get(HOSTS[kind].format(s=slug))
    i = t.find("window.__appData = ")
    if i < 0:
        return
    d = json.JSONDecoder().raw_decode(t[i + len("window.__appData = "):])[0]
    def find(o):
        if isinstance(o, dict):
            if isinstance(o.get("jobPostings"), list):
                return o["jobPostings"]
            for v in o.values():
                r = find(v)
                if r is not None:
                    return r
        elif isinstance(o, list):
            for v in o:
                r = find(v)
                if r is not None:
                    return r
    for j in find(d) or []:
        locs = " | ".join([j.get("locationName") or ""] + [s.get("locationName", "") if isinstance(s, dict) else str(s) for s in j.get("secondaryLocations") or []])
        yield {"title": j["title"], "location": locs, "workplace": j.get("workplaceType"),
               "url": f"https://jobs.ashbyhq.com/{slug}/{j['id']}", "posted": "FETCH", "updated": None}

def main(path="scripts/ats_companies.txt", max_age=None):
    st = {k: {"companies_ok": 0, "companies_failed": 0, "postings_listed": 0, "relevant": 0} for k in ("Greenhouse", "Lever", "Ashby")}
    plat = {"greenhouse": "Greenhouse", "greenhouse-eu": "Greenhouse", "lever": "Lever", "lever-eu": "Lever", "ashby": "Ashby"}
    for line in open(path):
        line = line.split("#")[0].strip()
        if not line:
            continue
        kind, slug = line.split()[:2]
        fn = {"greenhouse": greenhouse, "greenhouse-eu": greenhouse, "lever": lever, "lever-eu": lever, "ashby": ashby}.get(kind)
        if not fn:
            continue
        try:
            jobs = list(fn(kind, slug))
            st[plat[kind]]["companies_ok"] += 1; st[plat[kind]]["postings_listed"] += len(jobs)
            print(f"[{kind} {slug}] {len(jobs)} postings listed", file=sys.stderr)
        except Exception as e:
            st[plat[kind]]["companies_failed"] += 1
            print(json.dumps({"error": f"{kind} {slug}: {e}"[:150]}), file=sys.stderr); time.sleep(1.5); continue
        for j in jobs:
            tr = track(j["title"])
            if not tr or not AREA.search(j["location"]) or (NOT_AREA.search(j["location"]) and not re.search(r"tel[ -]?aviv|ramat[ -]?gan|herzliya|petah|givatayim|holon|rishon|bnei", j["location"], re.I)):
                continue
            posted = j["posted"]
            if posted == "FETCH":
                time.sleep(1.5); posted = date_from_page(j["url"])
            age = days(posted) if posted else None
            if max_age is not None and age is not None and age > max_age:
                continue
            st[plat[kind]]["relevant"] += 1
            print(json.dumps({"company": slug, "kind": kind, "title": j["title"], "track": tr, "junior_flag": bool(JUNIOR.search(j["title"])),
                              "location": j["location"], "workplace": j["workplace"], "age_days": age,
                              "updated_days": days(j["updated"]) if j["updated"] else None, "url": j["url"]}, ensure_ascii=False))
        time.sleep(1.5)
    for k, v in st.items():
        print("SOURCE_SUMMARY " + json.dumps({"source": k, **v}), file=sys.stderr)

if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "scripts/ats_companies.txt", int(sys.argv[2]) if len(sys.argv) > 2 else None)

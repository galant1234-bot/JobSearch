#!/usr/bin/env python3
"""Discover Israeli companies that use Greenhouse / Lever / Ashby and add them to scripts/ats_companies.txt.

There is no cross-company search on these platforms, so this probes guessed board addresses for company names
collected from sources we already scan (Comeet list, Viola board, Feeny). A wrong guess returns HTTP 404, so a
hit means the board exists. A board is only added if it has at least one posting located in Israel.
Results are cached in state/ats_probe_cache.json (so every run continues where the last one stopped).

Usage: python3 scripts/discover_ats.py [--limit N] [--budget SECONDS]
Prints JSON lines for each board added, and a SOURCE_SUMMARY line on stderr.
"""
import json, os, re, sys, time, urllib.request
from datetime import date

sys.path.insert(0, os.path.dirname(__file__))
import ats_scan as A

CACHE = "state/ats_probe_cache.json"
FEENY_FETCH = 60   # Feeny job pages to read per run (to learn company names)
UA = A.UA
KINDS = ["greenhouse", "lever", "lever-eu", "ashby"]
STRIP = re.compile(r"\.(com|io|ai|co|net|security|dev|tech|app|il|co\.il)$")

def http(url):
    try:
        r = urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=30)
        return r.status
    except urllib.error.HTTPError as e:
        return e.code
    except Exception:
        return None

def norm_variants(*names):
    vs = []
    for n in names:
        if not n:
            continue
        n = STRIP.sub("", n.lower().strip())
        n = re.sub(r"[^a-z0-9]+", " ", n).strip()
        if not n:
            continue
        for v in (n.replace(" ", ""), n.replace(" ", "-")):
            if v not in vs and len(v) >= 3:
                vs.append(v)
    return vs

def candidates():
    """Return list of (label, [slug variants]) from Comeet list, Viola board and Feeny."""
    out = {}
    def add(label, *names):
        vs = norm_variants(*names)
        if vs:
            out.setdefault(vs[0], (label, vs))
    # 1) Comeet company list
    try:
        for l in open("scripts/comeet_companies.txt"):
            m = re.search(r"/jobs/([^/\s]+)/", l)
            if m:
                add(m.group(1), m.group(1))
    except Exception:
        pass
    # 2) Viola portfolio companies (name, slug, domain)
    try:
        h = A.get("https://careers.viola-group.com/companies")
        d = json.loads(re.search(r'<script id="__NEXT_DATA__" type="application/json">(.*?)</script>', h, re.S).group(1))
        def walk(o):
            if isinstance(o, dict):
                if "name" in o and "slug" in o and "domain" in o:
                    add(o["name"], o["name"], o.get("domain"))
                for v in o.values(): walk(v)
            elif isinstance(o, list):
                for v in o: walk(v)
        walk(d)
    except Exception as e:
        print(f"viola companies failed: {e}"[:120], file=sys.stderr)
    # 3) Feeny: open Israeli-area job pages once to learn the company name ("<title> at <company> · <place> | Feeny")
    try:
        fc_path = "state/feeny_companies.json"
        try:
            fc = json.load(open(fc_path))
        except Exception:
            fc = {}
        urls = []
        for i in range(6):
            try:
                urls += re.findall(r"<loc>([^<]+)</loc>", A.get(f"https://feeny.ai/sitemap/{i}.xml"))
            except Exception:
                pass
        place = re.compile(r"tel-aviv|israel|ramat-gan|herzliyy?a|petah-tikva|givatayim|holon|rishon|bnei-brak|yafo")
        todo = [u for u in urls if "/job/" in u and place.search(u.split("/job/")[1]) and u.split("/job/")[1] not in fc]
        fetched = 0
        for u in todo:
            if fetched >= FEENY_FETCH:
                break
            key = u.split("/job/")[1]
            time.sleep(1.2); fetched += 1
            try:
                ti = re.findall(r"<title>(.*?)</title>", A.get(u), re.S)[0]
                m = re.search(r" at (.+?) · ", ti)
                fc[key] = m.group(1).strip() if m else ""
            except Exception:
                fc[key] = ""   # 404 or no title
        json.dump(fc, open(fc_path, "w"), indent=0)
        for name in sorted({v for v in fc.values() if v}):
            add(name, name)
        print(f"feeny: {len(fc)} Israeli-area job pages known, {fetched} fetched now, {len(todo) - fetched} still to read", file=sys.stderr)
    except Exception as e:
        print(f"feeny failed: {e}"[:120], file=sys.stderr)
    return list(out.values())

def israel_board(kind, slug):
    """True if the board exists and has at least one posting located in Israel."""
    fn = {"greenhouse": A.greenhouse, "lever": A.lever, "lever-eu": A.lever, "ashby": A.ashby}[kind]
    try:
        jobs = list(fn(kind, slug))
    except Exception:
        return False, 0
    isr = [j for j in jobs if A.AREA.search(j.get("location") or "")]
    return bool(isr), len(jobs)

def main(limit=40, budget=420):
    t0 = time.time()
    try:
        cache = json.load(open(CACHE))
    except Exception:
        cache = {}
    try:
        removed = {l.split("#")[0].strip() for l in open("scripts/ats_removed.txt") if l.split("#")[0].strip()}
    except Exception:
        removed = set()
    try:
        have = {l.split("#")[0].strip() for l in open("scripts/ats_companies.txt") if l.split("#")[0].strip()}
    except Exception:
        have = set()
    cands = candidates()
    todo = [(lab, vs) for lab, vs in cands if not cache.get("done:" + vs[0])]
    stats = {"source": "ATS discovery", "candidates": len(cands), "already_probed": len(cands) - len(todo),
             "probed_now": 0, "boards_added": 0, "boards_found_no_israel": 0}
    added = []
    for lab, vs in todo[:limit]:
        if time.time() - t0 > budget:
            break
        for kind in KINDS:
            base = A.HOSTS[kind]
            for slug in vs:
                key = f"{kind} {slug}"
                if key in have or key in removed:
                    continue
                if key in cache:
                    continue
                time.sleep(0.7)
                code = http(base.format(s=slug))
                if code != 200:
                    cache[key] = {"status": "miss", "checked": str(date.today())}
                    continue
                ok, n = israel_board(kind, slug)
                cache[key] = {"status": "hit" if ok else "no_israel", "postings": n, "checked": str(date.today())}
                if ok:
                    added.append(key); have.add(key); stats["boards_added"] += 1
                    print(json.dumps({"added": key, "candidate": lab, "postings": n}))
                else:
                    stats["boards_found_no_israel"] += 1
                break  # first variant that exists wins for this platform
        cache["done:" + vs[0]] = {"checked": str(date.today())}
        stats["probed_now"] += 1
        json.dump(cache, open(CACHE, "w"), indent=0)
    if added:
        with open("scripts/ats_companies.txt", "a") as f:
            f.write("\n".join(added) + "\n")
    json.dump(cache, open(CACHE, "w"), indent=0)
    print("SOURCE_SUMMARY " + json.dumps(stats), file=sys.stderr)

if __name__ == "__main__":
    lim, bud = 40, 420
    a = sys.argv[1:]
    for i, x in enumerate(a):
        if x == "--feeny-fetch": FEENY_FETCH = int(a[i + 1])
    for i, x in enumerate(a):
        if x == "--limit": lim = int(a[i + 1])
        if x == "--budget": bud = int(a[i + 1])
    main(lim, bud)

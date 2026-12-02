#!/usr/bin/env python3
"""Union state/seen.json from every remote claude/* branch into the working copy.

Scheduled runs push to their own random claude/* branch, so each run starts without the previous
run's seen-jobs list. Run this FIRST in every run to avoid duplicate alerts.
"""
import json, subprocess

def sh(*a):
    return subprocess.run(a, capture_output=True, text=True).stdout

subprocess.run(["git", "fetch", "-q", "origin", "+refs/heads/claude/*:refs/remotes/origin/claude/*"])
merged = {}
try:
    merged.update(json.load(open("state/seen.json")).get("seen", {}))
except Exception:
    pass
for ref in sh("git", "for-each-ref", "--format=%(refname:short)", "refs/remotes/origin/claude/").split():
    try:
        seen = json.loads(sh("git", "show", f"{ref}:state/seen.json")).get("seen", {})
    except Exception:
        continue
    for url, rec in seen.items():
        if url not in merged or str(rec.get("first_seen", "")) < str(merged[url].get("first_seen", "9999")):
            merged[url] = rec if url not in merged else merged[url]
# also union the Comeet company list that runs append to on their own branches
lines = set()
try:
    lines |= {l.strip() for l in open("scripts/comeet_companies.txt") if l.strip()}
except Exception:
    pass
for ref in sh("git", "for-each-ref", "--format=%(refname:short)", "refs/remotes/origin/claude/").split():
    lines |= {l.strip() for l in sh("git", "show", f"{ref}:scripts/comeet_companies.txt").splitlines() if l.strip()}
def key(u):
    return u.split("/jobs/")[-1].lower().split("/")[0]
byslug = {}
for u in sorted(lines):
    byslug.setdefault(key(u) if "/jobs/" in u else u, u)
open("scripts/comeet_companies.txt", "w").write("\n".join(byslug.values()) + "\n")
print(f"merged comeet_companies.txt: {len(byslug)} companies")
# union scripts/ats_companies.txt (Greenhouse/Lever/Ashby company boards), keeping the header comment
header = "# Israeli tech companies on Greenhouse / Lever / Ashby. Format: <kind> <slug>. The agent appends new ones each run.\n"
ats = set()
try:
    ats |= {l.split("#")[0].strip() for l in open("scripts/ats_companies.txt") if l.split("#")[0].strip()}
except Exception:
    pass
for ref in sh("git", "for-each-ref", "--format=%(refname:short)", "refs/remotes/origin/claude/").split():
    ats |= {l.split("#")[0].strip() for l in sh("git", "show", f"{ref}:scripts/ats_companies.txt").splitlines() if l.split("#")[0].strip()}
# slugs listed in scripts/ats_removed.txt (one "<kind> <slug>" per line) are dead boards and are never re-added
try:
    removed = {l.split("#")[0].strip() for l in open("scripts/ats_removed.txt") if l.split("#")[0].strip()}
except Exception:
    removed = set()
for ref in sh("git", "for-each-ref", "--format=%(refname:short)", "refs/remotes/origin/claude/").split():
    removed |= {l.split("#")[0].strip() for l in sh("git", "show", f"{ref}:scripts/ats_removed.txt").splitlines() if l.split("#")[0].strip()}
ats -= removed
open("scripts/ats_removed.txt", "w").write("# Dead boards (0 postings or wrong host). Format: <kind> <slug>. Never re-added by merge_state.py.\n" + "\n".join(sorted(removed)) + "\n")
open("scripts/ats_companies.txt", "w").write(header + "\n".join(sorted(ats)) + "\n")
print(f"merged ats_companies.txt: {len(ats)} companies")
# union the ATS discovery probe cache (state/ats_probe_cache.json) so runs continue where earlier runs stopped
try:
    pc = json.load(open("state/ats_probe_cache.json"))
except Exception:
    pc = {}
for ref in sh("git", "for-each-ref", "--format=%(refname:short)", "refs/remotes/origin/claude/").split():
    try:
        other = json.loads(sh("git", "show", f"{ref}:state/ats_probe_cache.json"))
    except Exception:
        continue
    for k, v in other.items():
        if k not in pc or (isinstance(v, dict) and v.get("status") == "hit" and pc[k].get("status") != "hit"):
            pc[k] = v
json.dump(pc, open("state/ats_probe_cache.json", "w"), indent=0)
print(f"merged ats_probe_cache.json: {len(pc)} entries")
# union the Feeny company-name cache (state/feeny_companies.json)
try:
    fcache = json.load(open("state/feeny_companies.json"))
except Exception:
    fcache = {}
for ref in sh("git", "for-each-ref", "--format=%(refname:short)", "refs/remotes/origin/claude/").split():
    try:
        other = json.loads(sh("git", "show", f"{ref}:state/feeny_companies.json"))
    except Exception:
        continue
    for k, v in other.items():
        if k not in fcache or (not fcache[k] and v):
            fcache[k] = v
json.dump(fcache, open("state/feeny_companies.json", "w"), indent=0)
print(f"merged feeny_companies.json: {len(fcache)} entries")
json.dump({"seen": merged}, open("state/seen.json", "w"), indent=1)
print(f"merged seen.json: {len(merged)} jobs")

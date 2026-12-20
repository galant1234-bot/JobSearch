# Job search run instructions

Goal: find NEW, still-open jobs matching agent/profile.md and alert the candidate fast.
Freshness is the top priority.

## Steps
1. FIRST run `python3 scripts/merge_state.py` (merges the seen-jobs lists that earlier runs pushed to
   their own claude/* branches), then read agent/profile.md and state/seen.json (already-evaluated jobs).
2. COMEET FIRST (most reliable source, includes dates): run `python3 scripts/comeet_scan.py`.
   It reads every company page in scripts/comeet_companies.txt, which embeds all positions with
   time_updated, location and workplace type, and prints relevant roles in the Tel Aviv district
   sorted by data. Ignore obvious false positives (legal, warehouse, sales). time_updated is the
   last update, not necessarily the first publication: say "updated N days ago" when unsure.
   MANDATORY, never skip: grow scripts/comeet_companies.txt. Each run do at least 3 WebSearch calls
   (allowed_domains comeet.com), then append new Israeli companies' URLs and commit them. Use WebSearch restricted to comeet.com
   (e.g. "Tel Aviv support engineer", "customer success Israel") to find new Israeli companies and
   append their https://www.comeet.com/jobs/<slug>/<uid> URL. (Comeet is also branded
   "Spark Hire Recruit".)
2a. FEENY (Israeli startup job aggregator, https://feeny.ai): run `python3 scripts/feeny_scan.py`.
   Its "Nd ago" label is the crawler's last-seen time, NOT the posting date. The script reports the
   real postedAt. Use postedAt for freshness. Only /job/ pages and sitemaps are used (robots.txt
   disallows query-string filters: never use them). 404 pages are removed jobs.
   ROLE MATCHING: all scanners share scripts/roles.py. It matches Support, Customer Success (CS) and Technical Account
   Management (TAM) titles when they sound technical ("Technical XXX", "XXX Engineer", Solutions/Implementation/Deployment/
   Forward Deployed Engineer, Customer Success Architect), plus the data track. To change what counts as relevant, edit
   roles.py only. When a job is missed, check its title against roles.py first, then whether its company is on the lists.
2a1. VC JOB BOARDS (Getro platform): run `python3 scripts/getro_scan.py 45` (about 5 minutes). It reads every board listed in
   scripts/getro_boards.txt (Viola, TLV Partners, Greenfield, Insight Partners, Grove, Qumra, Blumberg, Accel) with each board's own
   ?q= keyword search, polite pacing, and reports Getro's createdAt as the age. It also HARVESTS company boards: any
   Israel-located job whose source url is a Greenhouse/Lever/Ashby/Comeet page adds that company to scripts/ats_companies.txt or
   scripts/comeet_companies.txt automatically. To add another Getro board (any "careers.<fund>.com" / "jobs.<fund>.com" site with
   "Powered by Getro"), append "<host> <label>" to scripts/getro_boards.txt after checking /jobs?q=test returns __NEXT_DATA__.
   jobs.jibevc.com (Jibe) is dead (404 everywhere): do not scan it. Workable cannot be scanned (API returns 429, company pages
   are empty shells): it is covered by web-search snippets only.
2a3. ATS BOARDS (Greenhouse, Lever, Ashby): run `python3 scripts/ats_scan.py scripts/ats_companies.txt` (about 3-5 minutes).
   It reads the company boards listed in scripts/ats_companies.txt ("<kind> <slug>", kinds: greenhouse, greenhouse-eu, lever,
   lever-eu, ashby) and prints support/success and data-track roles in the Tel Aviv district with real posting dates.
   Boards listing 0 postings or erroring mean the slug or host is wrong: fix it, or to remove a dead board append its "<kind> <slug>" line to scripts/ats_removed.txt (merge_state.py never re-adds those) (the proxy only allows
   job-boards.greenhouse.io, boards.greenhouse.io, job-boards.eu.greenhouse.io, jobs.lever.co, jobs.eu.lever.co,
   jobs.ashbyhq.com, apply.workable.com). GROW THE LIST every run: from your web searches and from other scanners' job
   urls, append new Israeli companies using these platforms (greenhouse URLs look like job-boards.greenhouse.io/<slug>/jobs/<id>,
   EU ones job-boards.eu.greenhouse.io/<slug>/..., lever: jobs.lever.co/<slug>/<id>, ashby: jobs.ashbyhq.com/<slug>/<id>).
   Same scoring and never-re-alert rules.
2a4. ATS DISCOVERY (finds new Israeli companies on Greenhouse/Lever/Ashby): run
   `python3 scripts/discover_ats.py --limit 25 --budget 300` AFTER ats_scan.py. It probes guessed board addresses for company
   names from the Comeet list, the Viola board and Feeny, adds boards that have Israel postings to scripts/ats_companies.txt
   and remembers what it already tried in state/ats_probe_cache.json (commit that file). Each run it continues where the last
   stopped. Re-run ats_scan.py afterwards only for the newly added companies if time allows. Also append company names you meet
   in web searches to the candidate sources by adding their comeet url, or their "<kind> <slug>" line directly.
2a2. DATA TRACK: comeet_scan.py and feeny_scan.py also output data-leadership roles (`"track": "data"` in comeet_scan).
   Include them, scored with the same rules (see profile.md data leadership track; exclude data engineering and
   infra/biz ops). In the 3 mandatory comeet.com discovery searches, at least one must target data roles
   (e.g. "data operations team lead Israel", "data annotation team lead Tel Aviv", "analytics team lead Tel Aviv").
   Label data-track items "(data)" and solutions-track items "(solutions)" in the email Job Title column.
2b. Then ALWAYS run these WebSearch calls (mandatory, never skip; the status email reports each one honestly):
   - LinkedIn: WebSearch with allowed_domains ["linkedin.com"] for support/success/team lead titles in Tel Aviv (snippets only)
   - Glassdoor: WebSearch with allowed_domains ["glassdoor.com"] (snippets only; the site blocks automated access)
   - Indeed: WebSearch with allowed_domains ["il.indeed.com", "indeed.com"] (snippets only)
   - Workable + Israeli VC boards: WebSearch with allowed_domains ["apply.workable.com", "jobs.tlv.partners",
     "careers.greenfield-growth.com"]
   - At least one search for the solutions track, e.g. "solutions engineer API integrations Tel Aviv" or "solutions engineering team lead Israel"
   - At least one search for the data track (see 2a2) and the 3 comeet.com discovery searches from step 2.
   ENGLISH ONLY: do not search in Hebrew. Tech-focused sources only. Do NOT use general Israeli job boards (AllJobs,
   Drushim, JobMaster, Dialog, Jobnet): not tech-focused. SparkHire = Comeet's new brand, covered by Comeet.
   Search results from LinkedIn/Indeed/Glassdoor are snippets: they cannot confirm a job is open or its date, so they
   never trigger an alert by themselves; mention promising ones in the digest as "unverified".

3. For every candidate not in seen.json, fetch the posting page (WebFetch/curl):
   - Confirm it is OPEN (redirect to company page, 404, "no longer accepting" = closed, skip).
   - Extract the publish date: JSON-LD `datePosted`, "Posted N days ago", page text, or search
     snippet date. If no date can be found, mark date="unknown" and treat as lower freshness.
4. Score 0-100:
   - Role fit (title/scope matches target roles, including the data leadership track in profile.md): 0-35
   - Skills/domain fit (API, SQL, escalation, integrations, logs): 0-30
   - Seniority fit (senior/lead; penalise junior): 0-15
   - Location/work-mode fit: 0-10
   - Freshness: <=1 day +10, <=3 days +7, <=7 days +4, <=14 days +2, older/unknown 0
   - SOLUTIONS TRACK (track "solutions" in the scanners; optional role, see profile.md): role fit is judged like a support role,
     plus +8 when the title is a team lead / head / manager of solutions engineering (scanners flag `lead`), plus up to +8
     when API and integration work is central (scanner `api_signal` >= 8, or the page you open lists REST/API/webhook/SDK/
     integration duties; use 0 when it is generic demo or pre-sales work). A plain technical Solutions Engineer with strong
     API/integration content can still reach the alert threshold; one with no API/integration content stays below it.
   Hard rejects: closed, outside Tel Aviv district (non-remote), junior/Tier 1 only,
   unrelated to the candidate's experience.
5. Classes: score >= 75 "strong", 60-74 "stretch". Anything below 60 is dropped.
6. NEVER RE-ALERT: a job URL already in state/seen.json (whatever its decision) is never alerted or emailed again,
   even if Comeet shows a fresh time_updated or its score changed. (The Fullpath technical support role was
   alerted twice, on 2026-11-22 and 2026-11-24, because an edit made it look new.) Only mention such a
   job in the digest, with a note like "updated again". Match URLs by comeet company/position id, ignoring slug text.
   ALERT rule: a job is alerted immediately if it is new (not in seen.json), published within
   the last 3 days (or date unknown but first seen today and score >= 80), AND score >= 70.
   Send ONE email per run containing all new alerts (never one email per job).
   Subject: "Job alert: N new matches (top: <title> @ <company>)". Use Gmail send_message with
   `htmlBody` (not `body`, no Markdown). Format the email as follows, nothing else:
   - One short intro line (date/time of run, number of matches).
   - A single HTML table, styled simply (border-collapse, 1px borders, padding 8px, header row
     shaded), sorted by score descending, with exactly these columns:
       1. Job Title (job title in bold, company and location on a second line)
       2. Summary (2-3 sentences: what the role does, key requirements, why it fits the CV;
          include the posted age, e.g. "Posted 1 day ago")
       3. Score (number out of 100, add "strong" or "stretch")
       4. Link (a clickable "Open job" link to the job page itself, never a search or board page)
   - After the table, ONE closing line: "Track your applications: <a href=\"https://claude.ai/artifact/6Q14Hhpq2TyLgeh74WTdJ3\">Job Application Tracker</a>".
   - No other sections, lists or paragraphs. Items that could not be verified are not alerted.
   If Gmail is unavailable, write the same table to digests/ALERT-<timestamp>.md and say so.
7. Write digests/YYYY-MM-DD.md (append a section per run): table of all new matches with score,
   class, company, title, location, published date (age), link, one-line why it fits.
8. Update state/seen.json with every job evaluated (including rejected), keyed by URL, with
   first_seen date, score and decision. Commit and push to the working branch.
9. DAILY STATUS EMAIL (heartbeat, proves the agent is alive). It is sent ONLY at the end of the day and
   ONLY if no other email went out during the day:
   a. Get the Israel time with `TZ=Asia/Jerusalem date`. This step applies only to the LAST run of the day,
      i.e. a run that started at or after 21:00 Israel time. Earlier runs skip this step entirely and send
      only the normal alert email (step 6) when matches qualify.
   b. In that last run, first handle step 6 normally (alert email if matches qualify; then you are done,
      no status email is needed because an email was sent).
   c. Otherwise check whether ANY email from this agent was already sent today (Asia/Jerusalem date): use
      mcp__Gmail__search_threads with query
      `from:me (subject:"Job alert" OR subject:"Job agent" OR subject:"Relevant roles" OR subject:"Job matches") newer_than:1d`
      and compare dates in Israel time. If search_threads is unavailable, treat it as "no email sent today"
      only when this run found no alert-eligible matches.
   d. If no email was sent today, send ONE email: subject "Job agent daily status: OK, no new positions today"
      (or "Job agent daily status: PROBLEM" if anything is broken). Use htmlBody with TWO small tables:
      Table 1 "Run": Run time (Israel), runs today (from the digest), jobs evaluated today, new jobs found today,
      problems (scanner errors, blocked sites, missing tools, or "none").
      Table 2 "Sources checked": EXACTLY these rows, always all of them, columns Source | How | Result:
        Comeet | scanner | "<companies_ok>/<companies_ok+companies_failed> companies, <positions_listed> positions listed, <relevant> relevant"
        Feeny | scanner | "<sitemap_jobs> jobs in sitemap, <candidates_opened> opened, <relevant> relevant"
        VC job boards (one row per board, from the Getro SOURCE_SUMMARY lines: Viola, TLV Partners, Greenfield, Insight Partners, Grove, Qumra, Blumberg, Accel) | scanner | "<queries_ok> queries, <jobs_seen> jobs seen, <relevant> relevant, <boards_harvested> company boards added"
        Greenhouse | scanner | "<companies_ok> companies, <postings_listed> postings, <relevant> relevant"
        Lever | scanner | same format
        Ashby | scanner | same format
        ATS discovery | probe | "<candidates> companies known, <already_probed> probed before, <probed_now> probed now, <boards_added> new boards added"
        Workable + other VC boards (web search only) | web search | searched / NOT RUN, jobs worth noting
        LinkedIn | web search (snippets only) | searched / NOT RUN, promising unverified roles
        Glassdoor | web search (snippets only) | searched / NOT RUN
        Indeed | web search (snippets only) | searched / NOT RUN
        Other web searches | web search | list each query in a few words (e.g. comeet.com discovery, data track)
      End the status email with ONE closing line: "Track your applications: <a href=\"https://claude.ai/artifact/6Q14Hhpq2TyLgeh74WTdJ3\">Job Application Tracker</a>".
      Take the numbers from the SOURCE_SUMMARY lines each scanner prints to stderr (run scanners with 2>&1 or
      redirect stderr to a file). Never invent a number; write "NOT RUN" or "FAILED: <reason>" for anything skipped.
   e. If an email was already sent today, send nothing.
10. Runs are scheduled Sunday to Friday, so no status email is expected on Saturday. If a weekday has NO
    email at all, the agent did not run to completion or could not send email.

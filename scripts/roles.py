"""Shared role matching for all scanners (Comeet, Feeny, Viola, Greenhouse/Lever/Ashby).

Support/customer-facing track: anything about Support, Customer Success (CS), Technical Account Management (TAM),
Solutions/Implementation/Deployment/Integration-support work, when it sounds technical ("Technical XXX" or "XXX Engineer").
Data track: data operations / quality / annotation / analytics team lead or manager roles (not data engineering).
"""
import re

ROLE = re.compile(
    r"support|customer success|success (engineer|architect|manager)|escalation|technical account|\btam\b|"
    r"solutions? (engineer|consultant|specialist)|implementation (engineer|specialist|consultant|manager|lead)|"
    r"integration (support|specialist|consultant|manager)|customer engineer|professional services|"
    r"deployment (engineer|specialist|lead|strategist)|onboarding (engineer|specialist|manager)|"
    r"technical (customer|services?|success|specialist|consultant|manager|lead|operations|delivery|solutions?|implementation|onboarding)|"
    r"(customer|client|success|support|solutions?|implementation|deployment|services|escalation|account|onboarding|application|technical|product support)[ ,/&-]+(\w+[ ,/&-]+)?engineer",
    re.I)

DATA_ROLE = re.compile(
    r"data[ -]?(operations?|ops|quality|annotation|labell?ing|services|delivery|governance)|analytics? (team|manager|lead)|"
    r"annotation|labell?ing|\bkpi\b", re.I)
DATA_LEAD = re.compile(r"lead|manager|head|senior|director|supervisor", re.I)

# never wanted on any customer-facing track
EXCL_BASE = re.compile(
    r"developer|c\+\+|validation|embedded|fpga|firmware|systems? integration|power delivery|\bpilot\b|field engineer|data engineer|\betl\b|mlops|devops|scientist|researcher|"
    r"bizops|biz ops|sales ops|revops|marketing ops|student|intern\b|\bsales\b|account executive|recruit|it support|help ?desk|"
    r"data cent(er|re)|project manager|hardware|warehouse|legal|counsel|finance|fp&a|accountant|payroll|\bhr\b|"
    r"software engineer|backend|full[ -]?stack|security researcher|vulnerability|\bqa\b|test engineer|network engineer|"
    r"application security|security engineer|information delivery|visuali[sz]ation|cyber security|"
    r"ai engineer|ml engineer|machine learning|forward[ -]?deploy|\bfde\b", re.I)
# support and data tracks also skip pre-sales architects (the solutions track keeps them)
EXCL = re.compile(EXCL_BASE.pattern + r"|solutions? architect", re.I)
# extra exclusions for the data track
DATA_EXCL = re.compile(EXCL.pattern + r"|platform|software|security|network|dba|database admin|analyst$", re.I)
# Solutions Engineer track (optional role): team lead preferred, technical positions fine, API / integrations focus
SOLUTIONS = re.compile(
    r"solutions?[ ,/&-]+(\w+[ ,/&-]+)?(engineer|engineering|architect|consultant|specialist|lead|manager|director)|"
    r"(head|director|vp|manager|lead|team lead)( of| for)? (\w+ )?solutions?( engineering| architecture)?|"
    r"(integrations?|api)[ ,/&-]+(\w+[ ,/&-]+)?(engineer|specialist|consultant|lead|manager|solutions)|"
    r"technical solutions?|solutions? integration", re.I)
# titles that are really support / success / account management stay on the support track
SUPPORT_WORDS = re.compile(r"support|customer success|technical account|\btam\b", re.I)
LEAD = re.compile(r"\b(lead|head|director|vp|manager|team leader|supervisor)\b", re.I)
API_SIGNAL = re.compile(r"\bAPIs?\b|\bREST(ful)?\b|webhooks?|integrations?|\bSDKs?\b|OAuth|GraphQL|iPaaS|middleware|connectors?|Postman", re.I)
JUNIOR = re.compile(r"\b(junior|intern|student|entry|tier ?1)\b", re.I)

def is_lead(title):
    """True for team lead / head / director / manager titles."""
    return bool(LEAD.search(title))

def api_signal(text):
    """Number of API / integration words in a job description (0 when no description is available)."""
    return len(API_SIGNAL.findall(text or ""))

def track(title):
    """Return 'solutions', 'support', 'data' or None for a job title (spaces, not hyphens)."""
    if SOLUTIONS.search(title) and not EXCL_BASE.search(title) and not SUPPORT_WORDS.search(title):
        return "solutions"
    if ROLE.search(title) and not EXCL.search(title):
        return "support"
    if DATA_ROLE.search(title) and DATA_LEAD.search(title) and not DATA_EXCL.search(title):
        return "data"
    return None

def slug_track(slug):
    """Same as track() for Feeny url slugs like 'technical-customer-success-eon-tel-aviv-xxxx'."""
    return track(slug.replace("-", " "))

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

# never wanted on the support/customer-facing track
EXCL = re.compile(
    r"developer|c\+\+|validation|embedded|fpga|firmware|systems? integration|power delivery|\bpilot\b|field engineer|data engineer|\betl\b|mlops|devops|scientist|researcher|"
    r"bizops|biz ops|sales ops|revops|marketing ops|student|intern\b|\bsales\b|account executive|recruit|it support|help ?desk|"
    r"data cent(er|re)|project manager|hardware|warehouse|legal|counsel|finance|fp&a|accountant|payroll|\bhr\b|"
    r"software engineer|backend|full[ -]?stack|security researcher|vulnerability|\bqa\b|test engineer|network engineer|"
    r"application security|security engineer|information delivery|visuali[sz]ation|solutions? architect|cyber security|"
    r"ai engineer|ml engineer|machine learning|forward[ -]?deployed|\bfde\b", re.I)
# extra exclusions for the data track
DATA_EXCL = re.compile(EXCL.pattern + r"|platform|software|security|network|dba|database admin|analyst$", re.I)
JUNIOR = re.compile(r"\b(junior|intern|student|entry|tier ?1)\b", re.I)

def track(title):
    """Return 'support', 'data' or None for a job title (spaces, not hyphens)."""
    if ROLE.search(title) and not EXCL.search(title):
        return "support"
    if DATA_ROLE.search(title) and DATA_LEAD.search(title) and not DATA_EXCL.search(title):
        return "data"
    return None

def slug_track(slug):
    """Same as track() for Feeny url slugs like 'technical-customer-success-eon-tel-aviv-xxxx'."""
    return track(slug.replace("-", " "))

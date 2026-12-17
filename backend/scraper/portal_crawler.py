"""
Turns colleges' public AcademicWorks scholarship portals into discovery
candidates, so every state can get the same depth Maryland has.

This only READS portals and writes a candidates file. Nothing reaches the
database except through scraper.daily_discovery, which re-fetches every
page and rejects anything the page doesn't prove (name, amount, deadline,
evidence, essay answer, no fees, no duplicates).

The portal list (scraper/data/academicworks_portals.json) was built from
the federal college directory (NCES IPEDS): a college's portal is usually
<its .edu name>.academicworks.com, and a name with no portal redirects to
Blackbaud's homepage. Portals that need a student login are left out.

What becomes a candidate:
  - a fixed dollar award ($250 to $300,000; "Varies" is skipped)
  - a deadline 3 to 450 days out, copied from the page ("Deadline MM/DD/YYYY")
  - an essay answer the page settles: an essay/personal statement/word
    count on the page = essay; nothing written asked for = no essay;
    anything in between is skipped rather than guessed
Grade levels come from the page's wording (incoming freshmen, junior or
senior standing, graduate students), defaulting to the college's own
undergraduates. states = the college's state and school = the college, so
a student only sees them when the college is in their state and on their
list (or they haven't picked colleges yet).

Usage (from backend/):
    python -m scraper.portal_crawler --state TX                 # every TX portal
    python -m scraper.portal_crawler --portal ua --portal uark  # specific portals
    python -m scraper.portal_crawler --state CA --out discovery_inbox/portals-CA.json
then:
    python -m scraper.daily_discovery discovery_inbox/portals-CA.json --max 3000 --label portals-CA
"""

from __future__ import annotations

import argparse
import json
import logging
import re
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

from bs4 import BeautifulSoup

from scraper.daily_discovery import (
    ESSAY_WORDS,
    MAX_AMOUNT,
    MAX_DAYS_TO_DEADLINE,
    MIN_AMOUNT,
    MIN_DAYS_TO_DEADLINE,
    NO_ESSAY,
    WRITING_PROMPT,
)
from scraper.link_checker import USER_AGENT, polite_get

logger = logging.getLogger("portal_crawler")

PORTALS_FILE = Path(__file__).parent / "data" / "academicworks_portals.json"
PAGE_DELAY_SECONDS = 1.0
MAX_LIST_PAGES = 120  # 50 per page; the biggest portals list a few thousand

AMOUNT_RE = re.compile(r"^\$\s?(\d{1,3}(?:,\d{3})+|\d+)(?:\.00)?$")
DEADLINE_RE = re.compile(r"^(\d{2})/(\d{2})/(\d{4})$")

INCOMING = re.compile(
    r"incoming (first[- ]year|freshm[ae]n|students)|entering (first[- ]year|freshm[ae]n)|"
    r"high school (senior|graduate|student)s?|graduating (high school )?seniors?|first[- ]time freshm[ae]n|"
    r"new freshm[ae]n|admitted freshm[ae]n|graduat\w* (or who have graduated )?from (a )?high school",
    re.I,
)
GRAD = re.compile(r"\b(graduate|doctoral|master'?s|ph\.?d|law|medical|pharm\.?d)\s+(students?|program|degree)", re.I)
UNDERGRAD = re.compile(r"\bundergraduate", re.I)
YEARS = {
    "college_1": re.compile(r"\b(freshm[ae]n|first[- ]year)\b(?! (high school|graduate))", re.I),
    "college_2": re.compile(r"\bsophomores?\b", re.I),
    "college_3": re.compile(r"\bjuniors?\b(?! (college|high))", re.I),
    "college_4": re.compile(r"(?<!high school )\bseniors?\b(?! (citizen|high))", re.I),
}
UPPER_DIVISION = re.compile(r"upper[- ]division|upperclass(men|man|students)?\b", re.I)
STANDING = re.compile(r"standing|classification|class|level|year|rising|enrolled as", re.I)


def load_portals() -> dict:
    return json.loads(PORTALS_FILE.read_text(encoding="utf-8"))


def _get(url: str) -> str | None:
    try:
        resp = polite_get(url, headers={"User-Agent": USER_AGENT})
    except Exception as exc:  # network trouble: skip this page, keep crawling
        logger.info("fetch failed %s: %s", url, exc.__class__.__name__)
        return None
    finally:
        time.sleep(PAGE_DELAY_SECONDS)
    if resp.status_code != 200 or "/opportunities" not in resp.url:
        return None
    return resp.content.decode("utf-8", errors="replace")


def list_opportunities(sub: str, today: date) -> list[dict]:
    """Every listing on the portal with a fixed amount and an in-range
    deadline: [{id, url, amount, deadline}]."""
    base = f"https://{sub}.academicworks.com"
    seen: set[str] = set()
    keep: list[dict] = []
    for page in range(1, MAX_LIST_PAGES + 1):
        html = _get(f"{base}/opportunities?page={page}")
        if not html:
            break
        soup = BeautifulSoup(html, "html.parser")
        new = 0
        for row in soup.select("tr"):
            link = row.select_one('a[href^="/opportunities/"]')
            if not link:
                continue
            oid = link["href"].rstrip("/").split("/")[-1]
            if not oid.isdigit() or oid in seen:
                continue
            seen.add(oid)
            new += 1
            cells = [c.get_text(" ", strip=True) for c in row.find_all(["td", "th"])]
            amount = _amount(cells[0] if cells else "")
            deadline = None
            for c in cells:
                m = re.search(r"(\d{2}/\d{2}/\d{4})", c)
                if m:
                    deadline = _date(m.group(1))
            if amount is None or deadline is None or not _deadline_ok(deadline, today):
                continue
            keep.append({"id": oid, "url": f"{base}/opportunities/{oid}", "amount": amount, "deadline": deadline})
        if new == 0:
            break
    return keep


def _amount(text: str) -> float | None:
    m = AMOUNT_RE.match(text.strip())
    if not m:
        return None
    value = float(m.group(1).replace(",", ""))
    return value if MIN_AMOUNT <= value <= MAX_AMOUNT else None


def _date(text: str) -> date | None:
    m = DEADLINE_RE.match(text.strip())
    if not m:
        return None
    try:
        return date(int(m.group(3)), int(m.group(1)), int(m.group(2)))
    except ValueError:
        return None


def _deadline_ok(d: date, today: date) -> bool:
    return today + timedelta(days=MIN_DAYS_TO_DEADLINE) <= d <= today + timedelta(days=MAX_DAYS_TO_DEADLINE)


def grade_levels(text: str, two_year: bool) -> list[str]:
    """Who can apply, from the listing's own wording."""
    undergrad = ["college_1", "college_2"] if two_year else ["college_1", "college_2", "college_3", "college_4"]
    grad = bool(GRAD.search(text))
    if grad and not UNDERGRAD.search(text):
        return ["college_5plus"]
    years = [y for y, rx in YEARS.items() if rx.search(text) and y in undergrad]
    # Only narrow on class years the page states as a requirement
    # ("junior or senior standing"), not a passing mention.
    levels = years if years and STANDING.search(text) else list(undergrad)
    if not (years and STANDING.search(text)) and UPPER_DIVISION.search(text) and not two_year:
        levels = ["college_3", "college_4"]
    if INCOMING.search(text):
        levels = sorted(set(levels) | {"12", "college_1"}, key=["12", *undergrad].index)
    if grad and "college_5plus" not in levels:
        levels.append("college_5plus")
    return levels


def essay_answer(page_text: str) -> bool | None:
    """True / False when the page settles it, None when it doesn't."""
    page = re.sub(r"\s+", " ", page_text)
    if NO_ESSAY.search(page):
        return False
    if ESSAY_WORDS.search(page):
        return True
    if WRITING_PROMPT.search(page):
        return None  # a "describe..." question that may or may not be an essay
    return False


def _description(section, school: str) -> str:
    header = section.select_one("header") or section
    parts = [p.get_text(" ", strip=True) for p in header.find_all(["p", "li"]) if p.get_text(strip=True)]
    title = (header.find(["h1", "h2", "h3"]) or header).get_text(" ", strip=True)
    body = " ".join(dict.fromkeys(p for p in parts if p != title))  # nested <p>s repeat text
    body = re.sub(r"\s+", " ", body).strip()
    if len(body) < 60:
        return ""  # no eligibility text at all: not useful to a student
    lead = f"For students at {school}."
    if len(body) > 900:
        cut = body[:900]
        body = cut[: cut.rfind(". ") + 1] if ". " in cut else cut.rstrip() + "..."
    return f"{lead} {body}".strip()[:1500]


def candidate_from_page(item: dict, html: str, school: str, state: str, two_year: bool) -> tuple[dict | None, str]:
    """(candidate, "") or (None, why it was skipped)."""
    soup = BeautifulSoup(html, "html.parser")
    section = soup.select_one("section.js-opportunity")
    if section is None:
        return None, "no opportunity section (login-only or a different layout)"
    title_el = section.select_one("header h1, header h2, header h3")
    title = title_el.get_text(" ", strip=True) if title_el else ""
    if not title:
        return None, "no title"
    for tag in soup(["script", "style", "noscript", "template"]):
        tag.decompose()
    page_text = soup.get_text(" ")
    whole = re.sub(r"\s+", " ", page_text)

    deadline_str = item["deadline"].strftime("%m/%d/%Y")
    if not re.search(rf"Deadline\s+{re.escape(deadline_str)}", whole):
        return None, "deadline not shown on the award page"
    if re.search(r"\binternal\b|\bnomination only\b|by nomination", section.get_text(" "), re.I):
        return None, "nomination or internal-only award"

    essay = essay_answer(section.get_text(" ") + " " + whole)
    if essay is None:
        return None, "can't tell from the page whether it needs an essay"

    description = _description(section, school)
    if not description:
        return None, "no description of who can apply"
    text_for_levels = section.get_text(" ")
    return {
        "title": title[:250],
        "organization": school,
        "school": school,
        "source_url": item["url"],
        "description": description,
        "amount": int(item["amount"]) if item["amount"].is_integer() else item["amount"],
        "deadline": item["deadline"].isoformat(),
        "grade_levels": grade_levels(text_for_levels, two_year),
        "states": [state],
        "demographics": [],
        "majors": [],
        "interests": [],
        "award_frequency": "unknown",
        "estimated_hours_to_apply": 2 if essay else 0.5,
        "essay_required": essay,
        "evidence": f"Deadline {deadline_str}",
    }, ""


def crawl(subs: list[str], today: date | None = None, limit_per_portal: int | None = None) -> tuple[list[dict], dict]:
    today = today or date.today()
    portals = load_portals()
    candidates: list[dict] = []
    stats: dict[str, dict] = {}
    for sub in subs:
        info = portals[sub]
        listed = list_opportunities(sub, today)
        if limit_per_portal:
            listed = listed[:limit_per_portal]
        kept, skipped = 0, {}
        for item in listed:
            html = _get(item["url"])
            if not html:
                skipped["page unreadable"] = skipped.get("page unreadable", 0) + 1
                continue
            cand, why = candidate_from_page(item, html, info["school"], info["state"], info.get("two_year", False))
            if cand:
                candidates.append(cand)
                kept += 1
            else:
                skipped[why] = skipped.get(why, 0) + 1
        stats[sub] = {"school": info["school"], "state": info["state"], "in_range": len(listed), "candidates": kept, "skipped": skipped}
        logger.info("%s (%s): %d in range, %d candidates", sub, info["state"], len(listed), kept)
        print(json.dumps({"portal": sub, **stats[sub]}), flush=True)
    return candidates, stats


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--state", action="append", default=[], help="two-letter state; repeatable")
    parser.add_argument("--portal", action="append", default=[], help="portal subdomain; repeatable")
    parser.add_argument("--skip-portal", action="append", default=[], help="portal subdomain to leave out")
    parser.add_argument("--limit-per-portal", type=int, default=None)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    portals = load_portals()
    states = {s.upper() for s in args.state}
    subs = [p for p in args.portal if p in portals] + [
        k for k, v in sorted(portals.items()) if v["state"] in states and k not in args.portal
    ]
    subs = [s for s in subs if s not in set(args.skip_portal)]
    if not subs:
        print("No portals match. Use --state XX or --portal name.", file=sys.stderr)
        return 1
    candidates, stats = crawl(subs, limit_per_portal=args.limit_per_portal)
    label = "-".join(sorted(states)) or "-".join(args.portal)[:40]
    out = args.out or Path("discovery_inbox") / f"portals-{label}-{date.today().isoformat()}.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(candidates, indent=1), encoding="utf-8")
    print(json.dumps({"out": str(out), "portals": len(subs), "candidates": len(candidates)}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

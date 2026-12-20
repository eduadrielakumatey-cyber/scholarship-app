"""
scraper/build_college_list.py
-----------------------------
Builds frontend/public/colleges.json: every active, degree-granting US
college (50 states + DC), so the profile's college search always finds the
student's school, even one with no awards in ScholarMatch yet.

Source: the federal IPEDS directory file (HD20xx.csv from
https://nces.ed.gov/ipeds/datacenter/DataFiles.aspx). Names that ScholarMatch
already uses for a college (from academicworks_portals.json, plus any extra
names passed with --names) replace the IPEDS spelling, so the search shows
one entry per college with its scholarship count.

Output: [[name, state, aliases], ...] sorted by name; aliases is "" or a
short string of other names ("ASU", "UMBC") the search also matches.

  python -m scraper.build_college_list HD2024.csv [--names names.json]
"""

import argparse
import csv
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
PORTALS = HERE / "data" / "academicworks_portals.json"
OUT = HERE.parent.parent / "frontend" / "public" / "colleges.json"

STATES = set(
    "AL AK AZ AR CA CO CT DE DC FL GA HI ID IL IN IA KS KY LA ME MD MA MI MN MS MO MT NE NV NH NJ NM NY "
    "NC ND OH OK OR PA RI SC SD TN TX UT VT VA WA WV WI WY".split()
)
MAX_ALIAS = 80

# IPEDS spellings of colleges ScholarMatch's listings name differently.
SAME_AS = {
    "Bowling Green State University-Main Campus": "Bowling Green State University",
    "SUNY Buffalo State University": "Buffalo State",
    "Colorado State University-Fort Collins": "Colorado State University",
    "Cuyahoga Community College District": "Cuyahoga Community College",
    "California State University-Fresno": "Fresno State",
    "Indiana University-Bloomington": "Indiana University",
    "North Carolina State University at Raleigh": "NC State",
    "California State University-Sacramento": "Sacramento State",
    "The University of Texas Medical Branch at Galveston": "The University of Texas Medical Branch",
    "Virginia Polytechnic Institute and State University": "Virginia Tech",
}
# Online-only units that duplicate a campus listing.
SKIP = {"Arizona State University Digital Immersion"}


def tidy(name: str) -> str:
    """'Georgia Institute of Technology-Main Campus' -> '... Technology';
    'Arizona State University Campus Immersion' -> 'Arizona State University'."""
    return re.sub(r"\s*(-\s*Main Campus|\s+Main Campus|\s+Campus Immersion)$", "", name)


def norm(name: str) -> str:
    """Spelling-insensitive key: "The University of Alabama" and
    "University of Alabama", or "Maryland-Baltimore County" and
    "Maryland, Baltimore County (UMBC)", compare equal."""
    n = re.sub(r"\([^)]*\)", " ", name.lower())
    n = n.replace("&", " and ")
    n = re.sub(r"[^a-z0-9]+", " ", n)
    n = re.sub(r"^the ", "", n.strip())
    return re.sub(r"\s+", " ", n).strip()


def keep(row: dict) -> bool:
    return (
        row["STABBR"] in STATES
        and row["CYACTIVE"].strip() == "1"
        and row["DEGGRANT"].strip() == "1"
        and row["ICLEVEL"].strip() in {"1", "2"}  # 4-year or 2-year
        and row["SECTOR"].strip() in {"1", "2", "3", "4", "5", "6"}
    )


def build(csv_path: Path, extra_names: list[str]) -> list[list[str]]:
    known = {}
    for info in json.loads(PORTALS.read_text(encoding="utf-8")).values():
        known[norm(info["school"])] = info["school"]
    for name in extra_names:
        known.setdefault(norm(name), name)

    seen: dict[str, list[str]] = {}
    with open(csv_path, encoding="utf-8-sig", errors="replace", newline="") as f:
        for row in csv.DictReader(f):
            if not keep(row):
                continue
            raw = " ".join(row["INSTNM"].split())
            if raw in SKIP:
                continue
            name = SAME_AS.get(raw) or known.get(norm(raw)) or known.get(norm(tidy(raw))) or tidy(raw)
            alias = " ".join(row["IALIAS"].split())
            alias = "" if alias in {"-2", "."} else alias[:MAX_ALIAS]
            key = norm(name)
            if key in seen:  # branch campuses with the same name: keep one
                continue
            seen[key] = [name, row["STABBR"], alias]
    return sorted(seen.values(), key=lambda r: r[0].lower())


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("csv", type=Path)
    ap.add_argument("--names", type=Path, help="JSON list of college names ScholarMatch uses")
    ap.add_argument("--out", type=Path, default=OUT)
    args = ap.parse_args(argv)
    extra = json.loads(args.names.read_text(encoding="utf-8-sig")) if args.names else []
    rows = build(args.csv, extra)
    args.out.write_text(json.dumps(rows, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    print(json.dumps({"out": str(args.out), "colleges": len(rows)}))


if __name__ == "__main__":
    main()

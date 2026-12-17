"""
tests/test_daily_discovery.py
---------------------------------
The daily 5am run inserts scholarships with no human review, so every
safety check in scraper/daily_discovery.py gets a test that tries to sneak
a bad listing past it. All pure -- no network, no database.

Run with:
    cd backend
    pytest tests/test_daily_discovery.py
"""

from datetime import date

import pytest

from scraper.daily_discovery import (
    school_for,
    ExistingIndex,
    MAX_DAYS_TO_DEADLINE,
    _same_site,
    amount_variants,
    deadline_variants,
    fee_red_flag,
    normalize_text,
    title_on_page,
    validate_fields,
    verify_page_content,
)

TODAY = date(2026, 11, 2)


def good_candidate(**overrides):
    c = {
        "title": "Rivera Family STEM Scholarship",
        "organization": "Rivera Community Foundation",
        "source_url": "https://www.riverafoundation.org/scholarships/stem",
        "description": "Supports high school seniors planning to study a STEM field at an accredited college.",
        "amount": 5000,
        "deadline": "2027-03-15",
        "grade_levels": ["12"],
        "states": ["TX"],
        "demographics": [],
        "majors": ["engineering"],
        "interests": ["stem"],
        "min_gpa": 3.0,
        "award_frequency": "one_time",
        "num_awards": 4,
        "evidence": "Four awards of $5,000 each will be given to graduating seniors.",
        "essay_required": False,
    }
    c.update(overrides)
    return c


GOOD_PAGE = """
<nav>Home | About | Donate</nav>
The Rivera Family STEM Scholarship supports Texas high school seniors.
Four awards of $5,000 each will be given to graduating seniors.
Applications are due March 15, 2027. There is no application fee.
Eligibility: minimum 3.0 GPA, planning to study engineering, math or science.
""" * 2


# --- Field checks -----------------------------------------------------------

def test_good_candidate_passes_field_checks():
    assert validate_fields(good_candidate(), TODAY) == []


@pytest.mark.parametrize(
    "overrides, expected",
    [
        ({"amount": 50}, "outside"),
        ({"amount": 5_000_000}, "outside"),
        ({"amount": "5000"}, "must be a number"),
        ({"amount": True}, "must be a number"),
        ({"deadline": "2026-10-01"}, "has passed"),
        ({"deadline": "2026-11-03"}, "under"),
        ({"deadline": "2029-01-01"}, "implausibly far"),
        ({"deadline": "March 15"}, "YYYY-MM-DD"),
        ({"deadline": None}, "not marked rolling"),
        ({"source_url": "http://riverafoundation.org/x"}, "https"),
        ({"source_url": "https://www.fastweb.com/college-scholarships/123"}, "aggregator"),
        ({"source_url": "https://scholarships.bold.org/rivera"}, "aggregator"),
        ({"source_url": "https://bit.ly/abc123"}, "aggregator"),
        ({"source_url": "https://riverafoundation.org/flyer.pdf"}, "PDF"),
        ({"grade_levels": []}, "grade_levels"),
        ({"grade_levels": ["11"]}, "unknown grade level"),
        ({"states": ["Texas"]}, "invalid state"),
        ({"demographics": ["gamer"]}, "unknown demographic"),
        ({"min_gpa": 7}, "min_gpa"),
        ({"award_frequency": "monthly"}, "award_frequency"),
        ({"num_awards": 0}, "num_awards"),
        ({"evidence": ""}, "evidence"),
        ({"description": "Short."}, "description"),
        ({"title": ""}, "title"),
    ],
)
def test_bad_fields_are_rejected(overrides, expected):
    problems = validate_fields(good_candidate(**overrides), TODAY)
    assert any(expected in p for p in problems), problems


def test_rolling_scholarship_without_deadline_is_allowed():
    assert validate_fields(good_candidate(deadline=None, rolling=True), TODAY) == []


def test_deadline_window_edges():
    assert validate_fields(good_candidate(deadline="2026-11-05"), TODAY) == []
    far = date.fromordinal(TODAY.toordinal() + MAX_DAYS_TO_DEADLINE).isoformat()
    assert validate_fields(good_candidate(deadline=far), TODAY) == []


# --- Page proof -------------------------------------------------------------

def test_good_page_verifies():
    assert verify_page_content(good_candidate(), GOOD_PAGE) == []


def test_wrong_amount_is_caught():
    problems = verify_page_content(good_candidate(amount=10000), GOOD_PAGE)
    assert any("amount" in p for p in problems)


def test_amount_is_not_matched_inside_a_bigger_number():
    page = GOOD_PAGE.replace("$5,000", "$15,000")
    problems = verify_page_content(good_candidate(evidence="Applications are due March 15, 2027."), page)
    assert any("amount" in p for p in problems)


def test_wrong_deadline_is_caught():
    problems = verify_page_content(good_candidate(deadline="2027-04-15"), GOOD_PAGE)
    assert any("deadline" in p for p in problems)


@pytest.mark.parametrize(
    "written",
    ["March 15, 2027", "Mar. 15", "march 15th", "15 March 2027", "3/15/2027", "03/15/2027", "2027-03-15"],
)
def test_deadline_formats_are_recognized(written):
    page = normalize_text(f"Deadline: {written}. " + "filler text " * 30)
    variants = deadline_variants(date(2027, 3, 15))
    assert any(v in page for v in variants), (written, variants)


def test_made_up_scholarship_name_is_caught():
    problems = verify_page_content(good_candidate(title="Hernandez Robotics Award"), GOOD_PAGE)
    assert any("name not found" in p for p in problems)


def test_paraphrased_evidence_is_caught():
    problems = verify_page_content(good_candidate(evidence="They give out several $5,000 prizes to seniors."), GOOD_PAGE)
    assert any("evidence" in p for p in problems)


def test_application_fee_is_caught():
    page = GOOD_PAGE.replace("There is no application fee.", "A $25 application fee is required.")
    problems = verify_page_content(good_candidate(), page)
    assert any("fee" in p for p in problems)


@pytest.mark.parametrize(
    "text, flagged",
    [
        ("there is no application fee", False),
        ("applying is free; no processing fee", False),
        ("we will never charge an application fee", False),
        ("a $30 processing fee applies", True),
        ("the grant covers tuition and admission/application fees", False),
        ("you must pay to apply", True),
    ],
)
def test_fee_negation_handling(text, flagged):
    assert (fee_red_flag(text) is not None) == flagged


def test_blank_or_js_only_page_is_rejected():
    problems = verify_page_content(good_candidate(), "<div id='root'></div>")
    assert any("almost no readable text" in p for p in problems)


def test_amount_variants():
    assert "5 000" in amount_variants(5000)
    assert "5k" in amount_variants(5000)
    assert "2 500" in amount_variants(2500)


def test_title_matching_ignores_generic_words():
    page = normalize_text("Apply for the Rivera Family STEM award today " * 10)
    assert title_on_page("Rivera Family STEM Scholarship Program", page)
    assert not title_on_page("Okafor Nursing Scholarship", page)


# --- Redirects & dedupe -----------------------------------------------------

def test_same_site_allows_subdomains_but_not_other_sites():
    assert _same_site("https://www.example.org/a", "https://apply.example.org/b")
    assert not _same_site("https://example.org/a", "https://hugedomains.com/domain/example.org")


def test_duplicates_are_detected_three_ways():
    index = ExistingIndex()
    index.add("Rivera Family STEM Scholarship", "Rivera Community Foundation", "https://riverafoundation.org/stem/")
    assert index.duplicate_reason("Rivera Family STEM Scholarship", "Rivera Community Foundation", "https://x.org") == "same title and organization"
    assert index.duplicate_reason("Totally Different", "Other Org", "https://www.riverafoundation.org/stem") == "same official URL"
    assert "near-identical" in index.duplicate_reason("Rivera Family STEM Scholarships", "Rivera Community Foundation", "https://y.org")
    assert index.duplicate_reason("Rivera Arts Scholarship", "Rivera Community Foundation", "https://z.org") is None


def test_same_program_under_a_different_org_name_is_a_duplicate():
    # Real case: the database had "Ron Brown Scholar Program" filed under
    # "Ron Brown Scholar Fund"; research found it as "... Program".
    index = ExistingIndex()
    index.add("Ron Brown Scholar Program", "Ron Brown Scholar Fund", "https://www.ronbrown.org/")
    assert index.duplicate_reason(
        "Ron Brown Scholar Program", "Ron Brown Scholar Program", "https://ronbrown.org/ron-brown-scholarship/"
    ) is not None
    assert index.duplicate_reason(
        "Ron Brown Signature Scholarship", "RBSP", "https://ronbrown.org/ron-brown-scholarship/"
    ) is not None


def test_separate_awards_from_one_foundation_are_not_duplicates():
    index = ExistingIndex()
    index.add("Coolidge Scholarship", "Calvin Coolidge Presidential Foundation", "https://coolidgescholars.org/")
    assert index.duplicate_reason(
        "Coolidge Senator John Heinz Scholarship", "Calvin Coolidge Foundation", "https://coolidgescholars.org/heinz"
    ) is None


def test_shared_names_and_endings_are_not_duplicates():
    # Real cases from the Maryland batch: different people's memorial funds,
    # different class years, and two separate state programs.
    index = ExistingIndex()
    index.add("Charm Satree Memorial Scholarship", "Salisbury University", "https://salisbury.academicworks.com/opportunities/1")
    index.add("Allegany High School Class of 1948", "Allegany College of Maryland", "https://allegany.academicworks.com/opportunities/2")
    index.add("Maryland State Delegate Scholarship", "MHEC", "https://mhec.maryland.gov/delegate")
    assert index.duplicate_reason(
        "Paul S. Andrews Memorial Scholarship", "Salisbury University", "https://salisbury.academicworks.com/opportunities/3"
    ) is None
    assert index.duplicate_reason(
        "Allegany High School Class of 1962", "Allegany College of Maryland", "https://allegany.academicworks.com/opportunities/4"
    ) is None
    assert index.duplicate_reason("Maryland Senatorial Scholarship", "MHEC", "https://mhec.maryland.gov/senatorial") is None


def test_each_school_on_a_shared_portal_is_its_own_site():
    index = ExistingIndex()
    index.add("Keith Grier Scholarship", "Towson University", "https://towson.academicworks.com/opportunities/1")
    # Same wording at a different school on the same platform is a different award...
    assert index.duplicate_reason(
        "Keith Grier Scholarship Fund", "Other College", "https://csmd.academicworks.com/opportunities/9"
    ) is None
    # ...but still a duplicate at the same school.
    assert index.duplicate_reason(
        "Keith Grier Scholarship Fund", "Towson U", "https://towson.academicworks.com/opportunities/9"
    ) is not None


def test_same_name_at_two_different_colleges_is_not_a_duplicate():
    # Real case: Colorado and another state's college each had their own
    # "Stewart Family Scholarship"; the second was wrongly dropped.
    index = ExistingIndex()
    index.add("Stewart Family Scholarship", "Texas Woman's University",
              "https://twu.academicworks.com/opportunities/1", "Texas Woman's University")
    assert index.duplicate_reason(
        "Stewart Family Scholarship", "Western Colorado University",
        "https://western.academicworks.com/opportunities/5", "Western Colorado University",
    ) is None
    # The same college listing it twice is still a duplicate.
    assert index.duplicate_reason(
        "Stewart Family Scholarship", "TWU",
        "https://other.example.org/x", "Texas Woman's University",
    ) is not None


def test_a_national_award_name_still_blocks_a_college_copy():
    index = ExistingIndex()
    index.add("Ron Brown Scholar Program", "Ron Brown Scholar Fund", "https://www.ronbrown.org/")
    assert index.duplicate_reason(
        "Ron Brown Scholar Program", "Some College", "https://sc.academicworks.com/opportunities/1", "Some College"
    ) is not None
    # And a college award's name blocks an any-school copy of it.
    index.add("Smith Award", "A College", "https://a.academicworks.com/opportunities/1", "A College")
    assert index.duplicate_reason("Smith Award", "Smith Foundation", "https://smith.org") is not None


def test_external_ids_differ_for_same_named_awards():
    from datetime import date

    from scraper.daily_discovery import _build_row

    base = {
        "title": "Stewart Family Scholarship", "organization": "A College", "description": "d",
        "amount": 500, "deadline": "2027-04-01", "grade_levels": ["college_1"], "states": ["CO"],
        "demographics": [], "majors": [], "interests": [], "award_frequency": "unknown",
        "essay_required": False, "evidence": "Deadline 04/01/2027",
    }
    a = _build_row({**base, "source_url": "https://a.academicworks.com/opportunities/1"}, "s", date(2026, 12, 17))
    b = _build_row({**base, "source_url": "https://b.academicworks.com/opportunities/1"}, "s", date(2026, 12, 17))
    assert a.external_id != b.external_id


# ---------------------------------------------------------------------------
# JavaScript-rendered pages
# ---------------------------------------------------------------------------

class _FakeResponse:
    def __init__(self, html):
        self.text = html
        self.status_code = 200
        self.url = "https://grants.example.gov/award"
        self.headers = {"Content-Type": "text/html"}


RENDERED = "Example State Grant awards up to $2,000 per year to residents. " * 10


def test_js_only_page_is_rerendered(monkeypatch):
    import scraper.daily_discovery as dd

    monkeypatch.setattr(dd.requests, "get", lambda *a, **k: _FakeResponse("<div id=app></div>"))
    monkeypatch.setattr(dd, "render_page", lambda url: (RENDERED, url))
    text, final_url, err = dd.fetch_page("https://grants.example.gov/award")
    assert err == "" and "$2,000" in text and final_url == "https://grants.example.gov/award"


def test_plain_page_skips_the_browser(monkeypatch):
    import scraper.daily_discovery as dd

    def boom(url):
        raise AssertionError("browser should not run for a readable page")

    monkeypatch.setattr(dd.requests, "get", lambda *a, **k: _FakeResponse(f"<p>{RENDERED}</p>"))
    monkeypatch.setattr(dd, "render_page", boom)
    text, _, err = dd.fetch_page("https://grants.example.gov/award")
    assert err == "" and "$2,000" in text


def test_failed_render_keeps_the_empty_page(monkeypatch):
    import scraper.daily_discovery as dd

    monkeypatch.setattr(dd.requests, "get", lambda *a, **k: _FakeResponse("<div id=app></div>"))
    monkeypatch.setattr(dd, "render_page", lambda url: (None, url))
    text, _, _ = dd.fetch_page("https://grants.example.gov/award")
    assert verify_page_content({"title": "x", "amount": 500}, text)[0].startswith("official page has almost no readable text")


def test_two_digit_year_deadline_matches():
    page = normalize_text("Applications are due 3/1/27 at midnight.")
    assert any(v in page for v in deadline_variants(date(2027, 3, 1)))


def test_residency_in_description_requires_states():
    from scraper.daily_discovery import residency_mentioned

    assert residency_mentioned("Grant for DC residents attending public universities nationwide")
    assert residency_mentioned("Open to residents of Indiana pursuing nursing")
    assert residency_mentioned("For Texas high school seniors with a 3.0 GPA")
    assert residency_mentioned("For US citizens or permanent residents of Hispanic heritage") is None
    assert residency_mentioned("Finalists fly to Washington DC for the finals") is None


def test_single_state_awards_get_a_smaller_applicant_pool():
    from scraper.daily_discovery import estimate_applicant_pool
    assert estimate_applicant_pool(500) == 800
    assert estimate_applicant_pool(500, ["MD"]) == 80
    assert estimate_applicant_pool(2000, ["MD", "DC"]) == 2500  # multi-state stays national-sized



def test_essay_requirement_must_be_decided():
    from scraper.daily_discovery import validate_fields
    from datetime import date
    problems = validate_fields(good_candidate(essay_required=None), date(2026, 11, 10))
    assert any("essay_required" in p for p in problems)


def test_essay_answer_must_match_the_page():
    from scraper.daily_discovery import essay_mismatch
    no_essay_page = "Award $500. Deadline 01/31/2027. Must have a 2.0 GPA."
    essay_page = "Award $500. Applicants must submit a 500-word essay on their goals."
    prompt_page = "Supplemental Questions Please describe your community service."
    says_none = "Quick application, no essay required. Award $500."
    assert essay_mismatch(False, no_essay_page) is None
    assert essay_mismatch(True, no_essay_page)          # claims an essay the page never asks for
    assert essay_mismatch(True, essay_page) is None
    assert essay_mismatch(False, essay_page)            # hides an essay the page asks for
    assert essay_mismatch(True, prompt_page) is None    # a describe-your question counts
    assert essay_mismatch(False, says_none) is None
    assert essay_mismatch(True, says_none)


def test_school_comes_from_the_college_portal_or_an_explicit_field():
    portal = {"source_url": "https://salisbury.academicworks.com/opportunities/123", "organization": "Salisbury University"}
    assert school_for(portal) == "Salisbury University"
    assert school_for({"source_url": "https://mhec.maryland.gov/x", "organization": "MHEC"}) is None
    assert school_for({"source_url": "https://example.org/x", "organization": "X", "school": "Towson University"}) == "Towson University"


def test_amount_varies_candidates_skip_the_amount_but_need_varies_on_the_page():
    from scraper.daily_discovery import VARIES_ON_PAGE, validate_fields
    assert VARIES_ON_PAGE.search("Award Varies Deadline 01/01/2027")
    assert VARIES_ON_PAGE.search("Award $0.00 Deadline 12/01/2026")
    assert not VARIES_ON_PAGE.search("Award $1,000.00 Deadline 12/01/2026")
    assert validate_fields(good_candidate(amount=None, amount_varies=True), TODAY) == []
    assert validate_fields(good_candidate(amount=500, amount_varies=True), TODAY) == ["amount_varies is true, so amount must be left out"]
    assert "amount must be a number" in validate_fields(good_candidate(amount=None), TODAY)


def test_general_application_essay_is_proven_on_the_colleges_page(monkeypatch):
    import scraper.daily_discovery as dd

    page = "<html><body><p>Tips: The information you provide in your essay should explain your goals.</p></body></html>"
    monkeypatch.setattr(dd, "_SOURCE_PAGES", {"https://college.edu/scholarships": page})
    c = good_candidate(essay_required=True, essay_source_url="https://college.edu/scholarships",
                       essay_source_quote="The information you provide in your essay should explain your goals.")
    assert dd.general_app_essay_problem(c) is None
    assert "not found" in dd.general_app_essay_problem({**c, "essay_source_quote": "Your essay must be 500 words."})
    assert dd.general_app_essay_problem({**c, "essay_required": False}).startswith("essay_source_url is only")
    assert dd.general_app_essay_problem(good_candidate()) is None  # ordinary listings are untouched


def test_statement_of_educational_goals_counts_as_written_answer():
    from scraper.daily_discovery import essay_mismatch
    page = "Recipients are selected on the basis of a statement of educational and career goals and objectives."
    assert essay_mismatch(True, page) is None

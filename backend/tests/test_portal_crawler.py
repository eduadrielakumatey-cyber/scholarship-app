from datetime import date

import pytest

from scraper import portal_crawler as pc

TODAY = date(2026, 12, 16)


def page(title="Smith Family Scholarship", body="<p>Open to nursing majors with junior or senior class standing and a 3.0 GPA.</p>",
         award="$1,500.00", deadline="03/01/2027", footer="You will be automatically considered based on your completed General Application."):
    return f"""<html><body><div class="container center-block">
    <section class="main_content js-opportunity">
      <header class="section-header main"><h3>{title}</h3><p>{body}</p></header>
      <div class="full-width-rows">
        <dl><dt>Award</dt><dd>{award}</dd></dl>
        <dl><dt>Deadline</dt><dd>{deadline}</dd></dl>
      </div>
      <div class="sticky-form-footer"><p>{footer}</p></div>
    </section></div></body></html>"""


ITEM = {"id": "1", "url": "https://x.academicworks.com/opportunities/1", "amount": 1500.0, "deadline": date(2027, 3, 1)}


def test_candidate_has_every_field_the_gate_needs():
    c, why = pc.candidate_from_page(ITEM, page(), "Example University", "TX", two_year=False)
    assert why == ""
    assert c["title"] == "Smith Family Scholarship"
    assert c["organization"] == c["school"] == "Example University"
    assert c["states"] == ["TX"]
    assert c["amount"] == 1500 and c["deadline"] == "2027-03-01"
    assert c["evidence"] == "Deadline 03/01/2027"
    assert c["essay_required"] is False
    assert c["grade_levels"] == ["college_3", "college_4"]
    assert c["description"].startswith("For students at Example University. Open to nursing majors")


def test_listing_without_eligibility_text_is_skipped():
    c, why = pc.candidate_from_page(ITEM, page(body=""), "Example University", "TX", two_year=False)
    assert c is None and "description" in why


def test_deadline_must_be_on_the_page():
    c, why = pc.candidate_from_page(ITEM, page(deadline="04/01/2027"), "Example University", "TX", two_year=False)
    assert c is None and "deadline" in why


def test_essay_page_is_marked_essay():
    body = "<p>Applicants must submit a 500-word essay describing their career goals in nursing.</p>"
    c, _ = pc.candidate_from_page(ITEM, page(body=body), "Example University", "TX", two_year=False)
    assert c["essay_required"] is True


def test_unclear_writing_prompt_is_skipped_not_guessed():
    body = "<p>Open to all majors. Please describe your involvement on campus in the application.</p>"
    c, why = pc.candidate_from_page(ITEM, page(body=body), "Example University", "TX", two_year=False)
    assert c is None and "essay" in why


def test_nomination_awards_are_skipped():
    body = "<p>This award is by nomination from the department chair to an outstanding biology major.</p>"
    c, why = pc.candidate_from_page(ITEM, page(body=body), "Example University", "TX", two_year=False)
    assert c is None and "nomination" in why


@pytest.mark.parametrize(
    "text,two_year,expected",
    [
        ("Open to all full-time students.", False, ["college_1", "college_2", "college_3", "college_4"]),
        ("Open to all full-time students.", True, ["college_1", "college_2"]),
        ("Must have junior or senior class standing.", False, ["college_3", "college_4"]),
        ("For upper division students in engineering.", False, ["college_3", "college_4"]),
        ("For incoming freshmen from Travis County.", False, ["12", "college_1", "college_2", "college_3", "college_4"]),
        ("For students graduating from a high school in Morgan County.", False,
         ["12", "college_1", "college_2", "college_3", "college_4"]),
        ("For graduate students in the MBA program.", False, ["college_5plus"]),
        ("Open to undergraduate or graduate students in education.", False,
         ["college_1", "college_2", "college_3", "college_4", "college_5plus"]),
        ("Preference to a high school senior who attended camp.", False,
         ["12", "college_1", "college_2", "college_3", "college_4"]),
    ],
)
def test_grade_levels(text, two_year, expected):
    assert pc.grade_levels(text, two_year) == expected


@pytest.mark.parametrize(
    "text,amount",
    [("$500", 500.0), ("$1,500.00", 1500.0), ("$300,000", 300000.0), ("Varies", None), ("$0.00", None), ("$100", None), ("$500 - $1,000", None)],
)
def test_amounts(text, amount):
    assert pc._amount(text) == amount


def test_deadline_window():
    assert pc._deadline_ok(date(2027, 3, 1), TODAY)
    assert not pc._deadline_ok(date(2026, 12, 17), TODAY)  # too soon
    assert not pc._deadline_ok(date(2028, 6, 1), TODAY)  # too far


def test_listing_rows_filtered(monkeypatch):
    rows = """<table>
      <tr><td>$500</td><th><a href="/opportunities/11">A</a></th><td>Deadline 03/01/2027</td></tr>
      <tr><td>Varies</td><th><a href="/opportunities/12">B</a></th><td>Deadline 03/01/2027</td></tr>
      <tr><td>$900</td><th><a href="/opportunities/13">C</a></th><td>Ended</td></tr>
      <tr><td>$700</td><th><a href="/opportunities/14">D</a></th><td>Deadline 12/17/2026</td></tr>
    </table>"""
    pages = {1: rows, 2: rows}  # page 2 repeats page 1: crawl stops
    monkeypatch.setattr(pc, "_get", lambda url: pages.get(int(url.split("page=")[1])))
    got = pc.list_opportunities("x", TODAY)
    assert [g["id"] for g in got] == ["11"]
    assert got[0]["amount"] == 500.0 and got[0]["deadline"] == date(2027, 3, 1)


def test_portal_directory_is_sane():
    portals = pc.load_portals()
    assert len(portals) >= 300
    from app.utils.validators import US_STATE_CODES

    for sub, info in portals.items():
        assert info["state"] in US_STATE_CODES, sub
        assert info["school"] and "|" not in info["school"] and "Opportunities" not in info["school"], sub

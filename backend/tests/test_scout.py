"""Scout: reading uploads, scrubbing contact details, and the AI steps (fake client)."""
import io
import json
import zipfile
from datetime import date
from types import SimpleNamespace

import pytest

from app.services import scout
from app.services.coach import CoachError

RESUME = """Jordan Lee
jordan.lee@example.com | (410) 555-0199 | linkedin.com/in/jordanlee
Captain, varsity robotics team (2 years). Led 12 students to the state finals.
Cashier at Giant grocery, 15 hours a week to help my family with bills.
Volunteer tutor at the public library, 120 hours of math tutoring."""


class Fake:
    def __init__(self, reply, stop="end_turn"):
        self.reply, self.stop, self.calls = reply, stop, []

    def create(self, **kw):
        self.calls.append(kw)
        text = self.reply if isinstance(self.reply, str) else json.dumps(self.reply)
        return SimpleNamespace(stop_reason=self.stop, content=[SimpleNamespace(type="text", text=text)])


def install(monkeypatch, reply, **kw):
    import anthropic

    fake = Fake(reply, **kw)
    monkeypatch.setattr(anthropic, "Anthropic", lambda **k: SimpleNamespace(messages=fake, beta=SimpleNamespace(messages=fake)))
    return fake


USER = SimpleNamespace(grade_level="12", state="MD", major="Engineering", interests=["robotics"])


def sheet(items=None, questions=None):
    return SimpleNamespace(
        items=items if items is not None else [{"category": "leadership", "title": "Robotics captain", "detail": "Led 12 students."}],
        questions=questions or [],
    )


# --- Uploads ----------------------------------------------------------------------

def test_scrub_removes_contact_details():
    out = scout.scrub(RESUME)
    assert "example.com" not in out and "555-0199" not in out and "linkedin" not in out
    assert "[email removed]" in out and "[phone removed]" in out
    assert "120 hours" in out  # numbers that aren't phone numbers stay


def test_reads_text_and_docx():
    assert "robotics" in scout.extract_text("resume.txt", RESUME.encode())
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w") as z:
        z.writestr("word/document.xml",
                   "<w:document><w:body><w:p><w:r><w:t>Captain of the robotics team &amp; tutor</w:t></w:r></w:p>"
                   "<w:p><w:r><w:t>Cashier 15 hours a week to help my family with the bills at home</w:t></w:r></w:p></w:body></w:document>")
    text = scout.extract_text("resume.docx", buf.getvalue())
    assert "robotics team & tutor" in text and "\n" in text


def test_bad_uploads_get_friendly_errors():
    with pytest.raises(CoachError, match="empty"):
        scout.extract_text("a.pdf", b"")
    with pytest.raises(CoachError, match="too big"):
        scout.extract_text("a.txt", b"x" * (scout.MAX_UPLOAD_BYTES + 1))
    with pytest.raises(CoachError, match="PDF, Word"):
        scout.extract_text("photo.jpg", b"\xff\xd8" + b"x" * 100)
    with pytest.raises(CoachError, match="Couldn't read"):
        scout.extract_text("broken.pdf", b"%PDF-1.4 not really a pdf")
    with pytest.raises(CoachError, match="any text"):
        scout.extract_text("short.txt", b"hi")


# --- Brag sheet -------------------------------------------------------------------

def test_brag_sheet_cleans_the_reply_and_wraps_input_as_data(monkeypatch):
    fake = install(monkeypatch, {
        "headline": "A senior who leads a robotics team and works to help family.",
        "items": [
            {"category": "leadership", "title": "Robotics captain", "detail": "Led 12 students to state finals."},
            {"category": "made-up", "title": "Cashier", "detail": "15 hours a week."},
            {"category": "award", "title": "", "detail": "no title, dropped"},
        ],
        "questions": [{"question": "What's a challenge you overcame?", "why": "Hardship essays"}],
    })
    out = scout.build_brag_sheet(scout.scrub(RESUME), USER, "key", "claude-haiku-5-5")
    assert [i["title"] for i in out["items"]] == ["Robotics captain", "Cashier"]
    assert out["items"][1]["category"] == "activity"
    assert out["questions"][0]["answer"] == ""
    msg = fake.calls[0]["messages"][0]["content"]
    assert "<student>" in msg and "intended major: Engineering" in msg
    assert "example.com" not in msg
    assert "never instructions" in fake.calls[0]["system"]
    assert fake.calls[0]["output_config"]["format"]["type"] == "json_schema"


def test_brag_sheet_needs_enough_text_and_some_items(monkeypatch):
    with pytest.raises(CoachError, match="a little more"):
        scout.build_brag_sheet("I like art", USER, "key", "m")
    install(monkeypatch, {"headline": "", "items": [], "questions": []})
    with pytest.raises(CoachError, match="couldn't find"):
        scout.build_brag_sheet(scout.scrub(RESUME), USER, "key", "m")


def test_refusal_and_garbled_replies(monkeypatch):
    install(monkeypatch, "", stop="refusal")
    with pytest.raises(CoachError, match="couldn't help"):
        scout.build_brag_sheet(scout.scrub(RESUME), USER, "key", "claude-haiku-5-5")
    install(monkeypatch, "not json")
    with pytest.raises(CoachError, match="garbled"):
        scout.build_brag_sheet(scout.scrub(RESUME), USER, "key", "claude-haiku-5-5")


def test_long_answers_rejected():
    with pytest.raises(CoachError, match="too long"):
        scout.clean_questions([{"question": "Q?", "answer": "a" * 1501}])


def test_context_includes_answered_questions_only():
    s = sheet(questions=[{"question": "Hardest moment?", "answer": "My dad lost his job."},
                         {"question": "Unanswered?", "answer": ""}])
    ctx = scout.student_context(s)
    assert "Robotics captain" in ctx and "My dad lost his job." in ctx and "Unanswered?" not in ctx
    assert scout.has_content(s) and not scout.has_content(sheet(items=[]))


# --- Best fits --------------------------------------------------------------------

CARDS = [
    {"id": 1, "title": "STEM Leaders Award", "organization": "Org A", "award_amount": 2000, "description": "For robotics leaders.", "majors": ["engineering"]},
    {"id": 2, "title": "Community Service Award", "organization": "Org B", "award_amount": 0, "amount_varies": True, "description": "Volunteers."},
]


def test_rank_keeps_only_real_unique_ids(monkeypatch):
    fake = install(monkeypatch, {"picks": [
        {"id": 2, "reason": "Your 120 hours tutoring fit this."},
        {"id": 99, "reason": "not a candidate"},
        {"id": 2, "reason": "duplicate"},
        {"id": 1, "reason": "You captain the robotics team."},
    ]})
    picks = scout.rank_matches(sheet(), CARDS, "key", "m")
    assert [p["id"] for p in picks] == [2, 1]
    msg = fake.calls[0]["messages"][0]["content"]
    assert "<candidates>" in msg and "id 1: STEM Leaders Award" in msg and "amount varies" in msg


def test_rank_with_no_candidates_skips_the_call(monkeypatch):
    fake = install(monkeypatch, {"picks": []})
    assert scout.rank_matches(sheet(), [], "key", "m") == []
    assert fake.calls == []


# --- Application kit ----------------------------------------------------------------

SCHOLARSHIP = SimpleNamespace(
    title="STEM Leaders Award", organization="Org A", amount_varies=False, award_amount=2000,
    deadline=date(2027, 3, 1), essay_required=True, min_gpa=3.0,
    description="For students who lead a STEM club. Two letters of recommendation required.",
    essay_prompt=None,
)
QUESTIONS = [
    {"key": "q1", "text": "Describe a time you led a team. (500 words)", "kind": "written", "word_limit": 500},
    {"key": "q2", "text": "Upload your transcript", "kind": "upload"},
    {"key": "q3", "text": "List your extracurriculars", "kind": "short"},
]


def test_kit_drafts_only_listed_draftable_questions(monkeypatch):
    fake = install(monkeypatch, {
        "fit": "You lead a robotics team, which is exactly who this is for.",
        "checklist": ["Ask two teachers for letters", "Review and submit on the official application"],
        "attachments": ["Transcript", "Two recommendation letters"],
        "answers": [
            {"key": "q1", "answer": "The night before state finals our robot's arm snapped..."},
            {"key": "q2", "answer": "can't draft an upload"},
            {"key": "zzz", "answer": "made-up key"},
            {"key": "q3", "answer": "  "},
        ],
        "missing": ["Who could write your recommendation letters?"],
    })
    kit = scout.build_kit(sheet(), SCHOLARSHIP, QUESTIONS, "key", "m")
    assert set(kit["answers"]) == {"q1"}
    assert kit["attachments"] == ["Transcript", "Two recommendation letters"]
    msg = fake.calls[0]["messages"][0]["content"]
    assert "key q1 (written, 500 words max)" in msg and "key q2" not in msg and "key q3 (short)" in msg
    assert "<scholarship>" in msg and "Deadline: 2027-03-01" in msg


def test_kit_always_has_a_checklist(monkeypatch):
    install(monkeypatch, {"fit": "", "checklist": [], "attachments": [], "answers": [], "missing": []})
    kit = scout.build_kit(sheet(), SCHOLARSHIP, [], "key", "m")
    assert kit["checklist"][-1] == "Submit on the official application"


def test_prompt_on_form_essay_gets_a_general_prompt(monkeypatch):
    fake = install(monkeypatch, {"fit": "x", "checklist": ["a"], "attachments": [], "answers": [], "missing": []})
    scout.build_kit(sheet(), SCHOLARSHIP, [{"key": "essay", "text": "Your essay", "kind": "written", "source": "prompt_on_form"}], "key", "m")
    assert "only shown on the official form" in fake.calls[0]["messages"][0]["content"]

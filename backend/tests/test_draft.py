"""In-app AI drafts: input checks and the request sent to Claude (fake client)."""
from types import SimpleNamespace

import pytest

from app.services import draft
from app.services.coach import CoachError

ANSWERS = [
    {"label": "A time you led or stepped up", "answer": "I ran my JV soccer team's practices for three weeks after our coach quit."},
    {"label": "Your career goal", "answer": "Physical therapy"},
]
DRAFT = " ".join(["word"] * 120)


class Fake:
    def __init__(self, text=DRAFT, stop="end_turn"):
        self.text, self.stop, self.calls = text, stop, []

    def create(self, **kw):
        self.calls.append(kw)
        return SimpleNamespace(stop_reason=self.stop, content=[SimpleNamespace(type="text", text=self.text)])


def install(monkeypatch, **kw):
    import anthropic

    fake = Fake(**kw)
    monkeypatch.setattr(anthropic, "Anthropic", lambda **k: SimpleNamespace(messages=fake))
    return fake


def test_first_answer_is_required():
    with pytest.raises(CoachError, match="first question"):
        draft.clean_answers([{"label": "Your goals", "answer": "x"}])
    with pytest.raises(CoachError):
        draft.clean_answers({"story": "old shape"})
    with pytest.raises(CoachError):
        draft.clean_answers([])


def test_long_answers_rejected_and_bad_items_dropped():
    with pytest.raises(CoachError, match="too long"):
        draft.clean_answers([{"label": "A", "answer": "a" * 1501}])
    out = draft.clean_answers(ANSWERS + ["junk", {"label": "", "answer": "no label"}, {"label": "Empty", "answer": " "}])
    assert [label for label, _ in out] == ["A time you led or stepped up", "Your career goal"]


def test_labels_are_capped_and_answer_count_limited():
    many = [{"label": "L" * 200, "answer": "a real answer here, long enough"}] * 20
    out = draft.clean_answers(many)
    assert len(out) == draft.MAX_ANSWERS and len(out[0][0]) == draft.MAX_LABEL


def test_message_wraps_answers_and_question_as_data():
    msg = draft.build_user_message(draft.clean_answers(ANSWERS), "Why PT?", 300, "Example Award (Org)")
    assert "<question>Why PT?</question>" in msg
    assert "<about_me>" in msg and "Physical therapy" in msg
    assert "300 words or fewer" in msg


def test_request_uses_given_model_and_a_capped_length(monkeypatch):
    fake = install(monkeypatch)
    assert draft.get_draft(ANSWERS, "Q", None, None, api_key="k", model="claude-haiku-5-5") == DRAFT
    call = fake.calls[0]
    assert call["model"] == "claude-haiku-5-5"
    assert call["max_tokens"] == draft.MAX_TOKENS
    assert "fallbacks" not in call


def test_refusal_and_empty_replies_become_friendly_errors(monkeypatch):
    install(monkeypatch, stop="refusal")
    with pytest.raises(CoachError, match="couldn't write"):
        draft.get_draft(ANSWERS, None, None, None, api_key="k", model="m")
    install(monkeypatch, text="Sure!")
    with pytest.raises(CoachError, match="empty"):
        draft.get_draft(ANSWERS, None, None, None, api_key="k", model="m")


def test_bad_input_never_reaches_the_api(monkeypatch):
    fake = install(monkeypatch)
    with pytest.raises(CoachError):
        draft.get_draft([], None, None, None, api_key="k", model="m")
    assert fake.calls == []


def test_cut_off_draft_is_trimmed_to_last_sentence(monkeypatch):
    long = DRAFT + ". The Dream Award would let me go to school without asking my par"
    install(monkeypatch, text=long, stop="max_tokens")
    out = draft.get_draft(ANSWERS, None, None, None, api_key="k", model="m")
    assert "my par" not in out
    assert out.endswith(draft.CUT_NOTE)
    assert out.split("\n\n")[0].endswith(".")


def test_trim_keeps_complete_text_whole():
    assert draft.trim_to_sentence("One. Two.").startswith("One. Two.\n\n")


def test_ai_limits_default_to_unlimited_with_a_fair_use_cap():
    from flask import Flask

    from app.routes import coach as routes
    from config import BaseConfig

    app = Flask(__name__)
    app.config.from_object(BaseConfig)
    app.config.update(COACH_DAILY_LIMIT=0, DRAFT_DAILY_LIMIT=0, AI_FAIR_USE_CAP=100)
    with app.app_context():
        assert routes._unlimited() and routes._unlimited("draft")
        assert routes._limit() == 100 and routes._limit("draft") == 100
        app.config["DRAFT_DAILY_LIMIT"] = 3  # an operator can still set a real limit
        assert not routes._unlimited("draft") and routes._limit("draft") == 3

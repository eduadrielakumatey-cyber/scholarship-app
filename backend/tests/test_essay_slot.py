"""Essay-required listings always give students somewhere to write."""
from app.services.questions import ESSAY_SLOT_KEY, with_essay_slot


def test_essay_required_with_no_questions_gets_an_essay_box():
    qs = with_essay_slot([], True)
    assert [q["key"] for q in qs] == [ESSAY_SLOT_KEY]
    assert qs[0]["kind"] == "written" and qs[0]["source"] == "prompt_on_form"


def test_null_questions_treated_as_empty():
    assert with_essay_slot(None, True)[0]["key"] == ESSAY_SLOT_KEY


def test_no_box_added_when_a_written_question_exists():
    written = [{"key": "a1", "text": "Describe your goals.", "kind": "written"}]
    assert with_essay_slot(written, True) == written


def test_box_added_when_only_short_questions_exist():
    short = [{"key": "s1", "text": "List your high school.", "kind": "short"}]
    qs = with_essay_slot(short, True)
    assert qs[0] == short[0] and qs[-1]["key"] == ESSAY_SLOT_KEY


def test_no_essay_listings_unchanged():
    assert with_essay_slot([], False) == []
    assert with_essay_slot([], None) == []


def test_input_list_not_mutated():
    original = []
    with_essay_slot(original, True)
    assert original == []

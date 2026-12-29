import json

from ai.eval.run_eval import QUESTIONS, check, score, weak_sentences
from ai.rag_service import NOT_FOUND

ANSWERABLE = {"ticker": "AAPL", "sections": ["1A"], "facts": [["Asia", "China"]]}
UNANSWERABLE = {"ticker": None, "sections": [], "facts": []}
PASSAGE = "Most suppliers are located in Asia, and 14% of them are single sources."


def result(*sources, answer="Most suppliers are located in Asia [1]."):
    return {"answer": answer, "grounded": bool(sources), "citations": [
        {"source_id": i, "ticker": t, "section": s, "fiscal_year": 2025, "passage": PASSAGE}
        for i, (t, s) in enumerate(sources, start=1)]}


def test_every_citation_must_match():
    assert score(ANSWERABLE, result(("AAPL", "1A")))
    assert not score(ANSWERABLE, result(("AAPL", "1A"), ("MSFT", "1A")))
    assert not score(ANSWERABLE, result(("AAPL", "7")))
    assert not score(ANSWERABLE, result())


def test_right_filing_is_not_enough():
    """The case from the review: a made-up number with a citation to the right filing."""
    made_up = check(ANSWERABLE, result(("AAPL", "1A"), answer="Suppliers in Asia cost $99.9 billion [1]."))
    assert made_up == {"citations": True, "figures": False, "facts": True}
    off_topic = check(ANSWERABLE, result(("AAPL", "1A"), answer="Suppliers are important [1]."))
    assert off_topic == {"citations": True, "figures": True, "facts": False}


def test_sentences_far_from_the_passage_are_listed():
    unrelated = "Management expects excellent dividends throughout Asia [1]."
    assert weak_sentences(result(("AAPL", "1A"))) == []
    assert weak_sentences(result(("AAPL", "1A"), answer=unrelated)) == [unrelated]


def test_unanswerable_needs_not_found():
    assert score(UNANSWERABLE, result(answer=NOT_FOUND))
    assert not score(UNANSWERABLE, result(("AAPL", "1A")))


def test_question_set_meets_the_assignment():
    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    assert len(questions) >= 15
    assert sum(q["ticker"] is None for q in questions) >= 3
    assert all(q["facts"] for q in questions if q["ticker"])

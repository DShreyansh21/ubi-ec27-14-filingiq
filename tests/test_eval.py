from ai.eval.run_eval import score
from backend.services.rag_service import NOT_FOUND

ANSWERABLE = {"ticker": "AAPL", "sections": ["1A"]}
UNANSWERABLE = {"ticker": None, "sections": []}


def result(*sources, answer="text [1]"):
    return {"answer": answer, "grounded": bool(sources),
            "citations": [{"ticker": t, "section": s} for t, s in sources]}


def test_every_citation_must_match():
    assert score(ANSWERABLE, result(("AAPL", "1A")))
    assert not score(ANSWERABLE, result(("AAPL", "1A"), ("MSFT", "1A")))
    assert not score(ANSWERABLE, result(("AAPL", "7")))
    assert not score(ANSWERABLE, result())


def test_unanswerable_needs_not_found():
    assert score(UNANSWERABLE, result(answer=NOT_FOUND))
    assert not score(UNANSWERABLE, result(("AAPL", "1A")))

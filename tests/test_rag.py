import pytest
import requests

from ai import rag_service
from backend.db import get_connection
from tests.conftest import make_chunk


def ask(client, headers, question="Where are the suppliers?", **extra):
    return client.post("/chat", json={"question": question, **extra}, headers=headers)


def test_chat_requires_login(client):
    assert client.post("/chat", json={"question": "hello there"}).status_code == 401


def test_answer_has_citation(client, analyst_headers, fake_rag):
    data = ask(client, analyst_headers).json()
    assert data["grounded"] is True
    cited = data["citations"][0]
    assert (cited["ticker"], cited["section"], cited["source_id"]) == ("AAPL", "1A", 1)
    assert cited["passage"] == "Suppliers are in Asia."
    assert cited["url"] == "https://www.sec.gov/Archives/edgar/data/320193/000032019325000001/"


def test_only_used_sources_are_cited(client, analyst_headers, fake_rag):
    fake_rag.chunks = [make_chunk(), make_chunk(cik=789019, ticker="MSFT")]
    fake_rag.reply = "Only the second source matters [2], and [9] does not exist."
    data = ask(client, analyst_headers).json()
    assert [c["ticker"] for c in data["citations"]] == ["MSFT"]
    assert "[9]" not in data["answer"]


def test_weak_matches_never_reach_the_llm(client, analyst_headers, fake_rag):
    fake_rag.chunks = [make_chunk(score=0.1)]
    data = ask(client, analyst_headers).json()
    assert (data["answer"], data["grounded"], data["citations"]) == (rag_service.NOT_FOUND, False, [])
    assert fake_rag.prompts == []


def test_llm_says_not_found(client, analyst_headers, fake_rag):
    fake_rag.reply = rag_service.NOT_FOUND
    assert ask(client, analyst_headers).json()["citations"] == []


def test_answer_without_citation_is_not_grounded(client, analyst_headers, fake_rag):
    fake_rag.reply = "The company plans to open many new stores."
    assert ask(client, analyst_headers).json()["grounded"] is False


def test_llm_down_gives_503(client, analyst_headers, fake_rag):
    fake_rag.reply = requests.ConnectionError("refused")
    assert ask(client, analyst_headers).status_code == 503


@pytest.mark.parametrize("question, ciks, sections", [
    ("What are Intel's risk factors?", [50863], ["1A"]),
    ("Summarise IBM's MD&A", [51143], ["7"]),
    ("Compare Apple and Microsoft on AI", [320193, 789019], None),
    ("What about metadata and pineapples?", None, None),
])
def test_detect_filters(question, ciks, sections):
    assert rag_service.detect_filters(question) == (ciks, sections)


def test_user_filter_wins_over_detected(client, analyst_headers, fake_rag):
    ask(client, analyst_headers, "What does Apple say?", ciks=[789019])
    assert fake_rag.searches[0]["ciks"] == [789019]


def test_vector_search_in_postgres(monkeypatch):
    """Use a stored vector as the query: that same chunk must come back first."""
    with get_connection() as conn, conn.cursor() as cur:
        cur.execute("SELECT id, cik, section, embedding::text FROM filing_sections LIMIT 1")
        row = cur.fetchone()
    if row is None:
        pytest.skip("no filing chunks in this database")
    chunk_id, cik, section, vector = row
    monkeypatch.setattr(rag_service, "embed_query", lambda text: vector)
    found = rag_service.search_chunks("anything", ciks=[cik], sections=[section], top_k=2)
    assert found[0]["id"] == chunk_id
    assert found[0]["score"] == pytest.approx(1, abs=1e-3)
    assert {c["cik"] for c in found} == {cik}
    assert {c["section"] for c in found} == {section}


def test_call_llm_request(monkeypatch):
    sent = {}

    class Reply:
        def raise_for_status(self):
            pass

        def json(self):
            return {"message": {"content": " hi "}}

    def post(url, json, timeout):
        sent.update(json, url=url, timeout=timeout)
        return Reply()

    monkeypatch.setattr(rag_service.requests, "post", post)
    assert rag_service.call_llm("s", "u", timeout=5) == "hi"
    assert sent["url"].endswith("/api/chat")
    assert sent["options"]["temperature"] == 0
    assert sent["timeout"] == 5


def test_missing_citation_is_added_only_with_proof(client, analyst_headers, fake_rag):
    fake_rag.chunks = [
        make_chunk(content="Reality Labs investments will continue."),
        make_chunk(content="Reality Labs loss from operations increased by $1.46 billion, or 8%, in 2025."),
    ]
    fake_rag.reply = "Reality Labs loss from operations increased by $1.46 billion. It will double by 2030."
    data = ask(client, analyst_headers).json()
    assert data["answer"].startswith("Reality Labs loss from operations increased by $1.46 billion. [2]")
    assert data["answer"].endswith("It will double by 2030.")
    assert [c["source_id"] for c in data["citations"]] == [2]


def test_real_answer_survives_an_extra_not_found_sentence(client, analyst_headers, fake_rag):
    fake_rag.reply = f"Most suppliers are located in Asia [1]. {rag_service.NOT_FOUND}"
    data = ask(client, analyst_headers).json()
    assert data["answer"] == "Most suppliers are located in Asia [1]."
    assert data["grounded"] is True


def test_repeated_paragraphs_are_dropped():
    old = make_chunk(content="Our business depends on suppliers located in China, India and Japan today.")
    new = make_chunk(content="Our business depends on suppliers located in China, India and Vietnam today.")
    other = make_chunk(content="Revenue grew because customers bought more cloud services this year.")
    assert rag_service.drop_duplicates([new, old, other]) == [new, other]


def test_exact_words_beat_a_slightly_closer_vector(monkeypatch):
    """Two passages with almost the same vector: the one with the asked words must win."""
    near, far = "[1" + ",0" * 383 + "]", "[1,0.1" + ",0" * 382 + "]"
    monkeypatch.setattr(rag_service, "embed_query", lambda text: near)
    rows = [(9001, "Employees may leave us for other firms.", near),
            (9002, "Traffic acquisition costs are paid to browser partners.", far)]
    with get_connection() as conn, conn.cursor() as cur:
        for index, content, vector in rows:
            cur.execute(
                "INSERT INTO filing_sections (cik, accession_number, fiscal_year, section, chunk_index, "
                "content, embedding) VALUES (1652044, 'pytest', 1900, '7', %s, %s, %s::vector)",
                (index, content, vector),
            )
    try:
        found = rag_service.search_chunks("What are traffic acquisition costs?", fiscal_years=[1900])
    finally:
        with get_connection() as conn, conn.cursor() as cur:
            cur.execute("DELETE FROM filing_sections WHERE accession_number = 'pytest'")
    assert [c["chunk_index"] for c in found] == [9002, 9001]


def test_grouped_citations_link_every_source(client, analyst_headers, fake_rag):
    fake_rag.chunks = [make_chunk(), make_chunk(section="7"), make_chunk(cik=789019, ticker="MSFT")]
    fake_rag.reply = "Components come from single or limited sources. [1, 2, 3]"
    data = ask(client, analyst_headers).json()
    assert [c["source_id"] for c in data["citations"]] == [1, 2, 3]
    assert data["answer"].endswith("[1][2][3]")


@pytest.mark.parametrize("question, topic", [
    ("Which peers mention interest rate risk?", ("interest rate", "interest rate risk")),
    ("What companies discuss supply chain in their risk factors?", ("supply chain", "supply chain")),
    ("Which of them disclose climate change risks?", ("climate change", "climate change risks")),
    ("What supply chain risks does Apple disclose?", None),
    ("How did Cisco explain the margin decline?", None),
])
def test_peer_topic(question, topic):
    assert rag_service.peer_topic(question) == topic


def test_peer_question_lists_every_company(client, analyst_headers, monkeypatch):
    texts = {  # cik -> passage
        320193: "We sell phones. Changes in interest rates could reduce the value of our investments.",
        789019: "An increase in interest rate levels may hurt demand.",
        50863: "People with an interest in chips read this. Exchange rates move.",
    }
    vector = "[1" + ",0" * 383 + "]"
    monkeypatch.setattr(rag_service, "embed_query", lambda text: vector)
    with get_connection() as conn, conn.cursor() as cur:
        for index, (cik, text) in enumerate(texts.items()):
            cur.execute(
                "INSERT INTO filing_sections (cik, accession_number, fiscal_year, section, chunk_index, "
                "content, embedding) VALUES (%s, 'pytest', 1900, '7', %s, %s, %s::vector)",
                (cik, index, text, vector),
            )
    try:
        resp = ask(client, analyst_headers, "Which peers mention interest rate risk?", ciks=list(texts))
    finally:
        with get_connection() as conn, conn.cursor() as cur:
            cur.execute("DELETE FROM filing_sections WHERE accession_number = 'pytest'")
    data = resp.json()
    assert data["mode"] == "search"
    assert {"AAPL", "MSFT"} <= {c["ticker"] for c in data["citations"]}
    assert "INTC" not in {c["ticker"] for c in data["citations"]}
    assert "No mention found: INTC." in data["answer"]


def test_peer_question_without_any_match(client, analyst_headers, monkeypatch):
    monkeypatch.setattr(rag_service, "embed_query", lambda text: "[1" + ",0" * 383 + "]")
    data = ask(client, analyst_headers, "Which peers mention purple submarine tickets?").json()
    assert data["answer"] == rag_service.NOT_FOUND


@pytest.mark.parametrize("passage, expected", [
    # The stem of "interest" must not match "International"
    ("We have three segments: North America, International, and AWS. Changes in interest rates may "
     "reduce our income and raise our costs.",
     "Changes in interest rates may reduce our income and raise our costs."),
    # "U.S." does not end a sentence, and a table row loses against a sentence
    ("5.50% 2055 750 750 interest rate 5.35% 2064 1,000 1,000 Total 23,000. We are exposed to interest "
     "rate risk in the U.S. Treasury market and abroad.",
     "We are exposed to interest rate risk in the U.S. Treasury market and abroad."),
])
def test_quote_is_the_sentence_with_the_phrase(passage, expected):
    assert rag_service.quote(passage, "interest rate", "interest rate risk")[1] == expected


def test_no_quote_without_the_phrase():
    assert rag_service.quote("Interest is payable. Exchange rates move.", "interest rate", "x")[1] == ""

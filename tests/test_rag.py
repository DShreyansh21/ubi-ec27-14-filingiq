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
    ("What supply chain risks does Cisco describe?", [858877], ["1A"]),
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
    # The first sentence gets its source. The second has a year that no passage contains, so it is removed.
    assert data["answer"] == "Reality Labs loss from operations increased by $1.46 billion. [2]"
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
    # A phrase that no real filing contains, so the test also works on a database with real data
    texts = {  # cik -> passage
        320193: "We sell phones. Changes in copper teapots could reduce the value of our investments.",
        789019: "An increase in copper teapot prices may hurt demand.",
        50863: "We buy copper for chips. A teapot is not our product.",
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
        resp = ask(client, analyst_headers, "Which peers mention copper teapot risk?", ciks=list(texts))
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


def test_made_up_figure_is_removed(client, analyst_headers, fake_rag):
    fake_rag.chunks = [make_chunk(content="Services sales grew 14% as customers bought more advertising.")]
    fake_rag.reply = "Services sales grew 14% on advertising. [1] Profit reached $99.9 billion in China [1]."
    data = ask(client, analyst_headers).json()
    assert data["answer"] == "Services sales grew 14% on advertising. [1]"

    fake_rag.reply = "Profit reached $99.9 billion in China [1]."
    data = ask(client, analyst_headers).json()
    assert (data["answer"], data["grounded"]) == (rag_service.NOT_FOUND, False)


def test_figure_must_be_in_the_cited_passage():
    chunks = [make_chunk(content="Sales grew 14%."), make_chunk(content="Costs fell 3%.")]
    assert rag_service.unsupported_figures("Sales grew 14% [1].", chunks) == []
    assert rag_service.unsupported_figures("Sales grew 14% [2].", chunks) == ["14"]
    assert rag_service.unsupported_figures("In the FY2025 10-K, Item 1A [1]", chunks) == []


def test_long_quote_is_cut_between_words():
    before, after = "on several international partners " * 8, "again soon " * 30
    passage = f"We depend {before}and interest rates may rise {after}"
    sentence = rag_service.quote(passage, "interest rate", "interest rate")[1]
    words = set(passage.split())
    assert sentence.startswith("...") and sentence.endswith("...")
    assert set(sentence.strip(".").split()) <= words


REALITY_LABS = (
    "RL loss from operations increased by $1.46 billion, or 8%, in 2025 compared to 2024. Reality Labs "
    "costs and expenses were higher, driven by employee compensation and inventory."
)


def test_source_is_found_when_the_model_uses_other_word_forms(client, analyst_headers, fake_rag):
    fake_rag.chunks = [make_chunk(content="Advertising revenue grew 21%."), make_chunk(content=REALITY_LABS)]
    fake_rag.reply = (
        "Meta reports that Reality Labs' operating losses increased by $1.46 billion, or 8%, "
        "compared to 2024, driven by higher RL costs and expenses."
    )
    data = ask(client, analyst_headers).json()
    assert data["answer"].endswith("costs and expenses. [2]")
    assert data["grounded"] is True


def test_wrong_marker_is_moved_to_the_passage_with_the_proof():
    chunks = [
        make_chunk(content="Our Blackwell architectures represented the majority of our revenue."),
        make_chunk(content="Networking revenue grew 142% due to NVLink, Ethernet and InfiniBand."),
    ]
    answer = "Networking revenue grew 142% on NVLink and Ethernet [1]. Blackwell architectures led [1]."
    assert rag_service.correct_citations(answer, chunks) == (
        "Networking revenue grew 142% on NVLink and Ethernet [2]. Blackwell architectures led [1]."
    )


def test_marker_without_proof_is_left_alone():
    chunks = [make_chunk(content="Suppliers are in Asia."), make_chunk(content="Costs fell 3%.")]
    answer = "Management expects a difficult year for hardware [1]."
    assert rag_service.correct_citations(answer, chunks) == answer
    assert rag_service.correct_citations("Costs fell 9% [2].", chunks) == "Costs fell 9% [2]."
    assert rag_service.drop_unsupported("Costs fell 9% [2].", chunks) == ""


def test_country_abbreviation_does_not_end_a_sentence():
    text = "Customers may design-out certain U.S. semiconductors from their products [1]. Sales fell [2]."
    assert len(rag_service.split_sentences(text)) == 2


@pytest.mark.parametrize("question, text", [
    ("According to IBM's MD&A, why did software revenue grow?", "why did software revenue grow?"),
    ("What explains the change in AWS sales at Amazon?", "What explains the change in AWS sales?"),
    ("Tell me about Intel", "Tell me about"),
    ("Intel?", "Intel?"),
])
def test_names_are_filters_not_search_words(question, text):
    assert rag_service.search_text(question) == text


def test_question_words_that_stand_together_rank_higher(monkeypatch):
    """The IBM case: many passages contain "software" and "revenue", few are about software revenue."""
    vector = "[1" + ",0" * 383 + "]"  # the same for both, so that only the words decide
    monkeypatch.setattr(rag_service, "embed_query", lambda text: vector)
    rows = [(9001, "IBM Z revenue fell and revenue in services fell. IBM sells software."),
            (9002, "Software revenue increased because clients adopted automation.")]
    with get_connection() as conn, conn.cursor() as cur:
        for index, content in rows:
            cur.execute(
                "INSERT INTO filing_sections (cik, accession_number, fiscal_year, section, chunk_index, "
                "content, embedding) VALUES (51143, 'pytest', 1900, '7', %s, %s, %s::vector)",
                (index, content, vector),
            )
    try:
        found = rag_service.search_chunks(
            "According to IBM's MD&A, why did software revenue grow?", ciks=[51143], fiscal_years=[1900])
    finally:
        with get_connection() as conn, conn.cursor() as cur:
            cur.execute("DELETE FROM filing_sections WHERE accession_number = 'pytest'")
    assert found[0]["chunk_index"] == 9002


def test_list_numbers_are_not_figures():
    chunks = [make_chunk(content="Costs rose due to compensation, purchase commitments and technology.")]
    listed = "The reasons are: (1) compensation, (2) purchase commitments, and (3) technology [1]."
    assert rag_service.unsupported_figures(listed, chunks) == []


def test_figure_of_another_year_is_removed():
    """The Meta case: both numbers are in the passage, but $17.73 billion belongs to 2024."""
    passage = (
        "Reality Labs reduced our 2024 overall operating profit by approximately $17.73 billion, and we "
        "expect losses to increase in 2025. The loss in 2025 increased $1.46 billion, compared to 2024. "
        "It reduced our 2025 overall operating profit by approximately $19.19 billion, and we expect our "
        "2026 losses to remain similar."
    )
    chunks = [make_chunk(content=passage), make_chunk(content="Azure revenue grew 41.5%.")]
    wrong = "The 2024 loss was not specified, but the 2025 loss was $17.73 billion. [1]"
    right = "Reality Labs reduced 2024 operating profit by $17.73 billion [1]."
    assert rag_service.drop_unsupported(f"{wrong} {right}", chunks) == right
    assert not rag_service.has_wrong_year("Losses rose by $1.46 billion compared to 2024 [1].", chunks)
    assert not rag_service.has_wrong_year("The 2025 loss was about $19.19 billion [1].", chunks)
    assert not rag_service.has_wrong_year("Azure grew 41.5% in 2026 [2].", chunks)


def test_numbered_list_is_kept(client, analyst_headers, fake_rag):
    """The Cisco case: list numbers were read as figures and the list was thrown away."""
    fake_rag.chunks = [make_chunk(
        content="Risks are financial problems of contract manufacturers, a shortage of component supply, "
                "and tariffs or other trade barriers."
    )]
    fake_rag.reply = (
        "Cisco describes these risks: 1. Financial problems of contract manufacturers, "
        "2. Shortage of component supply, 3. Tariffs or other trade barriers. [1]"
    )
    answer = ask(client, analyst_headers).json()["answer"]
    assert "contract manufacturers" in answer and "component supply" in answer and "Tariffs" in answer
    assert "1." not in answer
    text = "Sales grew in 2025. Costs fell 3. Then nothing."
    assert rag_service.remove_list_numbers(text) == text


AWS = [
    "Net sales were high. AWS sales increased 20% in 2025, compared to the prior year. The sales growth "
    "primarily reflects increased customer usage, partially offset by pricing changes.",
    "The increase in AWS operating income in 2025 is primarily due to increased sales, partially offset by "
    "spending on technology infrastructure to support AWS business growth.",
]


def test_key_line_is_about_what_was_asked():
    """The Amazon case: sales and operating income of AWS stand in neighbouring passages."""
    chunks = [make_chunk(content=AWS[1]), make_chunk(content=AWS[0])]
    number, line = rag_service.key_lines("What explains the change in AWS sales at Amazon?", chunks)[0]
    assert number == 2
    assert "customer usage" in line
    assert rag_service.key_lines("How many cars were sold?", chunks) == []


def test_words_after_the_cause_do_not_count():
    text = (
        "Server revenue increased due to Azure cloud services revenue. "
        "Azure cloud services revenue grew due to demand."
    )
    first = rag_service.key_lines("What drove Azure cloud services revenue?", [make_chunk(content=text)])[0]
    assert first[1].startswith("Azure cloud")


def test_model_gets_the_key_lines(client, analyst_headers, fake_rag, monkeypatch):
    prompts = []
    monkeypatch.setattr(
        rag_service, "call_llm", lambda system, user, **_: prompts.append(user) or "It rose [1]."
    )
    fake_rag.chunks = [make_chunk(content=AWS[0])]
    ask(client, analyst_headers, "What explains the change in AWS sales at Amazon?")
    assert "Lines that match the question best:\n[1] AWS sales increased" in prompts[0]


def test_passage_starts_with_the_whole_sentence():
    """The Google case: the start of the definition was in the passage before."""
    before = "Costs are listed here. TAC includes amounts paid to distribution partners and browser prov"
    text = "browser providers, and amounts paid to Google Network partners. Other cost includes content."
    joined = rag_service.join_passages(before, text)
    assert joined.startswith("TAC includes amounts paid to distribution partners and browser providers, and")
    assert joined.endswith("Other cost includes content.")
    assert len(rag_service.join_passages("x " * 2000, "text starts here")) <= rag_service.LEAD_CHARS + 20


def test_figure_without_a_source_is_removed():
    chunks = [make_chunk(content="Losses rose 8%."), make_chunk(content="Profit fell by $19.19 billion.")]
    answer = "Losses rose 8% [1]. Nobody expected a total of about $19.19 billion for this unit."
    assert rag_service.drop_unsupported(answer, chunks) == "Losses rose 8% [1]."


def test_answer_carries_the_exact_line(client, analyst_headers, fake_rag):
    fake_rag.chunks = [make_chunk(content=AWS[1]), make_chunk(content=AWS[0])]
    fake_rag.reply = "AWS sales rose in 2025 because customer usage increased, offset by pricing changes [2]."
    data = ask(client, analyst_headers, "What explains the change in AWS sales at Amazon?").json()
    assert data["quotes"][0]["source_id"] == 2
    assert data["quotes"][0]["text"] in AWS[0]
    assert {q["source_id"] for q in data["quotes"]} <= {c["source_id"] for c in data["citations"]}


def test_reason_of_another_thing_is_removed():
    chunks = [make_chunk(content=AWS[1]), make_chunk(content=AWS[0])]
    question = "What explains the change in AWS sales at Amazon?"
    wrong = "AWS sales changed due to increased sales, offset by spending on technology infrastructure [1]."
    right = "AWS sales growth reflects increased customer usage, partially offset by pricing changes [2]."
    assert rag_service.is_about_something_else(wrong, question, chunks)
    assert not rag_service.is_about_something_else(right, question, chunks)
    assert not rag_service.is_about_something_else(wrong, "What does Amazon say about AWS?", chunks)


def test_second_try_with_the_best_line(client, analyst_headers, fake_rag, monkeypatch):
    """The first answer misses the point, so the model is asked again with only the best line."""
    replies = ["Amazon also describes its general business in some detail [1].",
               "AWS sales growth reflects increased customer usage, partially offset by pricing changes [2]."]
    prompts = []

    def llm(system, user, **_):
        prompts.append(user)
        return replies[len(prompts) - 1]

    monkeypatch.setattr(rag_service, "call_llm", llm)
    fake_rag.chunks = [make_chunk(content=AWS[1]), make_chunk(content=AWS[0])]
    data = ask(client, analyst_headers, "What explains the change in AWS sales at Amazon?").json()
    assert "customer usage" in data["answer"]
    assert len(prompts) == 2
    assert "operating income" not in prompts[1]


def test_no_quotes_without_an_answer(client, analyst_headers, fake_rag):
    fake_rag.chunks = [make_chunk(content=AWS[0])]
    fake_rag.reply = rag_service.NOT_FOUND
    data = ask(client, analyst_headers, "What explains the change in AWS sales at Amazon?").json()
    assert (data["answer"], data["quotes"], data["citations"]) == (rag_service.NOT_FOUND, [], [])


@pytest.mark.parametrize("line", [
    "$ 416,161 6 % $ 391,035 Services net sales include amortization.",
    "nt sales and services were strong in the year.",
    "For more on sales, see Item 7 of this report.",
    "Sales 90,757 107,556 574,785 637,959 12 11",
])
def test_unreadable_lines_are_not_quoted(line):
    assert not rag_service.is_readable(line)

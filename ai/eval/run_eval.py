"""Measure the RAG assistant on fixed questions (questions.json).
Run from repo root (database loaded, Ollama running):

    python -m ai.eval.run_eval                    # full test with the LLM
    python -m ai.eval.run_eval --retrieval-only   # fast, no LLM
    python -m ai.eval.run_eval --ids 6,9,10       # only these questions, shows details, no report

Scoring
- Answerable question: passes only when all three are true.
  Citations: EVERY citation points to the expected company and an expected 10-K section.
  Figures:   every number in a sentence is in the passage that this sentence cites, for the same year.
  Facts:     the answer contains the expected facts, which were read in the filings beforehand.
             An answer is what the reader sees: the lines quoted from the filing and the model's summary.
             The report also says how often the summary alone has the facts.
- Unanswerable question: passes only when the assistant says it was not found.
- Hit rate: share of answerable questions where retrieval found at least one expected chunk.

These rules cannot prove that a sentence is true: "costs fell" and "costs rose" look the same to them.
The report therefore lists sentences that share few words with their passage, and has a "Human check"
column: read the answer against its passage and fill it in.
"""
import argparse
import json
import re
import time
from pathlib import Path

from ai import rag_service

QUESTIONS = Path(__file__).with_name("questions.json")
REPORT = Path("docs/rag_eval_results.md")
TARGET = 0.80
WEAK_OVERLAP = 0.5  # below this share of common words, a person should read the sentence first


def matches(source: dict, expected: dict) -> bool:
    return source["ticker"] == expected["ticker"] and source["section"] in expected["sections"]


def cited_chunks(result: dict) -> list[dict]:
    """The cited passages at the position of their number, so that chunks[n - 1] is source [n]."""
    by_id = {c["source_id"]: c for c in result["citations"]}
    empty = {"content": "", "fiscal_year": ""}
    return [
        {"content": by_id[n]["passage"], "fiscal_year": by_id[n]["fiscal_year"]} if n in by_id else empty
        for n in range(1, max(by_id, default=0) + 1)
    ]


def check(expected: dict, result: dict) -> dict[str, bool]:
    """Each rule with its result. An unanswerable question has one rule."""
    if expected["ticker"] is None:
        return {"declined": not result["grounded"] and result["answer"] == rag_service.NOT_FOUND}
    citations = result["citations"]
    quotes = " ".join(q["text"] for q in result.get("quotes", []))
    chunks = cited_chunks(result)
    return {
        "citations": result["grounded"] and bool(citations) and all(matches(c, expected) for c in citations),
        "figures": not any(
            rag_service.unsupported_figures(s, chunks) or rag_service.has_wrong_year(s, chunks)
            for s in rag_service.split_sentences(result["answer"])
        ),
        "facts": has_facts(expected, f"{quotes} {result['answer']}"),
    }


def has_facts(expected: dict, text: str) -> bool:
    return all(any(word.lower() in text.lower() for word in options) for options in expected["facts"])


def score(expected: dict, result: dict) -> bool:
    return all(check(expected, result).values())


def weak_sentences(result: dict) -> list[str]:
    """Sentences that share few words with the passages they cite. Read these first."""
    chunks, weak = cited_chunks(result), []
    for sentence in rag_service.split_sentences(result["answer"]) if chunks else []:
        numbers = [int(n) for n in re.findall(r"\[(\d+)\]", sentence)]
        evidence = " ".join(chunks[n - 1]["content"] for n in numbers if n <= len(chunks))
        if not evidence:
            weak.append(f"(no citation) {sentence}")
            continue
        words = {w for w in re.findall(r"[a-z]+", sentence.lower()) if len(w) > 3}
        known = set(re.findall(r"[a-z]+", evidence.lower()))
        if words and len(words & known) / len(words) < WEAK_OVERLAP:
            weak.append(sentence)
    return weak


def retrieval_hit(expected: dict) -> bool:
    ciks, sections = rag_service.detect_filters(expected["question"])
    chunks = rag_service.search_chunks(expected["question"], ciks, sections)
    return any(matches(c, expected) and c["score"] >= rag_service.MIN_SCORE for c in chunks)


def inspect(q: dict):
    """Print what was retrieved and what was answered, to find out why a question fails."""
    print(f"\n=== {q['id']}. {q['question']}")
    ciks, sections = rag_service.detect_filters(q["question"])
    for c in rag_service.search_chunks(q["question"], ciks, sections):
        print(f"  {c['ticker']} FY{c['fiscal_year']} {c['section']} score {c['score']:.2f}: "
              f"{one_line(c['content'])[:220]}")
    real_call = rag_service.call_llm

    def call_and_print(*args, **kwargs):
        reply = real_call(*args, **kwargs)
        print(f"  raw model reply: {one_line(reply)}")
        return reply

    rag_service.call_llm = call_and_print
    start = time.perf_counter()
    try:
        result = rag_service.answer_question(q["question"])
    finally:
        rag_service.call_llm = real_call
    rules = check(q, result)
    print(f"{'PASS' if all(rules.values()) else 'FAIL'} {rules} in {time.perf_counter() - start:.0f}s: "
          f"{one_line(result['answer'])}", flush=True)


def one_line(text: str) -> str:
    return " ".join(text.split()).replace("|", "\\|")


def failed_rules(row: dict) -> str:
    return "PASS" if row["passed"] else "FAIL: " + ", ".join(k for k, ok in row["checks"].items() if not ok)


def check_quotes(questions: list[dict]):
    """Do the quoted lines alone hold the expected facts? They do not depend on the model."""
    for q in questions:
        ciks, sections = rag_service.detect_filters(q["question"])
        chunks = rag_service.complete_starts(rag_service.search_chunks(q["question"], ciks, sections))
        lines = rag_service.key_lines(q["question"], chunks)
        found = has_facts(q, " ".join(line for _, line in lines))
        print(f"\n{'facts' if found else 'NO FACTS'}  {q['id']}. {q['question']}")
        for number, line in lines:
            source = chunks[number - 1]
            print(f"  [{number}] {source['ticker']} FY{source['fiscal_year']}: {one_line(line)}")


def write_report(rows: list[dict], hits: int, answerable: int):
    passed = sum(r["passed"] for r in rows)
    own_words = sum(bool(r["ticker"]) and has_facts(r, r["answer"]) for r in rows)
    right_filing = sum(r["checks"].get("citations", False) for r in rows)
    declined = [r["passed"] for r in rows if not r["ticker"]]
    share = f"{passed}/{len(rows)} ({passed / len(rows):.0%})"
    seconds = sorted(r["seconds"] for r in rows)
    lines = [
        "# RAG evaluation results", "",
        f"- Model: {rag_service.OLLAMA_MODEL}, top_k {rag_service.DEFAULT_TOP_K}, "
        f"minimum score {rag_service.MIN_SCORE}",
        f"- **Passed all automatic rules: {share}**, target {TARGET:.0%}",
        f"- Citations point to the right filing: {right_filing}/{answerable}",
        f"- Expected facts also in the model's own summary: {own_words}/{answerable}",
        f"- Unanswerable questions declined: {sum(declined)}/{len(declined)}",
        f"- Retrieval hit rate: {hits}/{answerable} ({hits / answerable:.0%})",
        f"- Median answer time: {seconds[len(seconds) // 2]:.0f} s", "",
        "| # | Question | Expected | Cited | Auto | Human check |", "|---|---|---|---|---|---|",
    ]
    for r in rows:
        expected = f"{r['ticker']} {'/'.join(r['sections'])}" if r["ticker"] else "Not found"
        cited = ", ".join(sorted({f"{c['ticker']} {c['section']}" for c in r["citations"]})) or "none"
        lines.append(f"| {r['id']} | {one_line(r['question'])} | {expected} | {cited} | "
                     f"{failed_rules(r)} | |")
    lines += ["", "## Answers", ""]
    for r in rows:
        lines += [f"### {r['id']}. {r['question']}", ""]
        lines += [f"> \"{one_line(q['text'])}\" [{q['source_id']}]\n" for q in r.get("quotes", [])]
        lines += [one_line(r["answer"]), ""]
        lines += [f"- [{c['source_id']}] {c['ticker']} FY{c['fiscal_year']} Item {c['section']}, "
                  f"score {c['score']}, {c['url']}: {one_line(c['passage'])}" for c in r["citations"]]
        if r["weak"]:
            lines += ["", "Read first, few words in common with the passage:", ""]
            lines += [f"- {one_line(s)}" for s in r["weak"]]
        lines.append("")
    REPORT.parent.mkdir(exist_ok=True)
    REPORT.write_text("\n".join(lines), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="Evaluate the RAG assistant.")
    parser.add_argument("--retrieval-only", action="store_true", help="Skip the LLM")
    parser.add_argument("--quotes", action="store_true", help="Check only the quoted lines, no LLM, seconds")
    parser.add_argument("--ids", help="Comma-separated question numbers to look at in detail")
    args = parser.parse_args()

    questions = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    if args.ids:
        wanted = {int(i) for i in args.ids.split(",")}
        for q in (q for q in questions if q["id"] in wanted):
            inspect(q)
        return

    answerable = [q for q in questions if q["ticker"]]
    hits = 0
    for q in answerable:
        hit = retrieval_hit(q)
        hits += hit
        if not hit:
            print(f"retrieval MISS  {q['id']}. {q['question']}")
    print(f"Retrieval hit rate: {hits}/{len(answerable)}")
    if args.quotes:
        check_quotes(answerable)
    if args.retrieval_only or args.quotes:
        return

    rows = []
    for q in questions:
        start = time.perf_counter()
        result = rag_service.answer_question(q["question"])
        row = {**q, **result, "passed": score(q, result), "checks": check(q, result),
               "weak": weak_sentences(result), "seconds": time.perf_counter() - start}
        rows.append(row)
        print(f"{failed_rules(row)}  {row['seconds']:5.0f}s  {q['id']}. {q['question']}",
              flush=True)
    write_report(rows, hits, len(answerable))
    passed = sum(r["passed"] for r in rows)
    print(f"Passed: {passed}/{len(rows)} ({passed / len(rows):.0%}). Report: {REPORT}")


if __name__ == "__main__":
    main()

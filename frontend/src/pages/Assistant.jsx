import { useEffect, useRef, useState } from "react";
import { post } from "../api";
import CompanyPicker from "../components/CompanyPicker";
import { Async, Loading } from "../components/States";
import { useApi } from "../useApi";

const EXAMPLES = [
  "What supply chain risks does Apple describe?",
  "What drove Microsoft's cloud revenue growth?",
  "How do export controls affect NVIDIA?",
];
const SECTION_NAMES = { "1A": "Item 1A, Risk Factors", 7: "Item 7, MD&A" };

// Turns [1] in the answer into a link to that source below it.
function AnswerText({ text, citations, turn }) {
  const known = new Set(citations.map((c) => c.source_id));
  return (
    <p className="answer">
      {text.split(/(\[\d+\])/).map((part, i) => {
        const id = Number(/^\[(\d+)\]$/.exec(part)?.[1]);
        return known.has(id) ? (
          <a key={i} className="cite" href={`#source-${turn}-${id}`}>
            {part}
          </a>
        ) : (
          part
        );
      })}
    </p>
  );
}

function Turn({ turn, index, onRetry }) {
  return (
    <article className="turn">
      <h2 className="question">{turn.question}</h2>
      {turn.error && (
        <div className="state state-error" role="alert">
          <p>{turn.error}</p>
          <button type="button" className="button" onClick={onRetry}>
            Ask again
          </button>
        </div>
      )}
      {!turn.error && !turn.result && <Loading label="Reading the filings. This can take a minute." />}
      {turn.result && (
        <>
          <AnswerText text={turn.result.answer} citations={turn.result.citations} turn={index} />
          {!turn.result.grounded && !/^Not found/.test(turn.result.answer) && (
            <p className="warning">This answer has no source. Check it in the filing before you use it.</p>
          )}
          {turn.result.citations.length > 0 && (
            <ol className="sources">
              {turn.result.citations.map((c) => (
                <li key={c.source_id} id={`source-${index}-${c.source_id}`}>
                  <details>
                    <summary>
                      [{c.source_id}] {c.ticker} FY{c.fiscal_year}, {SECTION_NAMES[c.section]}
                    </summary>
                    <blockquote>{c.snippet}...</blockquote>
                    <a href={c.url} target="_blank" rel="noreferrer">
                      Open filing on SEC.gov
                    </a>{" "}
                    <span className="muted">
                      {c.accession_number}, match score {c.score.toFixed(2)}
                    </span>
                  </details>
                </li>
              ))}
            </ol>
          )}
        </>
      )}
    </article>
  );
}

export default function Assistant() {
  const companies = useApi("/companies");
  const [question, setQuestion] = useState("");
  const [ciks, setCiks] = useState([]);
  const [section, setSection] = useState("");
  const [turns, setTurns] = useState([]);
  const end = useRef(null);
  const busy = turns.some((t) => !t.result && !t.error);

  useEffect(() => {
    if (turns.length) end.current?.scrollIntoView({ block: "nearest" });
  }, [turns]);

  async function run(request, index) {
    const update = (change) => setTurns((old) => old.map((t, i) => (i === index ? { ...t, ...change } : t)));
    update({ error: null });
    try {
      update({ result: await post("/chat", request) });
    } catch (err) {
      update({ error: err.message });
    }
  }

  function ask(text) {
    const clean = text.trim();
    if (clean.length < 3 || busy) return;
    const request = { question: clean };
    if (ciks.length) request.ciks = ciks;
    if (section) request.sections = [section];
    setTurns([...turns, { question: clean, request, result: null, error: null }]);
    setQuestion("");
    run(request, turns.length);
  }

  return (
    <div className="narrow">
      <h1>Filing assistant</h1>
      <p className="muted">
        Answers come only from the risk factors and MD&A of each company&apos;s latest two 10-K filings.
      </p>
      <Async request={companies}>
        {(list) => (
          <div className="filters">
            <CompanyPicker companies={list} selected={ciks} onChange={setCiks} legend="Search only in (optional)" />
            <label className="select">
              Section
              <select value={section} onChange={(e) => setSection(e.target.value)}>
                <option value="">Both sections</option>
                <option value="1A">Risk factors (1A)</option>
                <option value="7">MD&A (7)</option>
              </select>
            </label>
          </div>
        )}
      </Async>
      {!turns.length && (
        <div className="examples">
          {EXAMPLES.map((e) => (
            <button key={e} type="button" className="button" onClick={() => ask(e)}>
              {e}
            </button>
          ))}
        </div>
      )}
      <div aria-live="polite">
        {turns.map((t, i) => (
          <Turn key={i} turn={t} index={i} onRetry={() => run(t.request, i)} />
        ))}
      </div>
      <form
        className="ask"
        onSubmit={(e) => {
          e.preventDefault();
          ask(question);
        }}
      >
        <label className="sr-only" htmlFor="question">
          Your question
        </label>
        <input
          id="question"
          value={question}
          maxLength={1000}
          placeholder="Ask about risks, revenue drivers, competition"
          onChange={(e) => setQuestion(e.target.value)}
        />
        <button type="submit" className="button primary" disabled={busy || question.trim().length < 3}>
          Ask
        </button>
      </form>
      <div ref={end} />
    </div>
  );
}

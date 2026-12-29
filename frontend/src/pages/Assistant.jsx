import { Fragment, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { post } from "../api";
import CompanyPicker from "../components/CompanyPicker";
import { Async, Loading } from "../components/States";
import Trace from "../components/Trace";
import { markPassage } from "../insights";
import { useApi } from "../useApi";

const EXAMPLES = [
  "What supply chain risks does Apple describe?",
  "What drove Microsoft's cloud revenue growth?",
  "Which peers mention interest rate risk?",
];
const SECTION_NAMES = { "1A": "Item 1A, Risk Factors", 7: "Item 7, MD&A" };

const MODES = {
  ask: { tab: "Ask the filings", placeholder: "Ask about risks, revenue drivers, competition", button: "Ask" },
  note: { tab: "Draft a peer note", placeholder: "What should the note be about?", button: "Draft" },
};

function Waiting({ mode }) {
  const [seconds, setSeconds] = useState(0);
  useEffect(() => {
    const timer = setInterval(() => setSeconds((s) => s + 1), 1000);
    return () => clearInterval(timer);
  }, []);
  const text =
    mode === "note"
      ? `The agent is choosing tools and writing, ${seconds} s. This can take a few minutes.`
      : `Reading the filings, ${seconds} s. This often takes about a minute.`;
  return <Loading label={text} />;
}

// The best matching lines of the filings, word for word.
function Quotes({ quotes, active, onSelect }) {
  if (!quotes?.length) return null;
  return (
    <figure className="quotes">
      <figcaption>From the filing</figcaption>
      {quotes.map((q, i) => (
        <blockquote key={i}>
          <AnswerText
            text={`\u201c${q.text}\u201d [${q.source_id}]`}
            citations={[q]}
            active={active}
            onSelect={onSelect}
          />
        </blockquote>
      ))}
    </figure>
  );
}

// Turns [1] in the answer into a button that opens that source.
function AnswerText({ text, citations, active, onSelect }) {
  const known = new Set(citations.map((c) => c.source_id));
  return (
    <p className="answer">
      {text.split(/(\[\d+\])/).map((part, i) => {
        const id = Number(/^\[(\d+)\]$/.exec(part)?.[1]);
        return known.has(id) ? (
          <button
            key={i}
            type="button"
            className="cite"
            aria-label={`Show source ${id}`}
            aria-pressed={id === active}
            onClick={() => onSelect(id)}
          >
            {id}
          </button>
        ) : (
          part
        );
      })}
    </p>
  );
}

function SourcePane({ citations, answer, active, onSelect }) {
  const source = citations.find((c) => c.source_id === active);
  const parts = markPassage(source.passage, answer, active);
  return (
    <aside className="source" aria-label="Source passage">
      <div className="source-tabs" role="group" aria-label="Sources">
        {citations.map((c) => (
          <button key={c.source_id} type="button" aria-pressed={c === source} onClick={() => onSelect(c.source_id)}>
            {c.source_id}. {c.ticker} FY{c.fiscal_year}
          </button>
        ))}
      </div>
      <h3>
        {source.ticker} 10-K FY{source.fiscal_year}, {SECTION_NAMES[source.section]}
      </h3>
      <blockquote>
        ...{" "}
        {parts.map((p, i) => (
          <Fragment key={i}>{p.marked ? <mark>{p.text}</mark> : p.text} </Fragment>
        ))}
        ...
      </blockquote>
      <p className="small muted">
        {parts.some((p) => p.marked) && "Highlight: the closest match to the answer. "}
        Match score {source.score.toFixed(2)}.{" "}
        <a href={source.url} target="_blank" rel="noreferrer">
          Open filing on SEC.gov
        </a>
      </p>
    </aside>
  );
}

function NoteResult({ result }) {
  return (
    <>
      <p>
        The agent used {result.trace.length} tools and saved a draft.{" "}
        <Link to={`/notes/${result.note.id}`}>Read {result.note.title}</Link>
      </p>
      <Trace steps={result.trace} />
    </>
  );
}

function AnswerResult({ result }) {
  const [picked, setPicked] = useState(null);
  const { citations } = result;
  const active = picked ?? citations[0]?.source_id;
  return (
    <div className={citations.length ? "split" : ""}>
      <div>
        <Quotes quotes={result.quotes} active={active} onSelect={setPicked} />
        {result.quotes?.length > 0 && <h3>Summary by the AI model</h3>}
        <AnswerText text={result.answer} citations={citations} active={active} onSelect={setPicked} />
        {result.mode === "search" && result.grounded && (
          <p className="small muted">Built by text search over every filing, with exact quotes. No AI wording.</p>
        )}
        {!result.grounded && !/^Not found/.test(result.answer) && (
          <p className="warning">This answer has no source. Check it in the filing before you use it.</p>
        )}
      </div>
      {citations.length > 0 && (
        <SourcePane citations={citations} answer={result.answer} active={active} onSelect={setPicked} />
      )}
    </div>
  );
}

function Turn({ turn, onRetry }) {
  const { result } = turn;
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
      {!turn.error && !result && <Waiting mode={turn.mode} />}
      {result && (turn.mode === "note" ? <NoteResult result={result} /> : <AnswerResult result={result} />)}
    </article>
  );
}

export default function Assistant() {
  const companies = useApi("/companies");
  const [mode, setMode] = useState("ask");
  const [question, setQuestion] = useState("");
  const [ciks, setCiks] = useState([]);
  const [section, setSection] = useState("");
  const [turns, setTurns] = useState([]);
  const needsCompanies = mode === "note" && ciks.length < 2;
  const end = useRef(null);
  const busy = turns.some((t) => !t.result && !t.error);

  useEffect(() => {
    if (turns.length) end.current?.scrollIntoView({ block: "nearest" });
  }, [turns]);

  async function run(turn, index) {
    const update = (change) => setTurns((old) => old.map((t, i) => (i === index ? { ...t, ...change } : t)));
    update({ error: null });
    try {
      update({ result: await post(turn.mode === "note" ? "/agent/peer-note" : "/chat", turn.request) });
    } catch (err) {
      update({ error: err.message });
    }
  }

  function ask(text) {
    const clean = text.trim();
    if (clean.length < 3 || busy || needsCompanies) return;
    const request = mode === "note" ? { focus: clean, ciks } : { question: clean };
    if (mode === "ask" && ciks.length) request.ciks = ciks;
    if (mode === "ask" && section) request.sections = [section];
    const turn = { mode, question: clean, request, result: null, error: null };
    setTurns([...turns, turn]);
    setQuestion("");
    run(turn, turns.length);
  }

  return (
    <div className="assistant">
      <h1>Filing assistant</h1>
      <p className="muted">
        Answers come only from the risk factors and MD&A of each company&apos;s latest two 10-K filings.
      </p>
      <div className="switch" role="group" aria-label="What to do">
        {Object.entries(MODES).map(([key, m]) => (
          <button key={key} type="button" aria-pressed={key === mode} onClick={() => setMode(key)}>
            {m.tab}
          </button>
        ))}
      </div>
      <Async request={companies}>
        {(list) => (
          <div className="filters">
            <CompanyPicker companies={list} selected={ciks} onChange={setCiks} legend={mode === "note" ? "Companies to compare (at least 2)" : "Search only in (optional)"} />
            {mode === "ask" && (
              <label className="select">
                Section
                <select value={section} onChange={(e) => setSection(e.target.value)}>
                  <option value="">Both sections</option>
                  <option value="1A">Risk factors (1A)</option>
                  <option value="7">MD&A (7)</option>
                </select>
              </label>
            )}
          </div>
        )}
      </Async>
      {!turns.length && mode === "ask" && (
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
          <Turn key={i} turn={t} onRetry={() => run(t, i)} />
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
          maxLength={mode === "note" ? 300 : 1000}
          placeholder={MODES[mode].placeholder}
          onChange={(e) => setQuestion(e.target.value)}
        />
        <button type="submit" className="button primary" disabled={busy || needsCompanies || question.trim().length < 3}>
          {MODES[mode].button}
        </button>
      </form>
      <div ref={end} />
    </div>
  );
}

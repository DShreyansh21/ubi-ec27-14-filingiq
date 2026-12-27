import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { post } from "../api";
import CompanyPicker from "../components/CompanyPicker";
import { Async, Loading } from "../components/States";
import { useApi } from "../useApi";

function useSubmit(path) {
  const navigate = useNavigate();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);
  async function submit(body, noteId) {
    setBusy(true);
    setError(null);
    try {
      navigate(`/notes/${noteId(await post(path, body))}`);
    } catch (err) {
      setError(err.message);
      setBusy(false);
    }
  }
  return { busy, error, submit };
}

function AgentForm({ companies }) {
  const [ciks, setCiks] = useState([]);
  const [focus, setFocus] = useState("AI investment and competition risks");
  const [years, setYears] = useState(3);
  const { busy, error, submit } = useSubmit("/agent/peer-note");
  if (busy) {
    return (
      <Loading label="The agent is choosing its tools, reading ratios and filings, and writing the note. This can take a few minutes." />
    );
  }
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        submit({ ciks, focus: focus.trim(), years }, (r) => r.note.id);
      }}
    >
      <CompanyPicker companies={companies} selected={ciks} onChange={setCiks} legend="Companies (at least 2)" />
      <label>
        What should the note be about?
        <input value={focus} minLength={3} maxLength={300} required onChange={(e) => setFocus(e.target.value)} />
      </label>
      <label>
        Years of ratios
        <select value={years} onChange={(e) => setYears(Number(e.target.value))}>
          {[1, 2, 3, 4, 5].map((y) => (
            <option key={y}>{y}</option>
          ))}
        </select>
      </label>
      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
      <button type="submit" className="button primary" disabled={ciks.length < 2 || focus.trim().length < 3}>
        Draft with agent
      </button>
    </form>
  );
}

function ManualForm() {
  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const { busy, error, submit } = useSubmit("/notes/draft");
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        submit({ title, body }, (note) => note.id);
      }}
    >
      <label>
        Title
        <input value={title} maxLength={200} required onChange={(e) => setTitle(e.target.value)} />
      </label>
      <label>
        Text (Markdown works)
        <textarea rows={10} value={body} required onChange={(e) => setBody(e.target.value)} />
      </label>
      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
      <button type="submit" className="button primary" disabled={busy}>
        Save draft
      </button>
    </form>
  );
}

export default function NewNote() {
  const companies = useApi("/companies");
  const [mode, setMode] = useState("agent");
  return (
    <div className="narrow">
      <h1>New peer note</h1>
      <div className="switch" role="group" aria-label="How to write the note">
        <button type="button" aria-pressed={mode === "agent"} onClick={() => setMode("agent")}>
          Draft with agent
        </button>
        <button type="button" aria-pressed={mode === "manual"} onClick={() => setMode("manual")}>
          Write it myself
        </button>
      </div>
      <section className="panel">
        {mode === "agent" ? (
          <Async request={companies}>{(list) => <AgentForm companies={list} />}</Async>
        ) : (
          <ManualForm />
        )}
      </section>
      <p className="muted">Every note starts as a draft. An approver must publish it.</p>
    </div>
  );
}

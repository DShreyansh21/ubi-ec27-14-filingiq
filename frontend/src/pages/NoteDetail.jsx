import { useState } from "react";
import { useParams } from "react-router-dom";
import { post, put } from "../api";
import { useAuth } from "../auth";
import NoteBody from "../components/NoteBody";
import { Async, Empty } from "../components/States";
import Trace from "../components/Trace";
import { formatDate, STATUS_LABELS } from "../format";
import { useApi } from "../useApi";

const ACTION_LABELS = {
  create: "created the draft",
  edit: "edited the draft",
  submit: "submitted it for approval",
  publish: "published it",
  reject: "rejected it",
};

function Editor({ note, onSave, onCancel, busy }) {
  const [title, setTitle] = useState(note.title);
  const [body, setBody] = useState(note.body);
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        onSave({ title, body });
      }}
    >
      <label>
        Title
        <input value={title} maxLength={200} required onChange={(e) => setTitle(e.target.value)} />
      </label>
      <label>
        Text (Markdown works)
        <textarea rows={22} value={body} required onChange={(e) => setBody(e.target.value)} />
      </label>
      <div className="actions">
        <button type="submit" className="button primary" disabled={busy}>
          Save draft
        </button>
        <button type="button" className="button" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  );
}

function Note({ note, reload }) {
  const { user } = useAuth();
  const [editing, setEditing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState(null);

  async function run(action) {
    setBusy(true);
    setError(null);
    try {
      await action();
      setEditing(false);
      reload();
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }
  const move = (action) => run(() => post(`/notes/${note.id}/${action}`));
  const isAuthor = note.created_by === user.id;
  const mayApprove = user.role === "approver" && note.status === "pending_approval";
  const maySubmit = isAuthor && note.status === "draft";

  return (
    <>
      <div className="title-row">
        <h1>{note.title}</h1>
        <span className={`tag ${note.status}`}>{STATUS_LABELS[note.status]}</span>
      </div>
      {error && (
        <p className="form-error" role="alert">
          {error}
        </p>
      )}
      <section className="panel">
        {editing ? (
          <Editor
            note={note}
            busy={busy}
            onCancel={() => setEditing(false)}
            onSave={(change) => run(() => put(`/notes/${note.id}`, change))}
          />
        ) : (
          <>
            <NoteBody text={note.body} />
            {(maySubmit || mayApprove) && (
              <div className="actions">
                {maySubmit && (
                  <>
                    <button type="button" className="button primary" disabled={busy} onClick={() => move("submit")}>
                      Submit for approval
                    </button>
                    <button type="button" className="button" onClick={() => setEditing(true)}>
                      Edit
                    </button>
                  </>
                )}
                {mayApprove && (
                  <>
                    {!isAuthor && (
                      <button type="button" className="button primary" disabled={busy} onClick={() => move("publish")}>
                        Publish
                      </button>
                    )}
                    <button type="button" className="button danger" disabled={busy} onClick={() => move("reject")}>
                      Reject
                    </button>
                  </>
                )}
              </div>
            )}
            {mayApprove && isAuthor && (
              <p className="muted">You wrote this note, so another approver must publish it.</p>
            )}
          </>
        )}
      </section>
    </>
  );
}

export default function NoteDetail() {
  const { id } = useParams();
  const note = useApi(`/notes/${id}`);
  const audit = useApi(`/notes/${id}/audit`);
  const run = useApi(`/agent/runs/${id}`);
  const reload = () => {
    note.reload();
    audit.reload();
  };
  return (
    <div className="narrow">
      <Async request={note}>{(n) => <Note key={n.id} note={n} reload={reload} />}</Async>
      {!note.error && (
        <>
          <section className="panel">
            <h2>How the agent made this note</h2>
            {run.error?.status === 404 ? (
              <Empty title="This note was written by a person, not the agent" />
            ) : (
              <Async request={run}>{(r) => <Trace steps={r.trace} />}</Async>
            )}
          </section>
          <section className="panel">
            <h2>History</h2>
            <Async request={audit}>
              {(rows) => (
                <ul className="history">
                  {rows.map((a, i) => (
                    <li key={i}>
                      <strong>{a.username}</strong> {ACTION_LABELS[a.action] || a.action}{" "}
                      <span className="muted">{formatDate(a.created_at)}</span>
                    </li>
                  ))}
                </ul>
              )}
            </Async>
          </section>
        </>
      )}
    </div>
  );
}

import { useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../auth";
import { Async, Empty } from "../components/States";
import { formatDate, STATUS_LABELS } from "../format";
import { useApi } from "../useApi";

const PAGE_SIZE = 10;

export default function Notes({ approvals = false }) {
  const { user } = useAuth();
  const [filter, setFilter] = useState("");
  const [offset, setOffset] = useState(0);
  const status = approvals ? "pending_approval" : filter;
  const notes = useApi(`/notes?limit=${PAGE_SIZE}&offset=${offset}${status ? `&status=${status}` : ""}`);

  return (
    <>
      <div className="title-row">
        <h1>{approvals ? "Notes waiting for approval" : "Peer notes"}</h1>
        {!approvals && user.role === "analyst" && (
          <Link className="button primary" to="/notes/new">
            New note
          </Link>
        )}
      </div>
      {!approvals && (
        <div className="filters">
          <label className="select">
            Status
            <select
              value={filter}
              onChange={(e) => {
                setFilter(e.target.value);
                setOffset(0);
              }}
            >
              <option value="">All</option>
              {Object.entries(STATUS_LABELS).map(([key, label]) => (
                <option key={key} value={key}>
                  {label}
                </option>
              ))}
            </select>
          </label>
        </div>
      )}
      <Async
        request={notes}
        isEmpty={(d) => !d.items.length}
        empty={
          <Empty title={approvals ? "Nothing to approve" : "No notes found"}>
            {approvals ? "Submitted notes will appear here." : "Create a note, or choose another status."}
          </Empty>
        }
      >
        {(page) => (
          <>
            <ul className="note-list">
              {page.items.map((n) => (
                <li key={n.id}>
                  <Link to={`/notes/${n.id}`}>{n.title}</Link>
                  <span className={`tag ${n.status}`}>{STATUS_LABELS[n.status]}</span>
                  <span className="muted">{formatDate(n.created_at)}</span>
                </li>
              ))}
            </ul>
            <div className="pager">
              <button
                type="button"
                className="button"
                disabled={!offset}
                onClick={() => setOffset(offset - PAGE_SIZE)}
              >
                Newer
              </button>
              <span>
                {offset + 1} to {offset + page.items.length} of {page.total}
              </span>
              <button
                type="button"
                className="button"
                disabled={offset + PAGE_SIZE >= page.total}
                onClick={() => setOffset(offset + PAGE_SIZE)}
              >
                Older
              </button>
            </div>
          </>
        )}
      </Async>
    </>
  );
}

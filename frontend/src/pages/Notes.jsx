import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../auth";
import { Async, Empty } from "../components/States";
import { formatDate, STATUS_LABELS } from "../format";
import { useApi } from "../useApi";

const PAGE_SIZE = 10;

function Filter({ label, value, onChange, options }) {
  return (
    <label className="select">
      {label}
      <select value={value} onChange={(e) => onChange(e.target.value)}>
        <option value="">All</option>
        {Object.entries(options).map(([key, text]) => (
          <option key={key} value={key}>
            {text}
          </option>
        ))}
      </select>
    </label>
  );
}

const NO_FILTERS = { q: "", status: "", author: "", source: "" };

export default function Notes({ approvals = false }) {
  const { user } = useAuth();
  const [filters, setFilters] = useState(NO_FILTERS);
  const [search, setSearch] = useState("");
  const [offset, setOffset] = useState(0);
  const active = approvals ? { ...filters, status: "pending_approval" } : filters;
  const query = new URLSearchParams({
    limit: PAGE_SIZE,
    offset,
    ...Object.fromEntries(Object.entries(active).filter(([, value]) => value)),
  });
  const notes = useApi(`/notes?${query}`);
  const filtered = Object.values(filters).some(Boolean);

  function change(name, value) {
    setFilters((old) => ({ ...old, [name]: value }));
    setOffset(0);
  }

  // Search while typing, but wait until the user pauses.
  useEffect(() => {
    const timer = setTimeout(() => change("q", search.trim()), 300);
    return () => clearTimeout(timer);
  }, [search]);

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
      <div className="filters">
        <label className="select grow">
          Search
          <input
            type="search"
            value={search}
            maxLength={100}
            placeholder="Title or text"
            onChange={(e) => setSearch(e.target.value)}
          />
        </label>
        {!approvals && (
          <Filter label="Status" value={filters.status} onChange={(v) => change("status", v)} options={STATUS_LABELS} />
        )}
        <Filter
          label="Written by"
          value={filters.source}
          onChange={(v) => change("source", v)}
          options={{ agent: "Agent", person: "A person" }}
        />
        <Filter
          label="Author"
          value={filters.author}
          onChange={(v) => change("author", v)}
          options={{ [user.username]: "Me" }}
        />
        {filtered && (
          <button
            type="button"
            className="link-button"
            onClick={() => {
              setFilters(NO_FILTERS);
              setSearch("");
              setOffset(0);
            }}
          >
            Clear filters
          </button>
        )}
      </div>
      <Async
        request={notes}
        isEmpty={(d) => !d.items.length}
        empty={
          filtered ? (
            <Empty title="No note matches these filters" />
          ) : (
            <Empty title={approvals ? "Nothing to approve" : "No notes yet"}>
              {approvals ? "Submitted notes will appear here." : "Notes by the agent or by a person appear here."}
            </Empty>
          )
        }
      >
        {(page) => (
          <>
            <ul className="note-list">
              {page.items.map((n) => (
                <li key={n.id}>
                  <div>
                    <Link to={`/notes/${n.id}`}>{n.title}</Link>
                    <div className="muted small">
                      {n.by_agent ? `Agent, started by ${n.author}` : n.author}
                    </div>
                  </div>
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

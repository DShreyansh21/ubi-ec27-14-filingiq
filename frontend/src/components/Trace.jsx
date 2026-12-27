const TOOL_LABELS = {
  get_ratios: "Read ratios from the database",
  compute_rank: "Rank the companies",
  search_filings: "Search the 10-K text",
  save_note_draft: "Write the note and save it as a draft",
};

function pretty(text) {
  try {
    return JSON.stringify(JSON.parse(text), null, 2);
  } catch {
    return text; // plain text, or JSON that was cut at the preview limit
  }
}

const duration = (ms) => (ms >= 1000 ? `${(ms / 1000).toFixed(1)} s` : `${Math.round(ms)} ms`);

export default function Trace({ steps }) {
  return (
    <ol className="trace">
      {steps.map((s) => (
        <li key={s.step}>
          <details>
            <summary>
              <span className="trace-name">
                {TOOL_LABELS[s.tool] || s.tool} <code>{s.input.metric || s.input.query || s.tool}</code>
              </span>
              <span className={s.status === "ok" ? "tag good" : "tag bad"}>
                {s.status === "ok" ? "Done" : "Failed"}
              </span>
              <span className="muted">{duration(s.duration_ms)}</span>
            </summary>
            {s.reason && (
              <p className="small">
                <strong>{s.chosen_by === "model" ? "Why the model chose this:" : "Chosen by the safety rule:"}</strong>{" "}
                {s.reason}
              </p>
            )}
            <h4>Input</h4>
            <pre>{JSON.stringify(s.input, null, 2)}</pre>
            <h4>Output</h4>
            <pre>{pretty(s.output)}</pre>
          </details>
        </li>
      ))}
    </ol>
  );
}

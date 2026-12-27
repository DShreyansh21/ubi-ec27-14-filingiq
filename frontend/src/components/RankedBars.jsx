import { formatRatio, shortName } from "../format";

// Horizontal bars from zero, best company first. Every value opens its evidence.
export default function RankedBars({ rows, metric, colors, onProve }) {
  const values = rows.map((r) => r[metric]);
  const [low, high] = [Math.min(0, ...values), Math.max(0, ...values)];
  const percent = (v) => (v / (high - low || 1)) * 100;
  return (
    <ol className="bars">
      {rows.map((r) => (
        <li key={r.cik}>
          <span className="bar-name">
            {shortName(r)} <span className="muted small">FY{r.fy}</span>
          </span>
          <span className="track">
            <span
              className="bar"
              style={{
                left: `${percent(Math.min(r[metric], 0) - low)}%`,
                width: `${percent(Math.abs(r[metric]))}%`,
                background: colors[r.cik],
              }}
            />
            <span className="zero" style={{ left: `${percent(-low)}%` }} />
          </span>
          <button
            type="button"
            className={r[metric] < 0 ? "prove negative" : "prove"}
            aria-label={`${shortName(r)} ${formatRatio(metric, r[metric])}, show the evidence`}
            onClick={() => onProve({ company: r, metric })}
          >
            {formatRatio(metric, r[metric])}
          </button>
        </li>
      ))}
    </ol>
  );
}

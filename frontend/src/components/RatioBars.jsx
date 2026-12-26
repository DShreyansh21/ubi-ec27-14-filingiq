import { Link } from "react-router-dom";
import { formatRatio } from "../format";

// Horizontal bars for one ratio. Bars start at zero, so negative values go left.
export default function RatioBars({ rows, metric, lowerIsBetter }) {
  const known = rows.filter((r) => r[metric] !== null);
  const sorted = [...known].sort((a, b) => (lowerIsBetter ? 1 : -1) * (a[metric] - b[metric]));
  const max = Math.max(0, ...known.map((r) => r[metric]));
  const min = Math.min(0, ...known.map((r) => r[metric]));
  const span = max - min || 1;
  const percent = (v) => (v / span) * 100;
  return (
    <ol className="bars">
      {sorted.map((r) => {
        const value = r[metric];
        const left = percent(Math.min(value, 0) - min);
        return (
          <li key={r.cik} title={`${r.name}, FY${r.fy}: ${formatRatio(metric, value)}`}>
            <Link to={`/companies/${r.cik}`}>{r.ticker}</Link>
            <span className="track">
              <span
                className={value < 0 ? "bar negative" : "bar"}
                style={{ left: `${left}%`, width: `${percent(Math.abs(value))}%` }}
              />
              <span className="zero" style={{ left: `${percent(-min)}%` }} />
            </span>
            <span className="value">{formatRatio(metric, value)}</span>
          </li>
        );
      })}
    </ol>
  );
}

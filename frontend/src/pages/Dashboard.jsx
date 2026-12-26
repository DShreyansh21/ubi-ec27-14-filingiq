import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { downloadCsv, get } from "../api";
import CompanyPicker from "../components/CompanyPicker";
import RatioBars from "../components/RatioBars";
import { Async, Empty, ErrorBox, Loading } from "../components/States";
import TrendChart, { SERIES_COLORS } from "../components/TrendChart";
import { formatRatio, METRICS } from "../format";
import { useApi } from "../useApi";

const COLUMNS = [
  { key: "ticker", label: "Company" },
  { key: "fy", label: "Fiscal year" },
  { key: "net_margin", label: "Net margin", rank: "net_margin_rank" },
  { key: "revenue_growth", label: "Revenue growth", rank: "growth_rank" },
  { key: "debt_to_equity", label: "Liabilities / equity", rank: "leverage_rank" },
];

function PeerTable({ rows }) {
  const [sort, setSort] = useState({ key: "net_margin", descending: true });
  const sorted = [...rows].sort((a, b) => {
    const [x, y] = [a[sort.key], b[sort.key]];
    if (x === null || y === null) return (x === null) - (y === null);
    const order = typeof x === "string" ? x.localeCompare(y) : x - y;
    return sort.descending ? -order : order;
  });
  const choose = (key) =>
    setSort({ key, descending: sort.key === key ? !sort.descending : key !== "ticker" });
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            {COLUMNS.map((c) => (
              <th
                key={c.key}
                className={c.key === "ticker" ? "" : "number"}
                aria-sort={sort.key === c.key ? (sort.descending ? "descending" : "ascending") : "none"}
              >
                <button type="button" onClick={() => choose(c.key)}>
                  {c.label}
                  <span aria-hidden="true">{sort.key === c.key ? (sort.descending ? " ↓" : " ↑") : ""}</span>
                </button>
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {sorted.map((r) => (
            <tr key={r.cik}>
              <td>
                <Link to={`/companies/${r.cik}`}>{r.ticker}</Link> <span className="muted">{r.name}</span>
              </td>
              <td className="number">{r.fy}</td>
              {COLUMNS.slice(2).map((c) => (
                <td key={c.key} className="number">
                  {formatRatio(c.key, r[c.key])} <span className="rank">#{r[c.rank]}</span>
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// Keeps each selected company in one colour slot, so removing one does not repaint the others.
function useTrend(selected) {
  const [slots, setSlots] = useState({});
  const [cache, setCache] = useState({});
  const [error, setError] = useState(null);

  useEffect(() => {
    setSlots((old) => {
      const kept = Object.fromEntries(Object.entries(old).filter(([cik]) => selected.includes(Number(cik))));
      for (const cik of selected) {
        if (kept[cik] === undefined) {
          const used = Object.values(kept);
          kept[cik] = SERIES_COLORS.findIndex((_, i) => !used.includes(i));
        }
      }
      return kept;
    });
    const missing = selected.filter((cik) => !cache[cik]);
    if (!missing.length) return;
    Promise.all(missing.map((cik) => get(`/companies/${cik}/ratios`)))
      .then((list) => {
        setError(null);
        setCache((old) => ({ ...old, ...Object.fromEntries(list.map((c) => [c.cik, c])) }));
      })
      .catch(setError);
    // The cache is only read to skip companies that are already loaded.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [selected]);

  const ready = selected.every((cik) => cache[cik] && slots[cik] !== undefined);
  return { error, ready, series: ready ? selected.map((cik) => ({ ...cache[cik], slot: slots[cik] })) : [] };
}

function Trends({ companies }) {
  const [metric, setMetric] = useState("net_margin");
  const [selected, setSelected] = useState(() => companies.slice(0, 3).map((c) => c.cik));
  const { error, ready, series } = useTrend(selected);
  return (
    <section className="panel">
      <h2>Five-year trend</h2>
      <div className="filters">
        <label className="select">
          Ratio
          <select value={metric} onChange={(e) => setMetric(e.target.value)}>
            {Object.entries(METRICS).map(([key, m]) => (
              <option key={key} value={key}>
                {m.label}
              </option>
            ))}
          </select>
        </label>
        <CompanyPicker
          companies={companies}
          selected={selected}
          onChange={setSelected}
          max={SERIES_COLORS.length}
          legend={`Companies (up to ${SERIES_COLORS.length})`}
        />
      </div>
      {error && <ErrorBox error={error} />}
      {!error && !selected.length && <Empty title="Pick a company to see its trend" />}
      {!error && selected.length > 0 && (ready ? <TrendChart series={series} metric={metric} /> : <Loading />)}
    </section>
  );
}

function Peers({ rows }) {
  const [selected, setSelected] = useState([]);
  const [csvError, setCsvError] = useState(null);
  const companies = [...rows].sort((a, b) => a.ticker.localeCompare(b.ticker));
  const shown = selected.length ? rows.filter((r) => selected.includes(r.cik)) : rows;
  return (
    <>
      <div className="filters">
        <CompanyPicker
          companies={companies}
          selected={selected}
          onChange={setSelected}
          legend={selected.length ? "Showing selected companies" : "Showing all companies"}
        />
        {selected.length > 0 && (
          <button type="button" className="link-button" onClick={() => setSelected([])}>
            Show all
          </button>
        )}
        <button
          type="button"
          className="button push"
          onClick={() => downloadCsv(selected).then(() => setCsvError(null), setCsvError)}
        >
          Export CSV
        </button>
      </div>
      {csvError && <ErrorBox error={csvError} />}
      <div className="grid-3">
        {Object.entries(METRICS).map(([key, m]) => (
          <section className="panel" key={key}>
            <h2>{m.label}</h2>
            <p className="muted">
              {key === "debt_to_equity" ? "Latest fiscal year, lowest first" : "Latest fiscal year, highest first"}
            </p>
            <RatioBars rows={shown} metric={key} lowerIsBetter={key === "debt_to_equity"} />
          </section>
        ))}
      </div>
      <Trends companies={companies} />
      <section className="panel">
        <h2>All ratios</h2>
        <p className="muted"># shows the rank among all {rows.length} companies.</p>
        <PeerTable rows={shown} />
      </section>
    </>
  );
}

export default function Dashboard() {
  const peers = useApi("/peers/compare");
  return (
    <>
      <h1>Peer dashboard</h1>
      <Async
        request={peers}
        empty={<Empty title="No ratios loaded yet">Run the data pipeline, then reload this page.</Empty>}
      >
        {(rows) => <Peers rows={rows} />}
      </Async>
    </>
  );
}

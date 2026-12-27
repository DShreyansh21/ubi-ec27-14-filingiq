import { useState } from "react";
import { Link, useSearchParams } from "react-router-dom";
import { downloadCsv } from "../api";
import Evidence from "../components/Evidence";
import RankedBars from "../components/RankedBars";
import Scatter from "../components/Scatter";
import Sparkline from "../components/Sparkline";
import StartScreen from "../components/StartScreen";
import { Async, Empty, ErrorBox } from "../components/States";
import TrendChart, { SERIES_COLORS } from "../components/TrendChart";
import { formatRatio, METRICS, shortName } from "../format";
import { answer, rerank, VIEWS } from "../insights";
import { useApi } from "../useApi";

const METRIC_KEYS = Object.keys(METRICS);
const LEADER_LABELS = {
  net_margin: "Highest net margin",
  revenue_growth: "Fastest revenue growth",
  debt_to_equity: "Lowest liabilities / equity",
};

function Leaders({ rows, history, onProve }) {
  return (
    <div className="grid-3 leaders">
      {METRIC_KEYS.map((m) => {
        const ranked = rows.filter((r) => r[m] !== null).sort((a, b) => a[METRICS[m].rank] - b[METRICS[m].rank]);
        const [first, second] = ranked;
        if (!first) return null;
        return (
          <section className="panel" key={m}>
            <h2>{LEADER_LABELS[m]}</h2>
            <div className="leader">
              <button
                type="button"
                className="prove figure"
                aria-label={`${shortName(first)}, ${LEADER_LABELS[m].toLowerCase()} ${formatRatio(m, first[m])}, show the evidence`}
                onClick={() => onProve({ company: first, metric: m })}
              >
                {formatRatio(m, first[m])}
              </button>
              <Sparkline values={history[first.cik].map((h) => h[m])} />
            </div>
            <p>
              <strong>{shortName(first)}</strong>
              {second && (
                <span className="muted">
                  {" "}
                  then {shortName(second)} {formatRatio(m, second[m])}
                </span>
              )}
            </p>
          </section>
        );
      })}
    </div>
  );
}

// One selection for the whole page: chips, both charts and the table use the same colours.
function Highlight({ companies, colors, onToggle }) {
  const count = Object.keys(colors).length;
  return (
    <fieldset className="picker">
      <legend>
        Highlight companies ({count} of {SERIES_COLORS.length})
      </legend>
      {companies.map((c) => (
        <label key={c.cik} className="chip" title={shortName(c)}>
          <input
            type="checkbox"
            checked={c.cik in colors}
            disabled={!(c.cik in colors) && count >= SERIES_COLORS.length}
            onChange={() => onToggle(c.cik)}
          />
          <span className="swatch" style={{ background: colors[c.cik] }} />
          {c.ticker}
        </label>
      ))}
    </fieldset>
  );
}

function SortHeader({ column, label, sort, onSort, className }) {
  const active = sort.key === column;
  return (
    <th className={className} aria-sort={active ? (sort.descending ? "descending" : "ascending") : "none"}>
      <button type="button" onClick={() => onSort(column)}>
        {label}
        <span aria-hidden="true">{active ? (sort.descending ? " ↓" : " ↑") : ""}</span>
      </button>
    </th>
  );
}

function PeerTable({ rows, history, colors, total, onProve }) {
  const [sort, setSort] = useState({ key: "net_margin", descending: true });
  const [narrowMetric, setNarrowMetric] = useState(METRIC_KEYS[0]); // small screens show one ratio
  const sorted = [...rows].sort((a, b) => {
    const [x, y] = [a[sort.key], b[sort.key]];
    if (x === null || y === null) return (x === null) - (y === null);
    const order = typeof x === "string" ? x.localeCompare(y) : x - y;
    return sort.descending ? -order : order;
  });
  // The first click puts the best value on top: low leverage is better, high margin is better.
  const chooseSort = (key) =>
    setSort({
      key,
      descending: sort.key === key ? !sort.descending : key !== "ticker" && key !== "debt_to_equity",
    });
  const chooseNarrow = (key) => {
    setNarrowMetric(key);
    setSort({ key, descending: key !== "debt_to_equity" });
  };
  return (
    <>
      <div className="switch narrow-only" role="group" aria-label="Ratio">
        {METRIC_KEYS.map((m) => (
          <button key={m} type="button" aria-pressed={m === narrowMetric} onClick={() => chooseNarrow(m)}>
            {m === "debt_to_equity" ? "Leverage" : METRICS[m].label.replace("Revenue g", "G")}
          </button>
        ))}
      </div>
      <table className={`peers show-${narrowMetric}`}>
        <thead>
          <tr>
            <SortHeader column="ticker" label="Company" sort={sort} onSort={chooseSort} />
            {METRIC_KEYS.map((m) => (
              <SortHeader key={m} column={m} label={METRICS[m].label} sort={sort} onSort={chooseSort} className={m} />
            ))}
          </tr>
        </thead>
        <tbody>
          {sorted.map((r) => (
            <tr key={r.cik} className={colors[r.cik] ? "on" : ""} style={{ "--row": colors[r.cik] }}>
              <td>
                <Link className="company" to={`/companies/${r.cik}`}>
                  {shortName(r)}
                </Link>
                <span className="muted small">
                  {r.ticker} FY{r.fy}
                </span>
              </td>
              {METRIC_KEYS.map((m) => (
                <td
                  key={m}
                  className={`${m} heat`}
                  style={{ "--heat": `${Math.round((24 * (total - r[METRICS[m].rank])) / Math.max(total - 1, 1))}%` }}
                >
                  <div className="ratio">
                    <button
                      type="button"
                      className={r[m] < 0 ? "prove negative" : "prove"}
                      aria-label={`${shortName(r)} ${METRICS[m].label} ${formatRatio(m, r[m])}, show the evidence`}
                      onClick={() => onProve({ company: r, metric: m })}
                    >
                      {formatRatio(m, r[m])}
                    </button>
                    <Sparkline values={history[r.cik].map((h) => h[m])} />
                    <span className={r[METRICS[m].rank] === 1 ? "rank first" : "rank"}>#{r[METRICS[m].rank]}</span>
                  </div>
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}

function Trends({ companies, history, slots, fixedMetric }) {
  const [chosen, setChosen] = useState("net_margin");
  const metric = fixedMetric || chosen;
  const series = companies
    .filter((c) => c.cik in slots)
    .map((c) => ({ ticker: c.ticker, slot: slots[c.cik], ratios: history[c.cik] }));
  return (
    <section className="panel">
      <div className="panel-head">
        <h2>How it changed over five years</h2>
        {!fixedMetric && (
          <select aria-label="Ratio in the trend chart" value={metric} onChange={(e) => setChosen(e.target.value)}>
            {METRIC_KEYS.map((key) => (
              <option key={key} value={key}>
                {METRICS[key].label}
              </option>
            ))}
          </select>
        )}
      </div>
      {series.length ? (
        <TrendChart series={series} metric={metric} height={300} />
      ) : (
        <Empty title="Highlight a company to see its trend" />
      )}
    </section>
  );
}

function ScatterPanel({ rows, colors }) {
  return (
    <section className="panel">
      <div className="panel-head">
        <h2>Growth against net margin</h2>
        <span className="muted small">Dashed lines: group median</span>
      </div>
      <Scatter rows={rows} colors={colors} />
    </section>
  );
}

function OneRatio({ metric, rows, companies, history, colors, slots, onProve }) {
  const ranked = rows
    .filter((r) => r[metric] !== null)
    .sort((a, b) => a[METRICS[metric].rank] - b[METRICS[metric].rank]);
  return (
    <div className="grid-2">
      <section className="panel">
        <div className="panel-head">
          <h2>{METRICS[metric].label}</h2>
          <span className="muted small">Select a number to see its proof</span>
        </div>
        <RankedBars rows={ranked} metric={metric} colors={colors} onProve={onProve} />
      </section>
      <Trends companies={companies} history={history} slots={slots} fixedMetric={metric} />
    </div>
  );
}

function Overview({ rows, companies, history, colors, slots, onProve }) {
  return (
    <>
      <Leaders rows={rows} history={history} onProve={onProve} />
      <div className="grid-2">
        <ScatterPanel rows={rows} colors={colors} />
        <Trends companies={companies} history={history} slots={slots} />
      </div>
      <section className="panel">
        <h2>All ratios</h2>
        <p className="muted small">
          Select a number to see its formula and SEC filing. Stronger blue means a better rank in this group.
        </p>
        <PeerTable rows={rows} history={history} colors={colors} total={rows.length} onProve={onProve} />
      </section>
    </>
  );
}

// rows: only the chosen companies, ranked inside that group
function Results({ rows, history, view, onView, onChange }) {
  const [slots, setSlots] = useState(() =>
    Object.fromEntries(rows.slice(0, SERIES_COLORS.length).map((r, i) => [r.cik, i])),
  );
  const [proof, setProof] = useState(null);
  const [csvError, setCsvError] = useState(null);
  const companies = [...rows].sort((a, b) => a.ticker.localeCompare(b.ticker));
  const colors = Object.fromEntries(Object.entries(slots).map(([cik, slot]) => [cik, SERIES_COLORS[slot]]));
  const headline = answer(view, rows);
  const shared = { rows, companies, history, colors, slots, onProve: setProof };

  // A company keeps its colour while it is highlighted. A new one takes the first free colour.
  function toggle(cik) {
    const { [cik]: current, ...rest } = slots;
    if (current !== undefined) setSlots(rest);
    else setSlots({ ...slots, [cik]: SERIES_COLORS.findIndex((_, i) => !Object.values(slots).includes(i)) });
  }

  return (
    <>
      <div className="result-bar">
        <div className="tabs" role="group" aria-label="Question">
          {Object.entries(VIEWS).map(([key, v]) => (
            <button key={key} type="button" aria-pressed={key === view} onClick={() => onView(key)}>
              {v.tab}
            </button>
          ))}
        </div>
        <button type="button" className="link-button" onClick={onChange}>
          Change companies ({rows.length})
        </button>
        <button
          type="button"
          className="link-button"
          onClick={() => downloadCsv(rows.map((r) => r.cik)).then(() => setCsvError(null), setCsvError)}
        >
          Export CSV
        </button>
      </div>
      {csvError && <ErrorBox error={csvError} />}
      <h1 className="headline">{headline.title}</h1>
      <p className="lead">{headline.text}</p>
      {rows.length > SERIES_COLORS.length && (
        <Highlight companies={companies} colors={colors} onToggle={toggle} />
      )}
      {view === "overview" && <Overview {...shared} />}
      {view === "growth_margin" && <ScatterPanel rows={rows} colors={colors} />}
      {view in METRICS && <OneRatio metric={view} {...shared} />}
      {proof && (
        <Evidence
          company={proof.company}
          metric={proof.metric}
          history={history[proof.company.cik]}
          onClose={() => setProof(null)}
        />
      )}
    </>
  );
}

// The choice lives in the address (?companies=NVDA,MSFT&view=net_margin), so Back and shared links work.
function Explorer({ rows, history }) {
  const [params, setParams] = useSearchParams();
  const tickers = params.get("companies")?.split(",") || [];
  const chosen = params.get("companies") === "all" ? rows : rows.filter((r) => tickers.includes(r.ticker));
  const view = params.get("view");

  if (!chosen.length || !(view in VIEWS)) {
    const companies = [...rows].sort((a, b) => shortName(a).localeCompare(shortName(b)));
    return (
      <StartScreen
        companies={companies}
        initial={chosen.map((r) => r.cik)}
        onStart={(ciks, next) => {
          const names = rows.filter((r) => ciks.includes(r.cik)).map((r) => r.ticker);
          setParams({ companies: ciks.length === rows.length ? "all" : names.join(","), view: next });
        }}
      />
    );
  }
  const companies = params.get("companies");
  return (
    <Results
      key={companies}
      rows={rerank(chosen)}
      history={history}
      view={view}
      onView={(next) => setParams({ companies, view: next })}
      onChange={() => setParams({ companies })}
    />
  );
}

export default function Dashboard() {
  const peers = useApi("/peers/compare");
  const ratios = useApi("/ratios");
  const empty = <Empty title="No ratios loaded yet">Run the data pipeline, then reload this page.</Empty>;
  return (
    <Async request={peers} empty={empty}>
      {(rows) => (
        <Async request={ratios} empty={empty}>
          {(years) => <Explorer rows={rows} history={Object.groupBy(years, (r) => r.cik)} />}
        </Async>
      )}
    </Async>
  );
}

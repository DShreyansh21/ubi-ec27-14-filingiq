import { useState } from "react";
import { Link, useParams } from "react-router-dom";
import Evidence from "../components/Evidence";
import { Async } from "../components/States";
import TrendChart from "../components/TrendChart";
import { CONCEPT_LABELS, formatRatio, formatUsd, METRICS, shortName } from "../format";
import { useApi } from "../useApi";

function Facts({ facts }) {
  const years = [...new Set(facts.map((f) => f.fy))].sort();
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Concept</th>
            {years.map((y) => (
              <th key={y} className="number">
                FY{y}
              </th>
            ))}
            <th>SEC tag</th>
          </tr>
        </thead>
        <tbody>
          {Object.keys(CONCEPT_LABELS).map((concept) => {
            const rows = facts.filter((f) => f.concept === concept);
            return (
              <tr key={concept}>
                <td>{CONCEPT_LABELS[concept]}</td>
                {years.map((y) => {
                  const fact = rows.find((f) => f.fy === y);
                  return (
                    <td key={y} className="number" title={fact?.accession_number || ""}>
                      {fact ? formatUsd(fact.value) : "n/a"}
                    </td>
                  );
                })}
                <td className="small wrap">{[...new Set(rows.map((f) => f.source_tag))].join(", ")}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
    </div>
  );
}

export default function Company() {
  const { cik } = useParams();
  const [metric, setMetric] = useState(null);
  const ratios = useApi(`/companies/${cik}/ratios`);
  const facts = useApi(`/companies/${cik}/facts`);
  return (
    <>
      <p>
        <Link to="/">Back to dashboard</Link>
      </p>
      <Async request={ratios} isEmpty={(d) => !d.ratios.length}>
        {(company) => (
          <>
            <h1>
              {shortName(company)} <span className="muted">{company.ticker}</span>
            </h1>
            <div className="grid-3">
              {Object.entries(METRICS).map(([key, m]) => {
                const latest = company.ratios.at(-1);
                return (
                  <section className="panel" key={key}>
                    <h2>{m.label}</h2>
                    <p className="figure">
                      <button type="button" className="prove" onClick={() => setMetric(key)}>
                        {formatRatio(key, latest[key])}
                      </button>{" "}
                      <span className="muted">FY{latest.fy}</span>
                    </p>
                    <TrendChart series={[{ ...company, slot: 0 }]} metric={key} height={200} />
                  </section>
                );
              })}
            </div>
            {metric && (
              <Evidence
                company={company}
                metric={metric}
                history={company.ratios}
                onClose={() => setMetric(null)}
              />
            )}
          </>
        )}
      </Async>
      <section className="panel">
        <h2>Reported figures</h2>
        <p className="muted">Yearly values from 10-K filings, in US dollars.</p>
        <Async request={facts}>{(rows) => <Facts facts={rows} />}</Async>
      </section>
    </>
  );
}

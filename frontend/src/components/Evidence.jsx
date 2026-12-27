import { useEffect, useRef, useState } from "react";
import { CONCEPT_LABELS, filingUrl, formatRatio, formatUsd, METRICS, shortName } from "../format";
import { useApi } from "../useApi";
import { Async } from "./States";

// Which facts make each ratio. "previous" means the fiscal year before.
const INPUTS = {
  net_margin: [{ concept: "net_income" }, { concept: "revenue" }],
  debt_to_equity: [{ concept: "total_liabilities" }, { concept: "equity" }],
  revenue_growth: [{ concept: "revenue" }, { concept: "revenue", previous: true }],
};

function Formula({ metric, values, result }) {
  const [a, b] = values.map((v) => formatUsd(v, 2));
  return (
    <p className="formula">
      {metric === "revenue_growth" ? (
        <>
          ({a} - {b}) ÷ {b}
        </>
      ) : (
        <>
          {a} ÷ {b}
        </>
      )}{" "}
      = <strong>{formatRatio(metric, result)}</strong>
    </p>
  );
}

function Input({ cik, fact }) {
  const derived = fact.source_tag?.startsWith("derived");
  return (
    <li>
      <div className="input-row">
        <span>
          {CONCEPT_LABELS[fact.concept]} <span className="muted">FY{fact.fy}</span>
        </span>
        <strong>{formatUsd(fact.value, 2)}</strong>
      </div>
      {derived ? (
        <p className="warning small">
          This company does not report total liabilities. We calculated it as total liabilities and equity minus
          equity.
        </p>
      ) : (
        <p className="small muted">
          SEC tag <code>{fact.source_tag}</code>
        </p>
      )}
      {fact.accession_number && (
        <a className="small" href={filingUrl(cik, fact.accession_number)} target="_blank" rel="noreferrer">
          Open filing {fact.accession_number}
        </a>
      )}
    </li>
  );
}

function Proof({ company, metric, history, facts, fy }) {
  const result = history.find((r) => r.fy === fy)?.[metric];
  const inputs = INPUTS[metric].map((i) =>
    facts.find((f) => f.concept === i.concept && f.fy === (i.previous ? fy - 1 : fy)),
  );
  if (result === null || result === undefined || inputs.some((f) => !f)) {
    return <p>This ratio is not available for FY{fy}, because a needed figure was not reported.</p>;
  }
  return (
    <>
      <p className="figure">{formatRatio(metric, result)}</p>
      <h3>How it is calculated</h3>
      <Formula metric={metric} values={inputs.map((f) => f.value)} result={result} />
      <h3>Where the numbers come from</h3>
      <ul className="inputs">
        {inputs.map((f) => (
          <Input key={`${f.concept}${f.fy}`} cik={company.cik} fact={f} />
        ))}
      </ul>
    </>
  );
}

// Side panel that proves one ratio: formula, real inputs, SEC tag and filing.
// company: { cik, ticker, name }, history: that company's ratio years, oldest first.
export default function Evidence({ company, metric, history, onClose }) {
  const dialog = useRef(null);
  const [fy, setFy] = useState(history.at(-1).fy);
  const facts = useApi(`/companies/${company.cik}/facts`);

  useEffect(() => {
    const element = dialog.current;
    element.showModal?.();
    return () => element.close?.();
  }, []);

  return (
    <dialog
      ref={dialog}
      className="evidence"
      aria-labelledby="evidence-title"
      onCancel={(e) => {
        e.preventDefault();
        onClose();
      }}
      onClick={(e) => e.target === dialog.current && onClose()}
    >
      <div className="evidence-body">
        <div className="title-row">
          <h2 id="evidence-title">
            {shortName(company)}, {METRICS[metric].label.toLowerCase()}
          </h2>
          <button type="button" className="button" onClick={onClose}>
            Close
          </button>
        </div>
        <div className="years" role="group" aria-label="Fiscal year">
          {history.map((r) => (
            <button key={r.fy} type="button" aria-pressed={r.fy === fy} onClick={() => setFy(r.fy)}>
              {r.fy}
            </button>
          ))}
        </div>
        <Async request={facts}>
          {(rows) => <Proof company={company} metric={metric} history={history} facts={rows} fy={fy} />}
        </Async>
      </div>
    </dialog>
  );
}

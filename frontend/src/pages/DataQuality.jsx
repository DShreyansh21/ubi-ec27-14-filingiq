import { Async, Empty } from "../components/States";
import Trace from "../components/Trace";
import { CONCEPT_LABELS, formatDate } from "../format";
import { useApi } from "../useApi";

const CHECK_LABELS = {
  no_duplicate_facts: "No duplicate facts",
  units_are_usd: "All values are in US dollars",
  all_concepts_present: "Every company year has all six concepts",
  balance_sheet_identity: "Assets equal liabilities plus equity (within 1%)",
  five_years_of_ratios: "Every company has all years of ratios, without gaps",
  filing_sections_complete: "Risk factors and MD&A are loaded for every filing",
  revenue_positive: "Revenue is always above zero",
};

function detailText(details) {
  try {
    return Object.entries(JSON.parse(details))
      .map(([k, v]) => `${k.replaceAll("_", " ")}: ${v}`)
      .join(", ");
  } catch {
    return details;
  }
}

export default function DataQuality() {
  const checks = useApi("/data-quality");
  const mapping = useApi("/concepts/mapping");
  const failed = useApi("/agent/failed-runs");
  return (
    <>
      <h1>Data quality</h1>
      <section className="panel">
        <h2>Checks from the latest pipeline run</h2>
        <Async
          request={checks}
          empty={<Empty title="No checks yet">They run at the end of the pipeline.</Empty>}
        >
          {(rows) => (
            <>
              <p className="muted">
                {rows.filter((r) => r.passed).length} of {rows.length} passed, {formatDate(rows[0].run_at)}
              </p>
              <ul className="checks">
                {rows.map((r) => (
                  <li key={r.check_name}>
                    <span className={r.passed ? "tag good" : "tag bad"}>{r.passed ? "Pass" : "Fail"}</span>
                    <div>
                      {CHECK_LABELS[r.check_name] || r.check_name}
                      <div className="muted small">{detailText(r.details)}</div>
                    </div>
                  </li>
                ))}
              </ul>
            </>
          )}
        </Async>
      </section>
      <section className="panel">
        <h2>Where each concept comes from</h2>
        <p className="muted">Companies use different SEC tags for the same idea. This is how we mapped them.</p>
        <Async request={mapping}>
          {(rows) => (
            <div className="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th>Concept</th>
                    <th>SEC tag</th>
                    <th>Companies</th>
                    <th className="number">Values</th>
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={r.concept + r.source_tag}>
                      <td>{CONCEPT_LABELS[r.concept] || r.concept}</td>
                      <td className="small wrap">
                        {r.source_tag} {r.derived && <span className="tag">Calculated</span>}
                      </td>
                      <td className="wrap">{r.companies.join(", ")}</td>
                      <td className="number">{r.facts}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </Async>
      </section>
      <section className="panel">
        <h2>Agent runs without a note</h2>
        <p className="muted">Runs that stopped before the note was saved. Open a step to see what happened.</p>
        <Async request={failed} empty={<Empty title="Every agent run produced a note" />}>
          {(rows) =>
            rows.map((r) => (
              <details key={r.run_id}>
                <summary>
                  Run {r.run_id}, {formatDate(r.created_at)}, {r.trace.length} steps
                </summary>
                <Trace steps={r.trace} />
              </details>
            ))
          }
        </Async>
      </section>
    </>
  );
}

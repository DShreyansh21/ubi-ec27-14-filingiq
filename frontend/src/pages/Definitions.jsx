import { Async } from "../components/States";
import { useApi } from "../useApi";

export default function Definitions() {
  const definitions = useApi("/ratios/definitions");
  return (
    <div className="narrow">
      <h1>Ratio definitions</h1>
      <Async request={definitions}>
        {(rows) =>
          rows.map((d) => (
            <section className="panel" key={d.key}>
              <h2>{d.name}</h2>
              <p>
                <code>{d.formula}</code>
              </p>
              <p>{d.meaning}</p>
              <p className="muted">Rank 1 is the {d.better === "higher" ? "highest" : "lowest"} value.</p>
            </section>
          ))
        }
      </Async>
      <p className="muted">
        The fiscal year is the year in which the company&apos;s reporting period ends, so FY2025 covers different
        months for different companies.
      </p>
    </div>
  );
}

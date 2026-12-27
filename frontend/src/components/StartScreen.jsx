import { useState } from "react";
import { shortName } from "../format";
import { VIEWS } from "../insights";

// First screen: nothing is shown until the user has picked companies and a question.
export default function StartScreen({ companies, initial, onStart }) {
  const [picked, setPicked] = useState(initial);
  const all = picked.length === companies.length;
  const ready = picked.length >= 2;
  const toggle = (cik) => setPicked(picked.includes(cik) ? picked.filter((c) => c !== cik) : [...picked, cik]);
  return (
    <div className="start">
      <h1>Who do you want to compare?</h1>
      <fieldset className="picker big">
        <legend className="sr-only">Companies</legend>
        {companies.map((c) => (
          <label key={c.cik} className="chip">
            <input type="checkbox" checked={picked.includes(c.cik)} onChange={() => toggle(c.cik)} />
            {shortName(c)}
          </label>
        ))}
        <button
          type="button"
          className="link-button"
          onClick={() => setPicked(all ? [] : companies.map((c) => c.cik))}
        >
          {all ? "Clear" : `Pick all ${companies.length}`}
        </button>
      </fieldset>
      <h2 className={ready ? "" : "muted"}>
        {ready ? "What do you want to know?" : "Pick at least two, then choose a question."}
      </h2>
      <div className="questions">
        {Object.entries(VIEWS).map(([key, v]) => (
          <button key={key} type="button" disabled={!ready} onClick={() => onStart(picked, key)}>
            <strong>{v.question}</strong>
            <span className="muted">{v.hint}</span>
          </button>
        ))}
      </div>
    </div>
  );
}

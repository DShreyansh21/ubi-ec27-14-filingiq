export default function CompanyPicker({ companies, selected, onChange, max, legend = "Companies" }) {
  const full = max && selected.length >= max;
  const toggle = (cik) =>
    onChange(selected.includes(cik) ? selected.filter((c) => c !== cik) : [...selected, cik]);
  return (
    <fieldset className="picker">
      <legend>{legend}</legend>
      {companies.map((c) => {
        const checked = selected.includes(c.cik);
        return (
          <label key={c.cik} className="chip" title={c.name}>
            <input
              type="checkbox"
              checked={checked}
              disabled={!checked && Boolean(full)}
              onChange={() => toggle(c.cik)}
            />
            {c.ticker}
          </label>
        );
      })}
    </fieldset>
  );
}

// Small trend line without axes. The exact numbers are in the evidence panel and in the chart below.
export default function Sparkline({ values }) {
  const points = values.map((v, i) => [i, v]).filter(([, v]) => v !== null);
  if (points.length < 2) return <span className="spark" />;
  const [w, h, pad] = [84, 26, 4];
  const nums = points.map(([, v]) => v);
  const low = Math.min(...nums);
  const span = Math.max(...nums) - low || 1;
  const x = (i) => pad + (i / (values.length - 1)) * (w - 2 * pad);
  const y = (v) => h - pad - ((v - low) / span) * (h - 2 * pad);
  const [lastIndex, lastValue] = points.at(-1);
  return (
    <svg className="spark" width={w} height={h} viewBox={`0 0 ${w} ${h}`} aria-hidden="true">
      <polyline points={points.map(([i, v]) => `${x(i)},${y(v)}`).join(" ")} />
      <circle cx={x(lastIndex)} cy={y(lastValue)} r="3" />
    </svg>
  );
}

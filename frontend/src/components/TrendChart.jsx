import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ReferenceLine,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { formatRatio } from "../format";

// Colour-blind-checked order. A series keeps its slot while it is on screen.
export const SERIES_COLORS = ["var(--s1)", "var(--s2)", "var(--s3)", "var(--s4)", "var(--s5)"];

// series: [{ ticker, slot, ratios: [{ fy, ...ratios }] }]
export default function TrendChart({ series, metric, height = 280 }) {
  const years = [...new Set(series.flatMap((s) => s.ratios.map((r) => r.fy)))].sort();
  const data = years.map((fy) => ({
    fy,
    ...Object.fromEntries(
      series.map((s) => [s.ticker, s.ratios.find((r) => r.fy === fy)?.[metric] ?? null]),
    ),
  }));
  return (
    <ResponsiveContainer width="100%" height={height}>
      <LineChart data={data} margin={{ top: 12, right: 16, bottom: 0, left: 0 }}>
        <CartesianGrid vertical={false} stroke="var(--line)" />
        <XAxis dataKey="fy" tickLine={false} axisLine={{ stroke: "var(--line-strong)" }} tick={{ fill: "var(--muted)", fontSize: 13 }} padding={{ left: 12, right: 12 }} />
        <YAxis tickFormatter={(v) => formatRatio(metric, v)} tickLine={false} axisLine={false} tick={{ fill: "var(--muted)", fontSize: 13 }} width={58} />
        <ReferenceLine y={0} stroke="var(--line-strong)" />
        <Tooltip
          formatter={(value, name) => [formatRatio(metric, value), name]}
          labelFormatter={(fy) => `Fiscal year ${fy}`}
          contentStyle={{ background: "var(--raised)", border: "1px solid var(--line-strong)", borderRadius: 6 }}
          labelStyle={{ color: "var(--muted)" }}
          itemStyle={{ color: "var(--ink)" }}
          cursor={{ stroke: "var(--line-strong)" }}
        />
        {series.length > 1 && (
          <Legend iconType="plainline" formatter={(name) => <span className="legend-text">{name}</span>} />
        )}
        {series.map((s) => (
          <Line
            key={s.ticker}
            dataKey={s.ticker}
            stroke={SERIES_COLORS[s.slot]}
            strokeWidth={2}
            dot={{ r: 4, fill: SERIES_COLORS[s.slot], stroke: "var(--panel)", strokeWidth: 1.5 }}
            isAnimationActive={false}
          />
        ))}
      </LineChart>
    </ResponsiveContainer>
  );
}

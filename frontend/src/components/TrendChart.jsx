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
export const SERIES_COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"];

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
        <CartesianGrid vertical={false} stroke="#e4e8e7" />
        <XAxis dataKey="fy" tickLine={false} axisLine={{ stroke: "#c5cdcb" }} padding={{ left: 12, right: 12 }} />
        <YAxis tickFormatter={(v) => formatRatio(metric, v)} tickLine={false} axisLine={false} width={62} />
        <ReferenceLine y={0} stroke="#8a9694" />
        <Tooltip
          formatter={(value, name) => [formatRatio(metric, value), name]}
          labelFormatter={(fy) => `Fiscal year ${fy}`}
          itemStyle={{ color: "#1b2625" }}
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
            dot={{ r: 4, fill: SERIES_COLORS[s.slot], stroke: "#fff", strokeWidth: 1.5 }}
            isAnimationActive={false}
          />
        ))}
      </LineChart>
    </ResponsiveContainer>
  );
}

import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { formatRatio, METRICS, shortName } from "../format";
import { median } from "../insights";

const HEIGHT = 300;
const PAD = { top: 14, right: 16, bottom: 40, left: 50 };

function useWidth() {
  const box = useRef(null);
  const [width, setWidth] = useState(520);
  useEffect(() => {
    const observer = new ResizeObserver(([entry]) => setWidth(entry.contentRect.width || 520));
    observer.observe(box.current);
    return () => observer.disconnect();
  }, []);
  return [box, width];
}

// Round axis numbers. Values below zero get just enough room, not a whole empty step.
function axis(values) {
  const [low, high] = [Math.min(0, ...values), Math.max(...values)];
  const step = [0.05, 0.1, 0.2, 0.25, 0.5, 1, 2, 5].find((s) => (high - low) / s <= 5) || 10;
  const from = low < 0 ? low - (high - low) * 0.06 : 0;
  const first = Math.ceil(from / step);
  const to = Math.ceil((high + step * 0.05) / step) * step;
  const count = Math.round(to / step) - first + 1;
  return { from, to, ticks: Array.from({ length: count }, (_, i) => (first + i) * step) };
}

const overlaps = (a, b) => a.x < b.x + b.w && b.x < a.x + a.w && a.y < b.y + b.h && b.y < a.y + a.h;

// Puts each ticker right, left, above or below its dot, wherever it covers nothing else.
function placeLabels(dots, width) {
  const taken = dots.map((d) => ({ x: d.x - 6, y: d.y - 6, w: 12, h: 12 }));
  return dots.map((d) => {
    const w = d.ticker.length * 8.5;
    const spots = [
      { x: d.x + 9, y: d.y - 7 },
      { x: d.x - 9 - w, y: d.y - 7 },
      { x: d.x - w / 2, y: d.y - 23 },
      { x: d.x - w / 2, y: d.y + 9 },
    ].map((s) => ({ ...s, w, h: 14 }));
    const spot =
      spots.find((s) => s.x > PAD.left && s.x + w < width && !taken.some((t) => overlaps(s, t))) || spots[0];
    taken.push(spot);
    return spot;
  });
}

// Growth against margin for every company. Dashed lines are the medians of the group.
export default function Scatter({ rows, colors, xMetric = "revenue_growth", yMetric = "net_margin" }) {
  const [box, width] = useWidth();
  const navigate = useNavigate();
  const known = rows.filter((r) => r[xMetric] !== null && r[yMetric] !== null);
  if (!known.length) return null;
  const [ax, ay] = [axis(known.map((r) => r[xMetric])), axis(known.map((r) => r[yMetric]))];
  const x = (v) => PAD.left + ((v - ax.from) / (ax.to - ax.from)) * (width - PAD.left - PAD.right);
  const y = (v) => HEIGHT - PAD.bottom - ((v - ay.from) / (ay.to - ay.from)) * (HEIGHT - PAD.top - PAD.bottom);
  const dots = known.map((r) => ({ ...r, x: x(r[xMetric]), y: y(r[yMetric]) }));
  const labels = placeLabels(dots, width);
  const [mx, my] = [x(median(known.map((r) => r[xMetric]))), y(median(known.map((r) => r[yMetric])))];
  const whole = (v) => `${Math.round(v * 100)}%`;

  return (
    <div ref={box}>
      <svg className="scatter" width={width} height={HEIGHT} role="group" aria-label="Growth and margin by company">
        {ay.ticks.map((t) => (
          <g key={t}>
            <line className="grid" x1={PAD.left} x2={width - PAD.right} y1={y(t)} y2={y(t)} />
            <text x={PAD.left - 8} y={y(t) + 4} textAnchor="end">
              {whole(t)}
            </text>
          </g>
        ))}
        {ax.ticks.map((t) => (
          <text key={t} x={x(t)} y={HEIGHT - PAD.bottom + 17} textAnchor="middle">
            {whole(t)}
          </text>
        ))}
        <text x={(width + PAD.left) / 2} y={HEIGHT - 4} textAnchor="middle">
          {METRICS[xMetric].label}
        </text>
        <line className="median" x1={mx} x2={mx} y1={PAD.top} y2={HEIGHT - PAD.bottom} />
        <line className="median" x1={PAD.left} x2={width - PAD.right} y1={my} y2={my} />
        {dots.map((d, i) => {
          const open = () => navigate(`/companies/${d.cik}`);
          return (
            <g
              key={d.cik}
              className={colors[d.cik] ? "dot on" : "dot"}
              role="link"
              tabIndex={0}
              onClick={open}
              onKeyDown={(e) => e.key === "Enter" && open()}
            >
              <title>
                {`${shortName(d)}: ${formatRatio(xMetric, d[xMetric])} growth, ${formatRatio(yMetric, d[yMetric])} margin`}
              </title>
              <circle className="hit" cx={d.x} cy={d.y} r="15" />
              <circle cx={d.x} cy={d.y} r="5.5" style={{ fill: colors[d.cik] }} />
              <text x={labels[i].x} y={labels[i].y + 11}>
                {d.ticker}
              </text>
            </g>
          );
        })}
      </svg>
    </div>
  );
}

import { formatRatio, METRICS, shortName } from "./format";

const list = (items) =>
  items.length < 2 ? items.join("") : `${items.slice(0, -1).join(", ")} and ${items.at(-1)}`;

// Turns the peer table into one headline and one supporting sentence. Only facts from the rows.
export function peerHeadline(rows) {
  const metrics = Object.keys(METRICS);
  const leaders = metrics.map((m) => rows.find((r) => r[METRICS[m].rank] === 1));
  if (leaders.some((l) => !l)) return { title: "Peer dashboard", text: "" };

  const wins = (row) => leaders.filter((l) => l.cik === row.cik).length;
  const top = [...leaders].sort((a, b) => wins(b) - wins(a))[0];
  const words = { net_margin: "net margin", revenue_growth: "revenue growth", debt_to_equity: "liabilities / equity" };
  const won = metrics.filter((_, i) => leaders[i].cik === top.cik);

  const title =
    won.length === metrics.length
      ? `${shortName(top)} leads its peers on all three ratios`
      : `${shortName(top)} leads its peers on ${list(won.map((m) => words[m]))}`;
  const parts = metrics.map((m, i) => {
    const value = formatRatio(m, leaders[i][m]);
    const owner = won.length === metrics.length ? "" : `${shortName(leaders[i])} `;
    return `${owner}${value} ${words[m]}`;
  });
  const losing = rows.filter((r) => r.net_margin !== null && r.net_margin < 0).map(shortName);
  const loss = losing.length ? ` ${list(losing)} reported a loss.` : "";
  return { title, text: `Latest fiscal year: ${list(parts)}.${loss}` };
}

// The questions a user can start with. The key is also the ?view= value in the address.
export const VIEWS = {
  net_margin: { tab: "Profit", question: "Who keeps the most profit?", hint: "Net margin" },
  revenue_growth: { tab: "Growth", question: "Who is growing fastest?", hint: "Revenue growth" },
  debt_to_equity: { tab: "Leverage", question: "Who owes the least for its size?", hint: "Liabilities / equity" },
  growth_margin: { tab: "Growth vs profit", question: "Who grows and still makes money?", hint: "Growth against margin" },
  overview: { tab: "Everything", question: "Show me everything", hint: "All ratios, charts and ranks" },
};

// Ranks inside the chosen group, so "#1" always means first among the companies on screen.
export function rerank(rows) {
  const ranked = rows.map((r) => ({ ...r }));
  for (const [metric, { rank }] of Object.entries(METRICS)) {
    const direction = metric === "debt_to_equity" ? 1 : -1;
    for (const row of ranked) {
      const better = (other) => other[metric] !== null && direction * (other[metric] - row[metric]) < 0;
      row[rank] = row[metric] === null ? ranked.length : 1 + rows.filter(better).length;
    }
  }
  return ranked;
}

export const median = (values) => {
  const sorted = [...values].sort((a, b) => a - b);
  const mid = Math.floor(sorted.length / 2);
  return sorted.length % 2 ? sorted[mid] : (sorted[mid - 1] + sorted[mid]) / 2;
};

// One-sentence answer to the chosen question.
export function answer(view, rows) {
  if (view === "overview") return peerHeadline(rows);
  if (view === "growth_margin") {
    const known = rows.filter((r) => r.net_margin !== null && r.revenue_growth !== null);
    if (!known.length) return { title: "Not enough data for this question", text: "" };
    const [margin, growth] = [median(known.map((r) => r.net_margin)), median(known.map((r) => r.revenue_growth))];
    const both = known.filter((r) => r.net_margin > margin && r.revenue_growth > growth).map(shortName);
    return {
      title: both.length
        ? `${list(both)} ${both.length > 1 ? "beat" : "beats"} the group on both growth and profit`
        : "No company beats the group on both growth and profit",
      text: `The middle of this group is ${formatRatio("revenue_growth", growth)} growth and ${formatRatio("net_margin", margin)} net margin.`,
    };
  }
  const ranked = rows.filter((r) => r[view] !== null).sort((a, b) => a[METRICS[view].rank] - b[METRICS[view].rank]);
  if (!ranked.length) return { title: "Not enough data for this question", text: "" };
  const [first, last] = [ranked[0], ranked.at(-1)];
  const value = formatRatio(view, first[view]);
  const titles = {
    net_margin: `${shortName(first)} keeps the most profit: ${value} of its revenue`,
    revenue_growth: `${shortName(first)} is growing fastest: ${value} in one year`,
    debt_to_equity: `${shortName(first)} owes the least for its size: ${value} its equity`,
  };
  const text = last === first ? "" : `${shortName(last)} is at the other end with ${formatRatio(view, last[view])}.`;
  return { title: titles[view], text };
}

const words = (text) => new Set((text.toLowerCase().match(/[a-z0-9]+/g) || []).filter((w) => w.length > 3));
const sentences = (text) => text.split(/(?<=[.!?;])(?<!U\.S\.)(?<!Inc\.)\s+(?=[A-Z"“•])/);

// Splits a passage into parts and marks the sentences closest to what the answer says about it.
export function markPassage(passage, answer, sourceId) {
  const cited = answer.split(/(?<=\])\s+|\n+/).filter((s) => s.includes(`[${sourceId}]`)).join(" ");
  const wanted = words(cited || answer);
  const parts = sentences(passage).map((text) => {
    const own = [...words(text)];
    const shared = own.filter((w) => wanted.has(w)).length;
    return { text, score: shared >= 3 ? shared / own.length : 0 };
  });
  const best = parts
    .filter((p) => p.score >= 0.3)
    .sort((a, b) => b.score - a.score)
    .slice(0, 2);
  return parts.map((p) => ({ text: p.text, marked: best.includes(p) }));
}

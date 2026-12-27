export const METRICS = {
  net_margin: { label: "Net margin", kind: "percent", rank: "net_margin_rank" },
  revenue_growth: { label: "Revenue growth", kind: "percent", rank: "growth_rank" },
  debt_to_equity: { label: "Liabilities / equity", kind: "multiple", rank: "leverage_rank" },
};

// SEC names are long and often in capitals. These are the names people use.
const SHORT_NAMES = {
  AAPL: "Apple",
  AMZN: "Amazon",
  CSCO: "Cisco",
  GOOGL: "Alphabet",
  IBM: "IBM",
  INTC: "Intel",
  META: "Meta",
  MSFT: "Microsoft",
  NVDA: "NVIDIA",
  ORCL: "Oracle",
};
export const shortName = (company) => SHORT_NAMES[company.ticker] || company.name;

export function formatRatio(metric, value) {
  if (value === null || value === undefined) return "n/a";
  return METRICS[metric].kind === "multiple" ? `${value.toFixed(2)}x` : `${(value * 100).toFixed(1)}%`;
}

export function formatUsd(value, digits = 1) {
  const size = Math.abs(value);
  const sign = value < 0 ? "-" : "";
  if (size >= 1e9) return `${sign}$${(size / 1e9).toFixed(digits)}B`;
  if (size >= 1e6) return `${sign}$${(size / 1e6).toFixed(digits)}M`;
  return `${sign}$${size.toLocaleString("en-US")}`;
}

export const formatDate = (iso) =>
  new Date(iso).toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });

export const filingUrl = (cik, accession) =>
  `https://www.sec.gov/Archives/edgar/data/${cik}/${accession.replaceAll("-", "")}/`;

export const STATUS_LABELS = {
  draft: "Draft",
  pending_approval: "Waiting for approval",
  published: "Published",
  rejected: "Rejected",
};

export const CONCEPT_LABELS = {
  revenue: "Revenue",
  net_income: "Net income",
  total_assets: "Total assets",
  total_liabilities: "Total liabilities",
  equity: "Stockholders' equity",
  operating_cash_flow: "Operating cash flow",
};

"""The peer group. The one place where companies are listed; seed, pipeline and assistant use it."""

# ticker -> (CIK, name used until SEC data is loaded, words people use in questions)
COMPANIES = {
    "AAPL": (320193, "Apple Inc.", ["apple"]),
    "MSFT": (789019, "Microsoft Corp", ["microsoft"]),
    "GOOGL": (1652044, "Alphabet Inc.", ["alphabet", "google"]),
    "AMZN": (1018724, "Amazon.com, Inc.", ["amazon", "aws"]),
    "META": (1326801, "Meta Platforms, Inc.", ["meta", "facebook"]),
    "NVDA": (1045810, "NVIDIA Corp", ["nvidia"]),
    "INTC": (50863, "Intel Corporation", ["intel"]),
    "ORCL": (1341439, "Oracle Corporation", ["oracle"]),
    "CSCO": (858877, "Cisco Systems, Inc.", ["cisco"]),
    "IBM": (51143, "International Business Machines Corp", ["ibm"]),
}

TICKER_BY_CIK = {cik: ticker for ticker, (cik, _, _) in COMPANIES.items()}
CIK_BY_ALIAS = {
    alias: cik for ticker, (cik, _, words) in COMPANIES.items() for alias in [ticker.lower(), *words]
}

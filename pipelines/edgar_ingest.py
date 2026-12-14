import time
import requests
from bs4 import BeautifulSoup
from backend.db import get_connection

# EDGAR blocks requests without a name and email. Use your own.
HEADERS = {"User-Agent": "Shreyansh Dubey dshreyu32@gmail.com"}
CIK = "0000320193"  # Apple's company ID on EDGAR

def get_latest_10k():
    url = f"https://data.sec.gov/submissions/CIK{CIK}.json"
    resp = requests.get(url, headers=HEADERS)
    resp.raise_for_status()
    recent = resp.json()["filings"]["recent"]
    for i, form in enumerate(recent["form"]):
        if form == "10-K":
            return recent["accessionNumber"][i], recent["primaryDocument"][i]
    raise ValueError("No 10-K found")

def fetch_text(accession, doc):
    folder = accession.replace("-", "")
    url = f"https://www.sec.gov/Archives/edgar/data/{int(CIK)}/{folder}/{doc}"
    time.sleep(0.2)  # be polite: EDGAR limits request speed
    resp = requests.get(url, headers=HEADERS)
    resp.raise_for_status()
    soup = BeautifulSoup(resp.text, "html.parser")
    return " ".join(soup.get_text(" ").split())

def main():
    accession, doc = get_latest_10k()
    text = fetch_text(accession, doc)
    filename = f"AAPL_10K_{accession}"
    with get_connection() as conn:
        with conn.cursor() as cur:
            cur.execute(
                "INSERT INTO documents (filename, content) VALUES (%s, %s) "
                "ON CONFLICT (filename) DO NOTHING",
                (filename, text),
            )
    print(f"Stored {filename}, {len(text)} characters")

if __name__ == "__main__":
    main()
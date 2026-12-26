"""Extract Item 1A (Risk Factors) and Item 7 (MD&A) text from downloaded 10-Ks.
Run from repo root: python -m pipelines.filings_extract
Reads pipelines/raw/filings/manifest.json, writes sections.json."""
import json
import re
from pathlib import Path

from bs4 import BeautifulSoup

FILINGS_DIR = Path("pipelines/raw/filings")
OUT_PATH = FILINGS_DIR / "sections.json"
MIN_CHARS = 2000  # shorter than this = probably not the real section

SEP = r"[\s.\-–—:]*"  # spaces, dots, dashes or colons between words
def loose(word: str) -> str:
    """'risk' -> 'r\\s*i\\s*s\\s*k', so 'R ISK' (small-caps styling) still matches."""
    return r"\s*".join(word)


ITEM = loose("item")
SECTIONS = {
    "1A": (
        rf"{ITEM}\s*1\s*a{SEP}{loose('risk')}\s*{loose('factors')}",
        rf"{ITEM}\s*1\s*b|{ITEM}\s*1\s*c|{ITEM}\s*2{SEP}{loose('properties')}",
    ),
    "7": (
        rf"{ITEM}\s*7{SEP}{loose('management')}['’]?\s*s\s*{loose('discussion')}",
        rf"{ITEM}\s*7\s*a|{ITEM}\s*8{SEP}{loose('financial')}\s*{loose('statements')}",
    ),
}

def html_to_text(html: bytes) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style"]):
        tag.decompose()
    text = soup.get_text("\n").replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n\s*\n+", "\n\n", text)


def extract_section(text: str, start_pat: str, end_pat: str) -> str:
    end_re = re.compile(end_pat, re.IGNORECASE)
    best = ""
    for start in re.finditer(start_pat, text, re.IGNORECASE):
        end = end_re.search(text, start.end())
        if end:
            candidate = text[start.start():end.start()].strip()
            if len(candidate) > len(best):
                best = candidate
    return best


def main():
    manifest = json.loads((FILINGS_DIR / "manifest.json").read_text(encoding="utf-8"))
    results = []
    for f in manifest:
        html = (FILINGS_DIR / f["file"]).read_bytes()
        text = html_to_text(html)
        for section, (start_pat, end_pat) in SECTIONS.items():
            content = extract_section(text, start_pat, end_pat)
            status = "OK" if len(content) >= MIN_CHARS else ("SHORT" if content else "MISSING")
            print(f"{f['ticker']:5} {f['fiscal_year']} Item {section:2}  {len(content):>8} chars  {status}")
            if status == "OK":
                results.append(
                    {
                        "cik": f["cik"],
                        "ticker": f["ticker"],
                        "fiscal_year": f["fiscal_year"],
                        "accession_number": f["accession_number"],
                        "url": f["url"],
                        "section": section,
                        "content": content,
                    }
                )
    OUT_PATH.write_text(json.dumps(results, indent=2), encoding="utf-8")
    print(f"Done: {len(results)} of {len(manifest) * len(SECTIONS)} sections saved to {OUT_PATH}")


if __name__ == "__main__":
    main()

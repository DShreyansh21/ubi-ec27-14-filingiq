"""Extract Item 1A (Risk Factors) and Item 7 (MD&A) text from downloaded 10-Ks.
Run from repo root: python -m pipelines.filings_extract
Reads pipelines/raw/filings/manifest.json, writes sections.json.

Companies do not all follow the "Item 1A" / "Item 7" layout, so there are three ways to find a section:
  items     "Item 1A. Risk Factors" ... "Item 1B"                      most companies
  headings  the same chapters under plain headings, without item numbers    Intel
  exhibit   Item 7 only says "see our Annual Report", which is Exhibit 13    IBM
The next way is used only when the one before found nothing long enough."""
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

# Headings that stand alone on a line. Case matters: "risk factors" inside a sentence must not match.
HEADINGS = {
    "1A": (
        r"^[ ]*Risk Factors[ ]*$",
        r"^[ ]*(?:Sales and Marketing|Other Key Information|Unresolved Staff Comments|Cybersecurity)[ ]*$",
    ),
    "7": (
        r"^[ ]*Management['’]s Discussion and Analysis[ ]*$",
        r"^[ ]*Risk Factors(?: and Other Key Information)?[ ]*$",
    ),
}
EXHIBIT_7 = (r"^[ ]*Management Discussion[ ]*$", r"^[ ]*Report of Management[ ]*$")


def html_to_text(html: bytes) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style"]):
        tag.decompose()
    text = soup.get_text("\n").replace("\xa0", " ")
    text = re.sub(r"[ \t]+", " ", text)
    return re.sub(r"\n\s*\n+", "\n\n", text)


def extract_section(text: str, start_pat: str, end_pat: str, flags=re.IGNORECASE) -> str:
    """The longest text between a start and the next end. A table of contents gives only short ones."""
    end_re = re.compile(end_pat, flags)
    best = ""
    for start in re.finditer(start_pat, text, flags):
        end = end_re.search(text, start.end())
        if end:
            candidate = text[start.start():end.start()].strip()
            if len(candidate) > len(best):
                best = candidate
    return best


def find_section(section: str, text: str, exhibit: str = "") -> tuple[str, str]:
    """(text, how it was found). The text is empty when no way gives at least MIN_CHARS."""
    ways = [
        ("items", text, SECTIONS[section], re.IGNORECASE),
        ("headings", text, HEADINGS[section], re.MULTILINE),
    ]
    if section == "7":
        ways.append(("exhibit", exhibit, EXHIBIT_7, re.MULTILINE))
    for way, source, patterns, flags in ways:
        content = extract_section(source, *patterns, flags)
        if len(content) >= MIN_CHARS:
            return content, way
    return "", "missing"


def read_text(name: str | None) -> str:
    return html_to_text((FILINGS_DIR / name).read_bytes()) if name else ""


def main():
    manifest = json.loads((FILINGS_DIR / "manifest.json").read_text(encoding="utf-8"))
    results = []
    for f in manifest:
        text, exhibit = read_text(f["file"]), read_text(f.get("exhibit_file"))
        for section in SECTIONS:
            content, way = find_section(section, text, exhibit)
            print(f"{f['ticker']:5} {f['fiscal_year']} Item {section:2}  {len(content):>8} chars  {way}")
            if content:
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

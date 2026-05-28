"""
webscraper — a general-purpose web data extraction CLI tool
Usage: python scraper.py --help
"""

import argparse
import re
import sys
import time
import random
from pathlib import Path
from urllib.parse import urljoin, urlparse

import pandas as pd
import requests
from bs4 import BeautifulSoup


# ── Helpers ────────────────────────────────────────────────────────────────────

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/124.0.0.0 Safari/537.36"
    )
}

EMAIL_RE = re.compile(r"[\w\.\+\-]+@[\w\-]+\.[a-zA-Z]{2,}")


def fetch(url: str, timeout: int = 15) -> BeautifulSoup | None:
    """GET a page and return a BeautifulSoup object, or None on failure."""
    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout)
        resp.raise_for_status()
        return BeautifulSoup(resp.text, "html.parser")
    except requests.RequestException as exc:
        print(f"[ERROR] Could not fetch {url}: {exc}", file=sys.stderr)
        return None


def polite_sleep(min_s: float = 1.0, max_s: float = 3.0) -> None:
    """Random delay to avoid hammering servers."""
    time.sleep(random.uniform(min_s, max_s))


def save(records: list[dict], output: str) -> None:
    """Save records to Excel (.xlsx) or CSV based on the file extension."""
    if not records:
        print("[INFO] No data collected — nothing to save.")
        return
    df = pd.DataFrame(records)
    path = Path(output)
    if path.suffix.lower() == ".csv":
        df.to_csv(path, index=False, encoding="utf-8-sig")
    else:
        df.to_excel(path, index=False)
    print(f"\n[OK] {len(df)} records saved → {path}")


# ── Extraction modes ───────────────────────────────────────────────────────────

def extract_emails(soup: BeautifulSoup, url: str) -> list[dict]:
    """Find all e-mail addresses on the page."""
    text = soup.get_text(" ")
    emails = sorted(set(EMAIL_RE.findall(text)))
    return [{"url": url, "email": e} for e in emails]


def extract_links(soup: BeautifulSoup, url: str) -> list[dict]:
    """Collect all hyperlinks found on the page."""
    records = []
    for tag in soup.find_all("a", href=True):
        href = tag["href"].strip()
        if not href or href.startswith(("#", "javascript", "mailto")):
            continue
        full = urljoin(url, href)
        records.append({"url": url, "link_text": tag.get_text(strip=True), "link_href": full})
    return records


def extract_selector(soup: BeautifulSoup, url: str, selector: str) -> list[dict]:
    """Extract text from every element matching a CSS selector."""
    records = []
    for el in soup.select(selector):
        records.append({"url": url, "selector": selector, "text": el.get_text(strip=True)})
    return records


def extract_table(soup: BeautifulSoup, url: str, table_index: int = 0) -> list[dict]:
    """Parse an HTML table into rows."""
    tables = soup.find_all("table")
    if not tables:
        print("[WARN] No <table> found on this page.")
        return []
    if table_index >= len(tables):
        print(f"[WARN] Table index {table_index} out of range (found {len(tables)} tables).")
        table_index = 0
    rows = []
    table = tables[table_index]
    headers = [th.get_text(strip=True) for th in table.find_all("th")]
    for tr in table.find_all("tr"):
        cells = [td.get_text(strip=True) for td in tr.find_all("td")]
        if not cells:
            continue
        if headers and len(cells) == len(headers):
            rows.append(dict(zip(headers, cells)))
        else:
            rows.append({f"col_{i}": v for i, v in enumerate(cells)})
    return [{"url": url, **r} for r in rows]


# ── Multi-page crawl ───────────────────────────────────────────────────────────

def crawl(
    start_url: str,
    mode: str,
    selector: str | None,
    table_index: int,
    max_pages: int,
    next_selector: str,
    delay_min: float,
    delay_max: float,
) -> list[dict]:
    """
    Visit pages sequentially, following a 'next page' link up to max_pages.
    """
    all_records: list[dict] = []
    url = start_url
    visited: set[str] = set()

    for page_num in range(1, max_pages + 1):
        if url in visited:
            print(f"[INFO] Already visited {url}, stopping.")
            break
        visited.add(url)

        print(f"[PAGE {page_num}] {url}")
        soup = fetch(url)
        if soup is None:
            break

        # Extract
        if mode == "emails":
            records = extract_emails(soup, url)
        elif mode == "links":
            records = extract_links(soup, url)
        elif mode == "table":
            records = extract_table(soup, url, table_index)
        elif mode == "selector":
            if not selector:
                print("[ERROR] --selector is required for selector mode.", file=sys.stderr)
                sys.exit(1)
            records = extract_selector(soup, url, selector)
        else:
            print(f"[ERROR] Unknown mode: {mode}", file=sys.stderr)
            sys.exit(1)

        print(f"         → {len(records)} items extracted")
        all_records.extend(records)

        # Next page
        if page_num >= max_pages:
            break
        next_tag = soup.select_one(next_selector)
        if not next_tag:
            print("[INFO] No next-page link found — done.")
            break
        next_href = next_tag.get("href", "")
        if not next_href:
            break
        url = urljoin(url, next_href)
        polite_sleep(delay_min, delay_max)

    return all_records


# ── CLI ────────────────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="scraper",
        description="webscraper — extract structured data from any website",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Collect all e-mail addresses from a single page
  python scraper.py --url https://example.com --mode emails --output emails.xlsx

  # Extract all links from a page
  python scraper.py --url https://example.com --mode links --output links.csv

  # Parse the first HTML table on a page
  python scraper.py --url https://example.com/table --mode table --output data.xlsx

  # Extract text from every element matching a CSS selector
  python scraper.py --url https://example.com --mode selector --selector "h2.title" --output titles.xlsx

  # Crawl up to 10 pages, following 'Next' links
  python scraper.py --url https://example.com/list --mode emails \\
      --max-pages 10 --next-selector "a.next" --output all_emails.xlsx
""",
    )
    p.add_argument("--url",           required=True,  help="Starting URL to scrape")
    p.add_argument("--mode",          required=True,
                   choices=["emails", "links", "table", "selector"],
                   help="What to extract: emails | links | table | selector")
    p.add_argument("--output",        default="output.xlsx",
                   help="Output file — .xlsx or .csv  (default: output.xlsx)")
    p.add_argument("--selector",      default=None,
                   help="CSS selector (required for --mode selector)")
    p.add_argument("--table-index",   type=int, default=0,
                   help="Which <table> to parse, zero-indexed (default: 0)")
    p.add_argument("--max-pages",     type=int, default=1,
                   help="Maximum number of pages to crawl (default: 1)")
    p.add_argument("--next-selector", default="a[rel='next']",
                   help="CSS selector for the 'next page' link (default: a[rel='next'])")
    p.add_argument("--delay-min",     type=float, default=1.0,
                   help="Minimum delay between requests in seconds (default: 1.0)")
    p.add_argument("--delay-max",     type=float, default=3.0,
                   help="Maximum delay between requests in seconds (default: 3.0)")
    return p


def main() -> None:
    parser = build_parser()
    args = parser.parse_args()

    # Validate URL
    parsed = urlparse(args.url)
    if not parsed.scheme or not parsed.netloc:
        print(f"[ERROR] Invalid URL: {args.url}", file=sys.stderr)
        sys.exit(1)

    print(f"\nwebscraper starting")
    print(f"  URL    : {args.url}")
    print(f"  mode   : {args.mode}")
    print(f"  pages  : up to {args.max_pages}")
    print(f"  output : {args.output}\n")

    records = crawl(
        start_url=args.url,
        mode=args.mode,
        selector=args.selector,
        table_index=args.table_index,
        max_pages=args.max_pages,
        next_selector=args.next_selector,
        delay_min=args.delay_min,
        delay_max=args.delay_max,
    )

    save(records, args.output)


if __name__ == "__main__":
    main()

# webscraper

A lightweight, general-purpose command-line tool for extracting structured data from websites — e-mails, links, tables, or any CSS-selected elements — and saving them to Excel or CSV.

---

## Features

- **4 extraction modes** — emails, links, HTML tables, CSS selector
- **Multi-page crawl** — follows "next page" links automatically
- **Polite by default** — randomised delay between requests to avoid overloading servers
- **Flexible output** — `.xlsx` or `.csv`
- **Zero configuration** — everything via CLI flags; no hardcoded URLs or credentials

## Installation

```bash
git clone https://github.com/ekrmsnr/webscraper.git
cd webscraper

python -m venv venv
source venv/bin/activate   # Windows: venv\Scripts\activate

pip install -r requirements.txt
```

## Usage

```
python scraper.py --url URL --mode MODE [options]
```

### Options

| Flag | Description | Default |
|---|---|---|
| `--url` | Starting URL *(required)* | — |
| `--mode` | `emails` \| `links` \| `table` \| `selector` *(required)* | — |
| `--output` | Output file (`.xlsx` or `.csv`) | `output.xlsx` |
| `--selector` | CSS selector — required for `selector` mode | — |
| `--table-index` | Which `<table>` to parse (0-indexed) | `0` |
| `--max-pages` | Maximum pages to crawl | `1` |
| `--next-selector` | CSS selector for the "next page" link | `a[rel='next']` |
| `--delay-min` | Minimum delay between requests (seconds) | `1.0` |
| `--delay-max` | Maximum delay between requests (seconds) | `3.0` |

## Examples

```bash
# Extract all e-mail addresses from a single page
python scraper.py --url https://example.com/contact --mode emails --output contacts.xlsx

# Collect all links on a page
python scraper.py --url https://example.com --mode links --output links.csv

# Parse the first HTML table on a page
python scraper.py --url https://example.com/stats --mode table --output data.xlsx

# Extract text from every element matching a CSS selector
python scraper.py --url https://example.com/news --mode selector --selector "h2.article-title" --output titles.xlsx

# Crawl up to 20 pages, following pagination links
python scraper.py --url https://example.com/directory \
    --mode emails \
    --max-pages 20 \
    --next-selector "a.pagination-next" \
    --delay-min 2 --delay-max 5 \
    --output all_emails.xlsx
```

## Output format

Each row in the output file contains the source URL alongside the extracted data. Example for `--mode emails`:

| url | email |
|---|---|
| https://example.com/contact | info@example.com |
| https://example.com/team | john@example.com |

## Project structure

```
.
├── scraper.py        # CLI entry point & extraction logic
├── requirements.txt
├── .gitignore
└── README.md
```

## Notes

- Always check a website's `robots.txt` and Terms of Service before scraping.
- Use `--delay-min` and `--delay-max` to be respectful of server load.
- For JavaScript-heavy sites (SPAs), consider switching the fetch layer to Selenium.

## Tech stack

`Python` · `requests` · `BeautifulSoup4` · `pandas` · `openpyxl`

## Author

**Ekrem Şener** — B.Sc. Chemistry, Istanbul Technical University

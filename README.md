# Archiscrap

![Python](https://img.shields.io/badge/Python-3.10+-blue?logo=python&logoColor=white)
![Selenium](https://img.shields.io/badge/Selenium-scraping-43B02A?logo=selenium&logoColor=white)
![License](https://img.shields.io/badge/License-MIT-green)

Automated pipeline to extract, audit, and enrich architect profiles from [architectes-pour-tous.fr](https://www.architectes-pour-tous.fr).

Built for web agencies doing B2B prospecting: identifies firms with outdated or poorly optimized websites and ranks them by improvement potential.

---

## Pipeline

```
scraper.py  →  output/architects.csv
                     ↓
analyzer.py  →  output/analysis.csv   +   output/reports/*.json
                     ↓
email_finder.py  →  output/final.csv
```

| Step | Script | Description |
|---|---|---|
| 1 | `scraper.py` | Scrapes architect profiles (name, address, phone, website, email) |
| 2 | `analyzer.py` | Runs Lighthouse audits and computes a **potential score** per site |
| 3 | `email_finder.py` | Crawls each website to find the best contact email |

---

## Installation

```bash
git clone https://github.com/Bist0uille/Archiscrap.git
cd Archiscrap
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

> Lighthouse is required for step 2:
> ```bash
> npm install -g lighthouse
> ```

---

## Usage

### Step 1 — Scrape profiles

```bash
python scraper.py --lat 44.84 --lon -0.58 --radius 25 --pages 5
```

| Argument | Description | Default |
|---|---|---|
| `--lat` | Latitude of search center | required |
| `--lon` | Longitude of search center | required |
| `--radius` | Search radius in km | `25` |
| `--pages` | Number of pagination pages | `5` |
| `--output` | Output CSV path | `output/architects.csv` |

### Step 2 — Audit websites

```bash
python analyzer.py
```

Reads `output/architects.csv`, runs Lighthouse on each website, outputs a ranked CSV sorted by **potential score** (highest = best prospect).

| Argument | Default |
|---|---|
| `--input` | `output/architects.csv` |
| `--output` | `output/analysis.csv` |
| `--reports` | `output/reports/` |

### Step 3 — Find contact emails

```bash
python email_finder.py
```

Crawls each architect's website (main page + contact page) to extract the most relevant email address.

| Argument | Default |
|---|---|
| `--input` | `output/analysis.csv` |
| `--output` | `output/final.csv` |

---

## Output format

`output/final.csv` contains:

| Column | Description |
|---|---|
| `name` | Architect or firm name |
| `address` | Postal address |
| `phone` | Phone number |
| `website` | Website URL |
| `email` | Email from profile page |
| `performance` | Lighthouse performance score (0-100) |
| `accessibility` | Lighthouse accessibility score |
| `seo` | Lighthouse SEO score |
| `potential_score` | Composite improvement potential score |
| `suggested_actions` | Quick wins identified by the audit |
| `found_email` | Best contact email found on the website |

---

## Potential score logic

The potential score measures **how easy the site is to improve**, not its current quality.
A high score means a well-targeted prospect for a web agency pitch.

| Signal | Points |
|---|---|
| Low performance score | up to +100 (base) |
| Unoptimized images | +20 |
| No caching policy | +15 |
| Render-blocking resources | +15 |
| Missing security headers | +10 |
| Missing meta description | +10 |
| Missing `<main>` landmark | +5 |

---

## Legal notice

This tool targets publicly available data on architectes-pour-tous.fr for commercial prospecting purposes.
Usage must comply with the site's terms of service and applicable data protection regulations (GDPR / RGPD).
No personal data is stored in this repository — all output files are gitignored.

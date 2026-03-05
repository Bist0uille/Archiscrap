"""
email_finder.py — Step 3
Crawls each architect's website to find the most relevant contact email.
Scores emails by domain match, contact page context, and footer presence.

Usage:
    python email_finder.py
    python email_finder.py --input output/analysis.csv --output output/final.csv
"""

import argparse
import csv
import os
import re
import time
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup

from config import ANALYSIS_OUTPUT, FINAL_OUTPUT, REQUEST_TIMEOUT, SCRAPE_DELAY

HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/120.0.0.0 Safari/537.36"
    )
}

EMAIL_RE = re.compile(
    r"[a-zA-Z0-9._%+-]+(?:\s*\[at\]\s*|\s*\(at\)\s*|@)"
    r"[a-zA-Z0-9.-]+(?:\s*\[dot\]\s*|\s*\(dot\)\s*|\.)[a-zA-Z]{2,}",
    re.IGNORECASE,
)
MAILTO_RE = re.compile(
    r"mailto:([a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,})", re.IGNORECASE
)
JUNK_DOMAINS = {"wixpress.com", "sentry.io", "example.com", "mail-tester.com"}
CONTACT_KEYWORDS = {"contact", "about", "mentions-legales", "a-propos", "nous-contacter"}
GENERIC_PROVIDERS = {"gmail.com", "yahoo.com", "hotmail.com", "outlook.com", "orange.fr", "wanadoo.fr"}


def normalize_url(url):
    url = url.strip()
    if url.startswith("//"):
        return "https:" + url
    if not url.startswith(("http://", "https://")):
        return "https://" + url
    return url


def extract_emails(text):
    raw = EMAIL_RE.findall(text) + MAILTO_RE.findall(text)
    cleaned = set()
    for e in raw:
        e = e.lower().replace(" [at] ", "@").replace(" (at) ", "@")
        e = e.replace(" [dot] ", ".").replace(" (dot) ", ".")
        if re.match(r"^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$", e):
            cleaned.add(e)
    return cleaned


def score_email(email, site_domain):
    domain = email.split("@")[-1]
    if any(j in domain for j in JUNK_DOMAINS):
        return -100
    site_root = ".".join(site_domain.split(".")[-2:])
    email_root = ".".join(domain.split(".")[-2:])
    score = 0
    if site_root == email_root:
        score += 10
    prefixes = {"info", "contact", "accueil", "agence", "studio", "atelier"}
    if any(email.startswith(p + "@") for p in prefixes):
        score += 3
    if site_root != email_root and domain in GENERIC_PROVIDERS:
        score -= 1
    return score


def fetch_emails(url, domain, boost=0):
    try:
        r = requests.get(url, headers=HEADERS, timeout=REQUEST_TIMEOUT)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        scores = {}
        for email in extract_emails(r.text):
            scores[email] = scores.get(email, 0) + score_email(email, domain) + boost
        footer = soup.find("footer")
        if footer:
            for email in extract_emails(str(footer)):
                scores[email] = scores.get(email, 0) + score_email(email, domain) + 5 + boost
        return scores, soup
    except requests.RequestException:
        return {}, None


def find_best_email(base_url):
    domain = urlparse(base_url).netloc
    all_scores = {}

    scores, soup = fetch_emails(base_url, domain, boost=2)
    all_scores.update(scores)

    if soup:
        for a in soup.find_all("a", href=True):
            href = a["href"].lower()
            text = " ".join(a.strings).lower()
            if any(kw in href or kw in text for kw in CONTACT_KEYWORDS):
                contact_url = urljoin(base_url, a["href"])
                if urlparse(contact_url).netloc == domain:
                    time.sleep(SCRAPE_DELAY)
                    page_scores, _ = fetch_emails(contact_url, domain, boost=3)
                    for email, s in page_scores.items():
                        all_scores[email] = all_scores.get(email, 0) + s

    filtered = {e: s for e, s in all_scores.items() if s > -50}
    if not filtered:
        return "N/A"
    return max(filtered, key=filtered.get)


def enrich(input_csv, output_csv):
    os.makedirs(os.path.dirname(output_csv), exist_ok=True)

    with open(input_csv, "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    fieldnames = list(rows[0].keys()) + ["found_email"] if rows else []

    with open(output_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()

        for i, row in enumerate(rows, 1):
            url_raw = row.get("website", "").strip()
            if url_raw and url_raw != "N/A":
                url = normalize_url(url_raw)
                print(f"[{i}/{len(rows)}] Searching email for {row.get('name', url)}")
                row["found_email"] = find_best_email(url)
            else:
                row["found_email"] = "N/A"
            writer.writerow(row)

    print(f"\nDone. Final results saved to {output_csv}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Extract contact emails from architect websites")
    parser.add_argument("--input", default=ANALYSIS_OUTPUT, help="Input CSV from analyzer.py")
    parser.add_argument("--output", default=FINAL_OUTPUT, help="Output CSV path")
    args = parser.parse_args()

    enrich(args.input, args.output)

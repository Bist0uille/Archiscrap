"""
analyzer.py — Step 2
Runs a Lighthouse audit on each architect's website and computes
a "potential score" (1-100) reflecting how easy the site is to improve.
High score = low-hanging fruit for a web agency pitch.

Usage:
    python analyzer.py
    python analyzer.py --input output/architects.csv --output output/analysis.csv
"""

import argparse
import csv
import json
import os
import re
import subprocess
from urllib.parse import urlparse

from config import ANALYSIS_OUTPUT, REPORTS_DIR, SCRAPER_OUTPUT


def normalize_url(url):
    url = url.strip()
    if url.startswith("//"):
        return "https:" + url
    if not url.startswith(("http://", "https://")):
        return "https://" + url
    return url


def url_to_filename(url):
    domain = urlparse(url).netloc
    return re.sub(r'[\\/*?:"+<>|]', "_", domain) + ".json"


def run_lighthouse(url, report_path):
    cmd = [
        "npx", "lighthouse", url,
        "--output=json",
        f"--output-path={report_path}",
        "--quiet",
        '--chrome-flags=--headless --no-sandbox',
        "--emulated-form-factor=desktop",
    ]
    try:
        subprocess.run(cmd, check=True, shell=True)
        return True
    except subprocess.CalledProcessError:
        return False


def compute_potential_score(report):
    audits = report.get("audits", {})
    categories = report.get("categories", {})

    perf = (categories.get("performance", {}).get("score") or 0) * 100
    score = 100 - perf
    actions = []

    checks = [
        ("uses-responsive-images", 20, "Unoptimized images detected"),
        ("uses-long-cache-ttl",    15, "No caching policy"),
        ("render-blocking-resources", 15, "Render-blocking resources"),
        ("content-security-policy",   10, "Missing Content-Security-Policy header"),
        ("meta-description",          10, "Missing meta description"),
        ("main-landmark",              5, "Missing <main> landmark"),
    ]
    for audit_id, points, label in checks:
        if audits.get(audit_id, {}).get("score", 1) == 0:
            score += points
            actions.append(label)

    return {
        "performance": round(perf),
        "accessibility": round((categories.get("accessibility", {}).get("score") or 0) * 100),
        "seo": round((categories.get("seo", {}).get("score") or 0) * 100),
        "potential_score": round(score),
        "suggested_actions": ", ".join(actions) or "N/A",
    }


def analyze(input_csv, output_csv, reports_dir):
    os.makedirs(reports_dir, exist_ok=True)
    os.makedirs(os.path.dirname(output_csv), exist_ok=True)

    with open(input_csv, "r", encoding="utf-8") as f:
        rows = list(csv.DictReader(f))

    print(f"Auditing {len(rows)} sites...")

    for i, row in enumerate(rows, 1):
        url_raw = row.get("website", "").strip()
        if not url_raw or url_raw == "N/A":
            row["performance"] = row["accessibility"] = row["seo"] = "N/A"
            row["potential_score"] = 0
            row["suggested_actions"] = "No website"
            continue

        url = normalize_url(url_raw)
        report_path = os.path.join(reports_dir, url_to_filename(url))

        if not os.path.exists(report_path):
            print(f"[{i}/{len(rows)}] Auditing {url}")
            run_lighthouse(url, report_path)
        else:
            print(f"[{i}/{len(rows)}] Using cached report for {url}")

        if os.path.exists(report_path):
            with open(report_path, "r", encoding="utf-8") as f:
                report = json.load(f)
            scores = compute_potential_score(report)
        else:
            scores = {"performance": "N/A", "accessibility": "N/A", "seo": "N/A",
                      "potential_score": 0, "suggested_actions": "Audit failed"}

        row.update(scores)

    rows.sort(key=lambda r: r.get("potential_score") or 0, reverse=True)

    fieldnames = list(rows[0].keys()) if rows else []
    with open(output_csv, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    print(f"\nDone. Analysis saved to {output_csv}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Lighthouse audit + potential scoring")
    parser.add_argument("--input", default=SCRAPER_OUTPUT, help="Input CSV from scraper.py")
    parser.add_argument("--output", default=ANALYSIS_OUTPUT, help="Output CSV path")
    parser.add_argument("--reports", default=REPORTS_DIR, help="Directory for Lighthouse JSON reports")
    args = parser.parse_args()

    analyze(args.input, args.output, args.reports)

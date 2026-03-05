"""
scraper.py — Step 1
Scrapes architectes-pour-tous.fr and extracts architect profiles
(name, address, phone, website, email) into a CSV file.

Usage:
    python scraper.py --lat 44.8378 --lon -0.5792 --radius 25 --pages 5
    python scraper.py --lat 44.8378 --lon -0.5792 --radius 50 --pages 10 --output output/bordeaux.csv
"""

import argparse
import csv
import os
import time

from bs4 import BeautifulSoup
from selenium import webdriver
from selenium.webdriver.chrome.service import Service as ChromeService
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as EC
from selenium.webdriver.support.ui import WebDriverWait
from webdriver_manager.chrome import ChromeDriverManager

from config import BASE_URL, SCRAPER_OUTPUT, SCRAPE_DELAY


def build_search_urls(lat, lon, radius, pages):
    base = (
        f"{BASE_URL}/architectes-pour-tous/agences"
        f"?field_geolocation_2%5Bdistance%5D%5Bfrom%5D={radius}"
        f"&field_geolocation_2%5Bvalue%5D={lat}%2C{lon}"
        f"&search_api_fulltext="
    )
    return [f"{base}&page={page}" for page in range(pages)]


def make_driver():
    options = webdriver.ChromeOptions()
    options.add_argument("--headless")
    options.add_argument("--disable-gpu")
    options.add_argument("--start-maximized")
    options.add_argument("--disable-blink-features=AutomationControlled")
    service = ChromeService(ChromeDriverManager().install())
    return webdriver.Chrome(service=service, options=options)


def accept_cookies(driver):
    try:
        btn = WebDriverWait(driver, 15).until(
            EC.element_to_be_clickable((By.ID, "didomi-notice-agree-button"))
        )
        btn.click()
    except Exception:
        pass


def get_profile_links(driver, url):
    driver.get(url)
    accept_cookies(driver)
    try:
        WebDriverWait(driver, 20).until(
            EC.presence_of_element_located(
                (By.CSS_SELECTOR, "a[href^='/architectes-pour-tous/']")
            )
        )
    except Exception:
        return []

    soup = BeautifulSoup(driver.page_source, "html.parser")
    excluded = {"agences", "collaborations", "carte-projets"}
    links = set()
    for a in soup.select("a[href^='/architectes-pour-tous/']"):
        href = a["href"]
        if href.count("/") >= 2 and not any(x in href for x in excluded):
            links.add(href)
    return list(links)


def get_profile_details(driver, path):
    url = BASE_URL + path if not path.startswith("http") else path
    driver.get(url)
    try:
        WebDriverWait(driver, 10).until(
            EC.presence_of_element_located((By.TAG_NAME, "h1"))
        )
    except Exception:
        return None

    soup = BeautifulSoup(driver.page_source, "html.parser")

    name = soup.find("h1")
    name = name.text.strip() if name else "N/A"
    if "403 Forbidden" in name or "Trouvez l'architecte" in name:
        return None

    phone = "N/A"
    phone_div = soup.find("div", class_="field--name-field-telephone")
    if phone_div:
        phone = phone_div.text.strip()
    else:
        tel = soup.find("a", href=lambda h: h and "tel:" in h)
        if tel:
            phone = tel.text.strip()

    address = "N/A"
    addr_p = soup.find("p", class_="address")
    if addr_p:
        parts = [
            s.text.strip()
            for cls in ("address-line1", "postal-code", "locality")
            if (s := addr_p.find("span", class_=cls))
        ]
        address = " ".join(parts) or "N/A"

    website = "N/A"
    links_div = soup.find("div", class_="field--name-field-liens")
    if links_div:
        a = links_div.find("a")
        if a and a.get("href"):
            website = a["href"]

    email = "N/A"
    mailto = soup.find("a", href=lambda h: h and "mailto:" in h)
    if mailto:
        email = mailto["href"].replace("mailto:", "").strip()

    return {"name": name, "address": address, "phone": phone, "website": website, "email": email}


def scrape(lat, lon, radius, pages, output):
    os.makedirs(os.path.dirname(output), exist_ok=True)
    search_urls = build_search_urls(lat, lon, radius, pages)
    driver = make_driver()

    all_links = []
    for url in search_urls:
        print(f"Collecting links from: {url}")
        links = get_profile_links(driver, url)
        all_links.extend(links)
        print(f"  -> {len(links)} profiles found")

    all_links = list(set(all_links))
    print(f"\nTotal unique profiles: {len(all_links)}")

    with open(output, "w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=["name", "address", "phone", "website", "email"])
        writer.writeheader()
        for i, link in enumerate(all_links, 1):
            details = get_profile_details(driver, link)
            if details:
                writer.writerow(details)
                print(f"[{i}/{len(all_links)}] {details['name']}")
            time.sleep(SCRAPE_DELAY)

    driver.quit()
    print(f"\nDone. Results saved to {output}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Scrape architectes-pour-tous.fr")
    parser.add_argument("--lat", type=float, required=True, help="Latitude of the search center")
    parser.add_argument("--lon", type=float, required=True, help="Longitude of the search center")
    parser.add_argument("--radius", type=int, default=25, help="Search radius in km (default: 25)")
    parser.add_argument("--pages", type=int, default=5, help="Number of pagination pages (default: 5)")
    parser.add_argument("--output", default=SCRAPER_OUTPUT, help="Output CSV path")
    args = parser.parse_args()

    scrape(args.lat, args.lon, args.radius, args.pages, args.output)

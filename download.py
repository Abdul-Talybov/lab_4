import os
import time
import re
import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse


BASE_URL = "https://spimex.com/markets/oil_products/trades/results/"
DOWNLOAD_DIR = "spimex_excel_files"

os.makedirs(DOWNLOAD_DIR, exist_ok=True)

session = requests.Session()
session.headers.update({
    "User-Agent": "Mozilla/5.0",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
})


def get_page_url(page):
    if page == 1:
        return BASE_URL
    return f"{BASE_URL.rstrip('/')}/?page=page-{page}"


def get_total_pages(soup):
    pages = []
    for a in soup.find_all("a", href=True):
        m = re.search(r"page[-](\d+)", a["href"])
        if m:
            pages.append(int(m.group(1)))
    return max(pages) if pages else 1


def extract_excel_links(soup, page_url):
    links = set()

    for a in soup.find_all("a", href=True):
        href = a["href"]

        if ".xls" in href or ".xlsx" in href:
            full_url = urljoin(page_url, a["href"])
            links.add(full_url)

    return list(links)


def download_file(url):
    original_name = os.path.basename(urlparse(url).path)

    m = re.search(r"(\d{8})\d*", original_name)
    if m:
        date_part = m.group(1)
        date_str = f"{date_part[:4]}_{date_part[4:6]}_{date_part[6:8]}"
    else:
        date_str = "unknown_date"

    ext = os.path.splitext(original_name)[1]
    name = f"oil_xls_{date_str}{ext}"

    path = os.path.join(DOWNLOAD_DIR, name)
    if os.path.exists(path):
        print(f"есть, пропуск")
        return

    # Скачивание файла
    r = session.get(url, timeout=30, stream=True)
    r.raise_for_status()

    with open(path, "wb") as f:
        f.write(r.content)


def main():
    r = session.get(BASE_URL, timeout=10)
    r.raise_for_status()
    soup = BeautifulSoup(r.text, "html.parser")
    total_pages = get_total_pages(soup)
    downloaded = set()
    for page in range(1, total_pages + 1):
        url = get_page_url(page)
        r = session.get(url, timeout=10)
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        links = extract_excel_links(soup, url)
        print(links)
        for file_url in links:
            if file_url not in downloaded:
                downloaded.add(file_url)
                download_file(file_url)
                time.sleep(0.5)
        time.sleep(1)


if __name__ == "__main__":
    main()
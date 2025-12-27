import time
import random
import re
from urllib.parse import urljoin, urlsplit, urlunsplit, quote
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

from bs4 import BeautifulSoup
import pandas as pd


BASE_URL = "https://www.booknet.co.il/משחקים-מובילים-במבצע"
PAGES_TO_SCRAPE = 3  

HEADERS = {
    "User-Agent": "Mozilla/5.0 (compatible; caveman-scraper/1.0)",
    "Accept-Language": "he-IL,he;q=0.9,en;q=0.8",
}

def caveman_sleep():
    #  wait. server no smash.
    time.sleep(random.uniform(5, 10))

def ascii_url(url: str) -> str:
    #  make url ascii so python no cry
    parts = urlsplit(url)
    path = quote(parts.path, safe="/%")
    query = quote(parts.query, safe="=&%")
    return urlunsplit((parts.scheme, parts.netloc, path, query, parts.fragment))

def fetch_html(url: str, timeout: int = 30) -> str:
    #  open url with stick (urllib)
    url = ascii_url(url)
    req = Request(url, headers=HEADERS, method="GET")
    with urlopen(req, timeout=timeout) as resp:
        raw = resp.read()
    return raw.decode("utf-8", errors="replace")

def money_from_text(txt: str):
    #  find shekel number
    if not txt:
        return None
    t = txt.replace("\xa0", " ").strip()
    m = re.search(r"(\d+(?:[.,]\d+)?)\s*₪", t)
    if not m:
        return None
    num = m.group(1).replace(",", ".")
    return f"{num} ₪"

def build_page_url(page_num: int) -> str:
    #  paging
    if page_num == 1:
        return BASE_URL
    return f"{BASE_URL}?page={page_num}"

def scrape_one_page(page_num: int) -> list[dict]:
    url = build_page_url(page_num)

    caveman_sleep()
    html = fetch_html(url)
    soup = BeautifulSoup(html, "html.parser")

    rows = []

    #  find product blocks
    candidates = soup.select(".product-item, li.product-item, .product, .item, .product-wrapper")

    if candidates:
        for c in candidates:
            a = c.select_one("a[href]")
            if not a:
                continue

            name = a.get_text(" ", strip=True)
            href = a.get("href", "").strip()
            link = urljoin("https://www.booknet.co.il", href)

            if not name or not href:
                continue

            blob = c.get_text(" ", strip=True)
            price = money_from_text(blob)

            # keep only items with a price 
            if price is None:
                continue

            rows.append({"page": page_num, "name": name, "price": price, "link": link})
    else:
        #  fallback: scan all anchors and look nearby
        for a in soup.find_all("a", href=True):
            name = a.get_text(" ", strip=True)
            href = a.get("href", "").strip()
            if not name or not href:
                continue

            link = urljoin("https://www.booknet.co.il", href)

            parent = a.parent
            blob = parent.get_text(" ", strip=True) if parent else name
            price = money_from_text(blob)

            if price is None:
                continue

            rows.append({"page": page_num, "name": name, "price": price, "link": link})

    #  remove duplicates by link
    seen = set()
    out = []
    for r in rows:
        if r["link"] in seen:
            continue
        seen.add(r["link"])
        out.append(r)

    return out

def main():
    all_rows = []
    for p in range(1, PAGES_TO_SCRAPE + 1):
        try:
            page_rows = scrape_one_page(p)
            all_rows.extend(page_rows)
            print(f"caveman got page {p}: {len(page_rows)} items")
        except (HTTPError, URLError, TimeoutError) as e:
            print(f"caveman fail page {p}: {e}")

    df = pd.DataFrame(all_rows)
    if not df.empty:
        df = df.dropna(subset=["name", "link"]).reset_index(drop=True)

    print("\nDATAFRAME:")
    print(df)

    df.to_csv("booknet_games.csv", index=False, encoding="utf-8-sig")
    print("\ncaveman saved: booknet_games.csv")

if __name__ == "__main__":
    main()

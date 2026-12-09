import asyncio
from urllib.parse import urljoin, urlparse, urlsplit

import aiohttp
import requests
from bs4 import BeautifulSoup, Tag


def normalize_url(url: str) -> str:
    parts = urlsplit(url.strip())
    host = parts.netloc.lower()
    path = parts.path.rstrip("/")
    return f"{host}{path}"


def get_heading_from_html(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    h_tag = soup.find("h1") or soup.find("h2")
    return h_tag.get_text(strip=True) if isinstance(h_tag, Tag) else ""


def get_first_paragraph_from_html(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    main = soup.find("main")

    p_tag = None
    if isinstance(main, Tag):
        p_tag = main.find("p")
    if p_tag is None:
        p_tag = soup.find("p")

    return p_tag.get_text(strip=True) if isinstance(p_tag, Tag) else ""


def get_urls_from_html(html, base_url):
    soup = BeautifulSoup(html, "html.parser")
    urls = []
    for anchor in soup.find_all("a"):
        href = anchor.get("href")
        if href:
            urls.append(urljoin(base_url, href))
    return urls


def get_images_from_html(html, base_url):
    soup = BeautifulSoup(html, "html.parser")
    images = []
    for img in soup.find_all("img"):
        src = img.get("src")
        if src:
            images.append(urljoin(base_url, src))
    return images


def extract_page_data(html: str, page_url: str):
    return {
        "url": page_url,
        "heading": get_heading_from_html(html),
        "first_paragraph": get_first_paragraph_from_html(html),
        "outgoing_links": get_urls_from_html(html, page_url),
        "image_urls": get_images_from_html(html, page_url),
    }


def get_html(url):
    try:
        response = requests.get(url, headers={"User-Agent": "BootCrawler/1.0"})
    except Exception as e:
        raise Exception(f"network error while fetching {url}: {e}")

    if response.status_code >= 400:
        raise Exception(f"got HTTP error: {response.status_code} {response.reason}")

    content_type = response.headers.get("content-type", "")
    if "text/html" not in content_type:
        raise Exception(f"got non-HTML response: {content_type}")

    return response.text


def crawl_page(base_url, current_url=None, page_data=None):
    # First call: start at the base URL with an empty dictionary
    if current_url is None:
        current_url = base_url
    if page_data is None:
        page_data = {}

    # Stay on the same domain
    if urlparse(current_url).netloc != urlparse(base_url).netloc:
        return page_data

    # Skip pages we've already crawled
    normalized_url = normalize_url(current_url)
    if normalized_url in page_data:
        return page_data

    print(f"crawling {current_url}")
    try:
        html = get_html(current_url)
    except Exception as e:
        print(f"  error fetching {current_url}: {e}")
        return page_data

    data = extract_page_data(html, current_url)
    page_data[normalized_url] = data

    # Recursively crawl every link found on this page
    for next_url in data["outgoing_links"]:
        crawl_page(base_url, next_url, page_data)

    return page_data


class AsyncCrawler:
    def __init__(self, base_url, max_concurrency=3, max_pages=10):
        self.base_url = base_url
        self.base_domain = urlparse(base_url).netloc
        self.page_data = {}
        self.lock = asyncio.Lock()
        self.max_concurrency = max_concurrency
        self.semaphore = asyncio.Semaphore(max_concurrency)
        self.session = None

        self.max_pages = max_pages
        self.should_stop = False
        self.all_tasks = set()

    async def __aenter__(self):
        self.session = aiohttp.ClientSession()
        return self

    async def __aexit__(self, exc_type, exc, tb):
        await self.session.close()

    async def add_page_visit(self, normalized_url):
        async with self.lock:
            if self.should_stop:
                return False
            if normalized_url in self.page_data:
                return False
            if len(self.page_data) >= self.max_pages:
                self.should_stop = True
                print("Reached maximum number of pages to crawl.")
                # Fetches that are already running are left to finish.
                return False
            self.page_data[normalized_url] = None  # reserve the slot
            return True

    async def get_html(self, url):
        try:
            async with self.session.get(
                url, headers={"User-Agent": "BootCrawler/1.0"}
            ) as resp:
                if resp.status >= 400:
                    print(f"Error: HTTP {resp.status} for {url}")
                    return None
                if "text/html" not in resp.headers.get("content-type", ""):
                    print(f"Error: non-HTML content at {url}")
                    return None
                return await resp.text()
        except Exception as e:
            print(f"Error fetching {url}: {e}")
            return None

    async def crawl_page(self, current_url):
        if self.should_stop:
            return

        if urlparse(current_url).netloc != self.base_domain:
            return

        normalized = normalize_url(current_url)
        if not await self.add_page_visit(normalized):
            return

        async with self.semaphore:
            print(
                f"Crawling {current_url} (active: {self.max_concurrency - self.semaphore._value})"
            )
            html = await self.get_html(current_url)
            if html is None:
                return
            page_info = extract_page_data(html, current_url)
            async with self.lock:
                self.page_data[normalized] = page_info
            next_urls = page_info.get("outgoing_links", [])

        if self.should_stop:
            return

        tasks = []
        for url in next_urls:
            task = asyncio.create_task(self.crawl_page(url))
            self.all_tasks.add(task)
            tasks.append(task)

        if tasks:
            try:
                await asyncio.gather(*tasks, return_exceptions=True)
            finally:
                for task in tasks:
                    self.all_tasks.discard(task)

    async def crawl(self):
        await self.crawl_page(self.base_url)
        # Drop slots that were reserved but never filled (failed fetches).
        return {k: v for k, v in self.page_data.items() if v is not None}


async def crawl_site_async(base_url, max_concurrency=3, max_pages=10):
    async with AsyncCrawler(base_url, max_concurrency, max_pages) as crawler:
        return await crawler.crawl()

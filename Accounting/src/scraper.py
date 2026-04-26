"""
Playwright-based scraper for GAAP / accounting authoritative sources.

Output: data/raw/<source>/<slug>.json
Each file: {url, source, title, published, text, scraped_at}
"""
from __future__ import annotations

import asyncio
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Set
from urllib.parse import urljoin, urlparse

import trafilatura
from playwright.async_api import async_playwright, Browser, Page
from slugify import slugify
from tenacity import retry, stop_after_attempt, wait_exponential
from tqdm.asyncio import tqdm_asyncio

from sources import SOURCES, Source

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
RAW_DIR.mkdir(parents=True, exist_ok=True)

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/127.0 Safari/537.36 GAAP-Research-Bot"
)

CONCURRENCY = 4
NAV_TIMEOUT_MS = 45_000


def _allowed(href: str, source: Source) -> bool:
    if not href or not href.startswith(("http://", "https://")):
        return False
    low = href.lower()
    if any(b in low for b in source.must_not_contain):
        return False
    if source.must_contain and not any(m in low for m in source.must_contain):
        return False
    return True


async def _collect_links(page: Page, source: Source) -> List[str]:
    found: Set[str] = set()
    for seed in source.seed_urls:
        try:
            await page.goto(seed, timeout=NAV_TIMEOUT_MS, wait_until="domcontentloaded")
            await page.wait_for_timeout(1500)
        except Exception as e:
            print(f"[{source.name}] seed failed {seed}: {e}")
            continue

        hrefs = await page.eval_on_selector_all(
            "a[href]", "els => els.map(e => e.href)"
        )
        for h in hrefs:
            h = h.split("#")[0].strip()
            if _allowed(h, source) and h not in source.seed_urls:
                # heuristic: prefer URLs with reasonable depth (article-like)
                path = urlparse(h).path
                if len(path) > 8 and not path.endswith("/"):
                    found.add(h)
                elif re.search(r"/(news|press|release|article|standard|update|alert|topic)/", path, re.I):
                    found.add(h)
        if len(found) >= source.max_articles * 3:
            break
    return list(found)[: source.max_articles]


@retry(stop=stop_after_attempt(2), wait=wait_exponential(min=1, max=8))
async def _fetch_article(page: Page, url: str) -> dict | None:
    await page.goto(url, timeout=NAV_TIMEOUT_MS, wait_until="domcontentloaded")
    await page.wait_for_timeout(800)
    html = await page.content()
    extracted = trafilatura.extract(
        html,
        include_comments=False,
        include_tables=True,
        favor_precision=True,
        with_metadata=True,
        output_format="json",
    )
    if not extracted:
        return None
    meta = json.loads(extracted)
    text = (meta.get("text") or "").strip()
    if len(text) < 600:
        return None
    return {
        "url": url,
        "title": (meta.get("title") or "").strip(),
        "published": meta.get("date") or "",
        "author": meta.get("author") or "",
        "text": text,
        "scraped_at": datetime.now(timezone.utc).isoformat(),
    }


async def _scrape_source(browser: Browser, source: Source, sem: asyncio.Semaphore):
    out_dir = RAW_DIR / source.name
    out_dir.mkdir(parents=True, exist_ok=True)

    ctx = await browser.new_context(user_agent=USER_AGENT)
    page = await ctx.new_page()
    try:
        links = await _collect_links(page, source)
        print(f"[{source.name}] {len(links)} candidate URLs")
    finally:
        await page.close()

    async def _work(url: str):
        async with sem:
            slug = slugify(url, max_length=120) or "page"
            target = out_dir / f"{slug}.json"
            if target.exists():
                return
            p = await ctx.new_page()
            try:
                data = await _fetch_article(p, url)
                if data:
                    data["source"] = source.name
                    target.write_text(json.dumps(data, ensure_ascii=False, indent=2),
                                      encoding="utf-8")
            except Exception as e:
                print(f"[{source.name}] fail {url}: {e}")
            finally:
                await p.close()

    await tqdm_asyncio.gather(*[_work(u) for u in links], desc=source.name)
    await ctx.close()


async def main():
    sem = asyncio.Semaphore(CONCURRENCY)
    async with async_playwright() as pw:
        browser = await pw.chromium.launch(headless=True)
        try:
            for src in SOURCES:
                await _scrape_source(browser, src, sem)
        finally:
            await browser.close()
    print("Done. Raw articles in", RAW_DIR)


if __name__ == "__main__":
    asyncio.run(main())

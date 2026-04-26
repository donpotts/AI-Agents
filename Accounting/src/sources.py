"""
Curated list of authoritative GAAP / U.S. accounting standard-setting and
case-study sources. The scraper hits each site's "news / standards / press
release" landing page and follows recent links one level deep.
"""
from dataclasses import dataclass, field
from typing import List


@dataclass
class Source:
    name: str
    base_url: str
    seed_urls: List[str]
    # CSS selectors to extract article links from the seed pages
    link_selectors: List[str] = field(default_factory=lambda: ["a"])
    # Path fragments that must appear in a discovered link to follow it
    must_contain: List[str] = field(default_factory=list)
    # Path fragments that disqualify a link
    must_not_contain: List[str] = field(default_factory=lambda: [
        "mailto:", "twitter.com", "facebook.com", "linkedin.com",
        ".pdf", ".zip", "javascript:", "#",
    ])
    max_articles: int = 25


SOURCES: List[Source] = [
    Source(
        name="FASB",
        base_url="https://www.fasb.org",
        seed_urls=[
            "https://www.fasb.org/page/PageContent?pageId=/news-and-meetings/in-the-news.html",
            "https://www.fasb.org/page/PageContent?pageId=/standards/recently-issued-standards.html",
        ],
        must_contain=["fasb.org"],
    ),
    Source(
        name="GASB",
        base_url="https://www.gasb.org",
        seed_urls=[
            "https://www.gasb.org/page/PageContent?pageId=/news-and-meetings/in-the-news.html",
            "https://www.gasb.org/page/PageContent?pageId=/standards-guidance/pronouncements.html",
        ],
        must_contain=["gasb.org"],
    ),
    Source(
        name="AICPA",
        base_url="https://www.aicpa-cima.com",
        seed_urls=[
            "https://www.aicpa-cima.com/news",
            "https://www.aicpa-cima.com/topic/audit-assurance",
            "https://www.aicpa-cima.com/topic/financial-reporting",
        ],
        must_contain=["aicpa-cima.com"],
    ),
    Source(
        name="IFRS",
        base_url="https://www.ifrs.org",
        seed_urls=[
            "https://www.ifrs.org/news-and-events/news/",
            "https://www.ifrs.org/issued-standards/list-of-standards/",
        ],
        must_contain=["ifrs.org"],
    ),
    Source(
        name="SEC",
        base_url="https://www.sec.gov",
        seed_urls=[
            "https://www.sec.gov/news/pressreleases",
            "https://www.sec.gov/litigation/litreleases.shtml",
            "https://www.sec.gov/divisions/corpfin/cf-noaction.shtml",
        ],
        must_contain=["sec.gov"],
    ),
    Source(
        name="PCAOB",
        base_url="https://pcaobus.org",
        seed_urls=[
            "https://pcaobus.org/news-events/news-releases",
            "https://pcaobus.org/oversight/standards",
        ],
        must_contain=["pcaobus.org"],
    ),
    Source(
        name="JournalOfAccountancy",
        base_url="https://www.journalofaccountancy.com",
        seed_urls=[
            "https://www.journalofaccountancy.com/news.html",
            "https://www.journalofaccountancy.com/topics/financial-reporting.html",
            "https://www.journalofaccountancy.com/topics/audit.html",
        ],
        must_contain=["journalofaccountancy.com"],
    ),
    Source(
        name="CPAJournal",
        base_url="https://www.cpajournal.com",
        seed_urls=[
            "https://www.cpajournal.com/category/columns/accounting/",
            "https://www.cpajournal.com/category/columns/auditing/",
            "https://www.cpajournal.com/category/in-focus/",
        ],
        must_contain=["cpajournal.com"],
    ),
    Source(
        name="IRS",
        base_url="https://www.irs.gov",
        seed_urls=[
            "https://www.irs.gov/newsroom",
            "https://www.irs.gov/businesses/small-businesses-self-employed/recent-developments",
        ],
        must_contain=["irs.gov"],
    ),
]

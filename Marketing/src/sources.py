"""Curated Marketing sources for the scraper."""
from dataclasses import dataclass, field
from typing import List


@dataclass
class Source:
    name: str
    base_url: str
    seed_urls: List[str]
    link_selectors: List[str] = field(default_factory=lambda: ["a"])
    must_contain: List[str] = field(default_factory=list)
    must_not_contain: List[str] = field(default_factory=lambda: [
        "mailto:", "twitter.com", "facebook.com", "linkedin.com",
        ".pdf", ".zip", "javascript:", "#",
    ])
    max_articles: int = 80


SOURCES: List[Source] = [
    Source(
        name='HubSpotMarketing',
        base_url='https://blog.hubspot.com',
        seed_urls=[
            'https://blog.hubspot.com/marketing',
        ],
        must_contain=['blog.hubspot.com'],
    ),
    Source(
        name='ContentMarketingInstitute',
        base_url='https://contentmarketinginstitute.com',
        seed_urls=[
            'https://contentmarketinginstitute.com/articles/',
        ],
        must_contain=['contentmarketinginstitute.com'],
    ),
    Source(
        name='MarketingProfs',
        base_url='https://www.marketingprofs.com',
        seed_urls=[
            'https://www.marketingprofs.com/articles/',
        ],
        must_contain=['marketingprofs.com'],
    ),
    Source(
        name='Moz',
        base_url='https://moz.com',
        seed_urls=[
            'https://moz.com/blog',
        ],
        must_contain=['moz.com'],
    ),
    Source(
        name='SearchEngineJournal',
        base_url='https://www.searchenginejournal.com',
        seed_urls=[
            'https://www.searchenginejournal.com/category/news/',
            'https://www.searchenginejournal.com/category/seo/',
        ],
        must_contain=['searchenginejournal.com'],
    ),
]


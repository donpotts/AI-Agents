"""Curated Sales sources for the scraper."""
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
        name='HubSpotSales',
        base_url='https://blog.hubspot.com',
        seed_urls=[
            'https://blog.hubspot.com/sales',
        ],
        must_contain=['blog.hubspot.com'],
    ),
    Source(
        name='Salesforce',
        base_url='https://www.salesforce.com',
        seed_urls=[
            'https://www.salesforce.com/blog/category/sales/',
        ],
        must_contain=['salesforce.com'],
    ),
    Source(
        name='SalesHacker',
        base_url='https://www.saleshacker.com',
        seed_urls=[
            'https://www.saleshacker.com/category/sales-strategy/',
            'https://www.saleshacker.com/category/sales-management/',
        ],
        must_contain=['saleshacker.com'],
    ),
    Source(
        name='Close',
        base_url='https://www.close.com',
        seed_urls=[
            'https://www.close.com/blog',
        ],
        must_contain=['close.com'],
    ),
    Source(
        name='Gong',
        base_url='https://www.gong.io',
        seed_urls=[
            'https://www.gong.io/blog/',
        ],
        must_contain=['gong.io'],
    ),
]


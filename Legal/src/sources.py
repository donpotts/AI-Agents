"""Curated Legal sources for the scraper."""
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
        name='SCOTUSblog',
        base_url='https://www.scotusblog.com',
        seed_urls=[
            'https://www.scotusblog.com/category/merits-cases/',
            'https://www.scotusblog.com/category/featured/',
        ],
        must_contain=['scotusblog.com'],
    ),
    Source(
        name='ABAJournal',
        base_url='https://www.abajournal.com',
        seed_urls=[
            'https://www.abajournal.com/news',
        ],
        must_contain=['abajournal.com'],
    ),
    Source(
        name='JustiaNews',
        base_url='https://news.justia.com',
        seed_urls=[
            'https://news.justia.com/',
        ],
        must_contain=['justia.com'],
    ),
    Source(
        name='CornellLII',
        base_url='https://www.law.cornell.edu',
        seed_urls=[
            'https://www.law.cornell.edu/supct/cert/',
        ],
        must_contain=['law.cornell.edu'],
    ),
]


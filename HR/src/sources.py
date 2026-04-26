"""Curated HR sources for the scraper."""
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
        name='SHRM',
        base_url='https://www.shrm.org',
        seed_urls=[
            'https://www.shrm.org/topics-tools/news',
        ],
        must_contain=['shrm.org'],
    ),
    Source(
        name='HRDive',
        base_url='https://www.hrdive.com',
        seed_urls=[
            'https://www.hrdive.com/topic/talent/',
            'https://www.hrdive.com/topic/compliance/',
        ],
        must_contain=['hrdive.com'],
    ),
    Source(
        name='DOL',
        base_url='https://www.dol.gov',
        seed_urls=[
            'https://www.dol.gov/newsroom/releases',
        ],
        must_contain=['dol.gov'],
    ),
    Source(
        name='EEOC',
        base_url='https://www.eeoc.gov',
        seed_urls=[
            'https://www.eeoc.gov/newsroom',
        ],
        must_contain=['eeoc.gov'],
    ),
    Source(
        name='HRBartender',
        base_url='https://www.hrbartender.com',
        seed_urls=[
            'https://www.hrbartender.com/',
        ],
        must_contain=['hrbartender.com'],
    ),
]


"""Curated UI-UX-Designer sources for the scraper."""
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
        name='SmashingMagazine',
        base_url='https://www.smashingmagazine.com',
        seed_urls=[
            'https://www.smashingmagazine.com/articles/',
            'https://www.smashingmagazine.com/category/ux/',
        ],
        must_contain=['smashingmagazine.com'],
    ),
    Source(
        name='NielsenNormanGroup',
        base_url='https://www.nngroup.com',
        seed_urls=[
            'https://www.nngroup.com/articles/',
        ],
        must_contain=['nngroup.com'],
    ),
    Source(
        name='AListApart',
        base_url='https://alistapart.com',
        seed_urls=[
            'https://alistapart.com/articles/',
        ],
        must_contain=['alistapart.com'],
    ),
    Source(
        name='UXCollective',
        base_url='https://uxdesign.cc',
        seed_urls=[
            'https://uxdesign.cc/',
        ],
        must_contain=['uxdesign.cc'],
    ),
    Source(
        name='WebAIM',
        base_url='https://webaim.org',
        seed_urls=[
            'https://webaim.org/blog/',
            'https://webaim.org/articles/',
        ],
        must_contain=['webaim.org'],
    ),
    Source(
        name='MaterialDesign',
        base_url='https://m3.material.io',
        seed_urls=[
            'https://m3.material.io/blog',
        ],
        must_contain=['material.io'],
    ),
]


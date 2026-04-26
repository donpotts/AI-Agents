"""Curated CustomerSupport sources for the scraper."""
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
        name='Zendesk',
        base_url='https://www.zendesk.com',
        seed_urls=[
            'https://www.zendesk.com/blog/',
        ],
        must_contain=['zendesk.com'],
    ),
    Source(
        name='Intercom',
        base_url='https://www.intercom.com',
        seed_urls=[
            'https://www.intercom.com/blog/',
        ],
        must_contain=['intercom.com'],
    ),
    Source(
        name='HelpScout',
        base_url='https://www.helpscout.com',
        seed_urls=[
            'https://www.helpscout.com/blog/',
        ],
        must_contain=['helpscout.com'],
    ),
    Source(
        name='Freshworks',
        base_url='https://www.freshworks.com',
        seed_urls=[
            'https://www.freshworks.com/freshdesk/blog/',
        ],
        must_contain=['freshworks.com'],
    ),
    Source(
        name='HubSpotService',
        base_url='https://blog.hubspot.com',
        seed_urls=[
            'https://blog.hubspot.com/service',
        ],
        must_contain=['blog.hubspot.com'],
    ),
]


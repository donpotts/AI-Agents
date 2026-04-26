"""Curated CMS sources for the scraper."""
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
        name='WordPressNews',
        base_url='https://wordpress.org',
        seed_urls=[
            'https://wordpress.org/news/',
        ],
        must_contain=['wordpress.org'],
    ),
    Source(
        name='DrupalNews',
        base_url='https://www.drupal.org',
        seed_urls=[
            'https://www.drupal.org/about/news',
        ],
        must_contain=['drupal.org'],
    ),
    Source(
        name='Contentful',
        base_url='https://www.contentful.com',
        seed_urls=[
            'https://www.contentful.com/blog/',
        ],
        must_contain=['contentful.com'],
    ),
    Source(
        name='Strapi',
        base_url='https://strapi.io',
        seed_urls=[
            'https://strapi.io/blog',
        ],
        must_contain=['strapi.io'],
    ),
    Source(
        name='Sanity',
        base_url='https://www.sanity.io',
        seed_urls=[
            'https://www.sanity.io/blog',
        ],
        must_contain=['sanity.io'],
    ),
]


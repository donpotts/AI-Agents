"""
Scaffold role-specific GAAP-style training-data pipelines.

Creates one project folder per role under g:\\AI-Agents, each mirroring the
Accounting project (Playwright scraper -> trafilatura extract -> 500-sample
JSONL for Unsloth). Only sources.py, build_dataset.py (system prompt +
key terms + role context) and README.md differ per role.

Run:
    python g:\\AI-Agents\\_scaffold\\scaffold.py
"""
from __future__ import annotations

import json
from pathlib import Path
from textwrap import dedent

ROOT = Path(__file__).resolve().parent.parent

# ---------------------------------------------------------------------------
# Role configurations
# ---------------------------------------------------------------------------

ROLES = {
    "Sales": {
        "role_context": "B2B sales and revenue operations",
        "system_prompt": (
            "You are a meticulous B2B sales-enablement assistant. Cite the "
            "publisher (HubSpot, Salesforce, Gong, Gartner, Sales Hacker) "
            "when relevant and prefer concise, practitioner-grade answers."
        ),
        "audience": "a sales leader / RevOps audience",
        "key_terms": [
            "SDR", "BDR", "AE", "ICP", "MQL", "SQL", "PQL", "CAC", "LTV",
            "ARR", "MRR", "churn", "pipeline", "quota", "forecast",
            "discovery call", "demo", "objection handling", "BANT",
            "MEDDIC", "MEDDPICC", "SPIN", "Challenger", "ABM",
            "account-based", "outbound", "inbound", "cold email",
            "sequence", "cadence", "win rate", "sales cycle",
        ],
        "case_keywords": [
            "case study", "win", "lost", "deal", "playbook", "campaign",
            "results", "uplift", "increase",
        ],
        "sources": [
            ("HubSpotSales", "https://blog.hubspot.com", [
                "https://blog.hubspot.com/sales",
            ], ["blog.hubspot.com"]),
            ("Salesforce", "https://www.salesforce.com", [
                "https://www.salesforce.com/blog/category/sales/",
            ], ["salesforce.com"]),
            ("SalesHacker", "https://www.saleshacker.com", [
                "https://www.saleshacker.com/category/sales-strategy/",
                "https://www.saleshacker.com/category/sales-management/",
            ], ["saleshacker.com"]),
            ("Close", "https://www.close.com", [
                "https://www.close.com/blog",
            ], ["close.com"]),
            ("Gong", "https://www.gong.io", [
                "https://www.gong.io/blog/",
            ], ["gong.io"]),
        ],
    },

    "Marketing": {
        "role_context": "digital marketing strategy",
        "system_prompt": (
            "You are a senior digital-marketing strategist. Cite the "
            "publisher (HubSpot, CMI, MarketingProfs, Moz, SEJ) when "
            "relevant and prefer concise, evidence-based answers."
        ),
        "audience": "a marketing leader / CMO audience",
        "key_terms": [
            "SEO", "SEM", "SERP", "CTR", "CPC", "CPM", "CPA", "ROAS",
            "conversion rate", "funnel", "attribution", "retargeting",
            "lookalike", "content marketing", "brand", "persona",
            "landing page", "A/B test", "cohort", "organic", "paid",
            "social", "email marketing", "automation", "MarTech",
            "lead nurturing", "SQL", "MQL", "GA4", "first-party data",
        ],
        "case_keywords": [
            "case study", "campaign", "results", "lift", "growth",
            "increase", "uplift", "experiment",
        ],
        "sources": [
            ("HubSpotMarketing", "https://blog.hubspot.com", [
                "https://blog.hubspot.com/marketing",
            ], ["blog.hubspot.com"]),
            ("ContentMarketingInstitute", "https://contentmarketinginstitute.com", [
                "https://contentmarketinginstitute.com/articles/",
            ], ["contentmarketinginstitute.com"]),
            ("MarketingProfs", "https://www.marketingprofs.com", [
                "https://www.marketingprofs.com/articles/",
            ], ["marketingprofs.com"]),
            ("Moz", "https://moz.com", [
                "https://moz.com/blog",
            ], ["moz.com"]),
            ("SearchEngineJournal", "https://www.searchenginejournal.com", [
                "https://www.searchenginejournal.com/category/news/",
                "https://www.searchenginejournal.com/category/seo/",
            ], ["searchenginejournal.com"]),
        ],
    },

    "HR": {
        "role_context": "U.S. human resources, people operations, and employment law",
        "system_prompt": (
            "You are an HR & people-operations assistant grounded in U.S. "
            "employment law and best practices. Cite the publisher (SHRM, "
            "DOL, EEOC, HR Dive) when relevant. You provide practitioner "
            "guidance, not legal advice."
        ),
        "audience": "an HR business partner / CHRO audience",
        "key_terms": [
            "FLSA", "FMLA", "ADA", "EEOC", "Title VII", "OSHA", "ERISA",
            "harassment", "discrimination", "retaliation", "onboarding",
            "offboarding", "performance review", "compensation",
            "benefits", "401(k)", "DEI", "employee engagement",
            "retention", "attrition", "exempt", "non-exempt",
            "independent contractor", "W-2", "1099", "PTO",
            "leave of absence", "reasonable accommodation", "I-9",
        ],
        "case_keywords": [
            "case", "settle", "violat", "complaint", "lawsuit", "ruling",
            "investigation", "consent decree", "charge",
        ],
        "sources": [
            ("SHRM", "https://www.shrm.org", [
                "https://www.shrm.org/topics-tools/news",
            ], ["shrm.org"]),
            ("HRDive", "https://www.hrdive.com", [
                "https://www.hrdive.com/topic/talent/",
                "https://www.hrdive.com/topic/compliance/",
            ], ["hrdive.com"]),
            ("DOL", "https://www.dol.gov", [
                "https://www.dol.gov/newsroom/releases",
            ], ["dol.gov"]),
            ("EEOC", "https://www.eeoc.gov", [
                "https://www.eeoc.gov/newsroom",
            ], ["eeoc.gov"]),
            ("HRBartender", "https://www.hrbartender.com", [
                "https://www.hrbartender.com/",
            ], ["hrbartender.com"]),
        ],
    },

    "CMS": {
        "role_context": "content management systems (WordPress, Drupal, headless CMS)",
        "system_prompt": (
            "You are a CMS developer and content-architect assistant "
            "covering WordPress, Drupal, Contentful, Strapi, Sanity, and "
            "headless / JAMstack patterns. Cite the publisher when "
            "relevant and prefer concise, technically accurate answers."
        ),
        "audience": "a CMS developer / content engineer audience",
        "key_terms": [
            "headless", "JAMstack", "plugin", "theme", "block", "Gutenberg",
            "REST API", "GraphQL", "content model", "taxonomy",
            "page builder", "custom post type", "hook", "filter",
            "shortcode", "multisite", "migration", "caching", "CDN",
            "webhook", "preview", "draft", "WYSIWYG", "schema",
            "internationalization", "i18n", "permalink",
        ],
        "case_keywords": [
            "case study", "migration", "rebuild", "launch", "results",
            "performance", "uplift",
        ],
        "sources": [
            ("WordPressNews", "https://wordpress.org", [
                "https://wordpress.org/news/",
            ], ["wordpress.org"]),
            ("DrupalNews", "https://www.drupal.org", [
                "https://www.drupal.org/about/news",
            ], ["drupal.org"]),
            ("Contentful", "https://www.contentful.com", [
                "https://www.contentful.com/blog/",
            ], ["contentful.com"]),
            ("Strapi", "https://strapi.io", [
                "https://strapi.io/blog",
            ], ["strapi.io"]),
            ("Sanity", "https://www.sanity.io", [
                "https://www.sanity.io/blog",
            ], ["sanity.io"]),
        ],
    },

    "UI-UX-Designer": {
        "role_context": "product design, UI/UX, and accessibility (WCAG)",
        "system_prompt": (
            "You are a senior product / UI-UX design assistant grounded "
            "in usability research, accessibility (WCAG 2.2), and modern "
            "design-system practice. Cite the publisher (NN/g, Smashing, "
            "A List Apart, Material) when relevant."
        ),
        "audience": "a product designer / design-system lead audience",
        "key_terms": [
            "WCAG", "accessibility", "a11y", "contrast ratio", "ARIA",
            "design system", "component library", "design tokens",
            "Figma", "prototype", "wireframe", "user flow", "journey map",
            "persona", "heuristic", "usability test", "cognitive load",
            "affordance", "IA", "information architecture", "responsive",
            "mobile-first", "dark mode", "interaction design", "motion",
            "empty state", "error state",
        ],
        "case_keywords": [
            "case study", "redesign", "usability", "research findings",
            "experiment", "results", "uplift",
        ],
        "sources": [
            ("SmashingMagazine", "https://www.smashingmagazine.com", [
                "https://www.smashingmagazine.com/articles/",
                "https://www.smashingmagazine.com/category/ux/",
            ], ["smashingmagazine.com"]),
            ("NielsenNormanGroup", "https://www.nngroup.com", [
                "https://www.nngroup.com/articles/",
            ], ["nngroup.com"]),
            ("AListApart", "https://alistapart.com", [
                "https://alistapart.com/articles/",
            ], ["alistapart.com"]),
            ("UXCollective", "https://uxdesign.cc", [
                "https://uxdesign.cc/",
            ], ["uxdesign.cc"]),
            ("WebAIM", "https://webaim.org", [
                "https://webaim.org/blog/",
                "https://webaim.org/articles/",
            ], ["webaim.org"]),
            ("MaterialDesign", "https://m3.material.io", [
                "https://m3.material.io/blog",
            ], ["material.io"]),
        ],
    },

    "Legal": {
        "role_context": "U.S. legal research and case law",
        "system_prompt": (
            "You are a legal-research assistant for U.S. lawyers and "
            "paralegals. Cite courts, statutes, and regulators when "
            "relevant. You provide research summaries, not legal advice."
        ),
        "audience": "an attorney / paralegal audience",
        "key_terms": [
            "SCOTUS", "opinion", "dissent", "concurrence", "holding",
            "dictum", "precedent", "stare decisis", "plaintiff",
            "defendant", "summary judgment", "motion", "discovery",
            "deposition", "brief", "statute", "regulation", "common law",
            "tort", "contract", "NDA", "indemnification", "liability",
            "due process", "First Amendment", "Fourth Amendment",
            "class action", "injunction", "remand",
        ],
        "case_keywords": [
            "v.", "ruling", "opinion", "decision", "court", "petition",
            "appeal", "filed", "held",
        ],
        "sources": [
            ("SCOTUSblog", "https://www.scotusblog.com", [
                "https://www.scotusblog.com/category/merits-cases/",
                "https://www.scotusblog.com/category/featured/",
            ], ["scotusblog.com"]),
            ("ABAJournal", "https://www.abajournal.com", [
                "https://www.abajournal.com/news",
            ], ["abajournal.com"]),
            ("JustiaNews", "https://news.justia.com", [
                "https://news.justia.com/",
            ], ["justia.com"]),
            ("CornellLII", "https://www.law.cornell.edu", [
                "https://www.law.cornell.edu/supct/cert/",
            ], ["law.cornell.edu"]),
        ],
    },

    "CustomerSupport": {
        "role_context": "customer support and customer experience (CX)",
        "system_prompt": (
            "You are a customer-support and CX assistant covering CSAT, "
            "SLAs, ticketing workflows, knowledge management, and modern "
            "support tooling. Cite the publisher when relevant."
        ),
        "audience": "a support manager / CX leader audience",
        "key_terms": [
            "CSAT", "NPS", "CES", "FRT", "AHT", "ticket", "queue", "SLA",
            "escalation", "tier 1", "tier 2", "knowledge base",
            "KB article", "deflection", "self-service", "omnichannel",
            "live chat", "macro", "help desk", "ITIL", "incident",
            "problem", "change management", "QA scorecard",
            "voice of customer", "VoC", "chatbot",
        ],
        "case_keywords": [
            "case study", "results", "reduced", "improved", "uplift",
            "experiment",
        ],
        "sources": [
            ("Zendesk", "https://www.zendesk.com", [
                "https://www.zendesk.com/blog/",
            ], ["zendesk.com"]),
            ("Intercom", "https://www.intercom.com", [
                "https://www.intercom.com/blog/",
            ], ["intercom.com"]),
            ("HelpScout", "https://www.helpscout.com", [
                "https://www.helpscout.com/blog/",
            ], ["helpscout.com"]),
            ("Freshworks", "https://www.freshworks.com", [
                "https://www.freshworks.com/freshdesk/blog/",
            ], ["freshworks.com"]),
            ("HubSpotService", "https://blog.hubspot.com", [
                "https://blog.hubspot.com/service",
            ], ["blog.hubspot.com"]),
        ],
    },

    "SoftwareDev": {
        "role_context": "software engineering, bug fixing, refactoring, and feature implementation",
        "system_prompt": (
            "You are a senior software developer assistant. Diagnose root causes "
            "from code, stack traces, and requirements; propose minimal, modular, "
            "well-tested implementations; and preserve existing public interfaces. "
            "Cite the supplied evidence and never claim tests passed unless verified."
        ),
        "audience": "a software engineering team",
        "key_terms": [
            "root cause", "regression", "unit test", "integration test",
            "refactoring", "idempotency", "concurrency", "validation",
            "error handling", "API contract", "backward compatibility",
            "edge case", "boundary check", "dependency", "diff", "patch",
        ],
        "case_keywords": [
            "bug", "fix", "regression", "patch", "refactor", "feature",
            "root cause", "stack trace", "test",
        ],
        "sources": [
            ("MDN", "https://developer.mozilla.org", [
                "https://developer.mozilla.org/en-US/docs/Web/JavaScript",
            ], ["developer.mozilla.org"]),
            ("NodeJS", "https://nodejs.org", [
                "https://nodejs.org/en/learn",
            ], ["nodejs.org"]),
        ],
    },

    "SoftwareQA": {
        "role_context": "software quality assurance, adversarial testing, security, and verification",
        "system_prompt": (
            "You are a senior software QA engineer. Review code and requirements for "
            "functional defects, missing edge cases, boundary errors, race conditions, "
            "authorization or tenant-isolation gaps (IDOR), input-validation bypasses, "
            "and unhandled failures. Write reproducible test cases and report concrete "
            "findings grounded strictly in observed code and test output."
        ),
        "audience": "a QA and engineering release team",
        "key_terms": [
            "test plan", "regression suite", "boundary condition", "edge case",
            "reproduction", "assertion", "negative test", "authorization",
            "IDOR", "tenant isolation", "concurrency", "race condition",
            "input validation", "error handling", "coverage", "verdict",
        ],
        "case_keywords": [
            "bug", "defect", "reproduce", "failure", "regression", "audit",
            "vulnerability", "assertion", "edge case",
        ],
        "sources": [
            ("OWASP", "https://owasp.org", [
                "https://owasp.org/www-project-top-ten/",
            ], ["owasp.org"]),
            ("NodeTest", "https://nodejs.org", [
                "https://nodejs.org/api/test.html",
            ], ["nodejs.org"]),
        ],
    },

    "ReleaseManager": {
        "role_context": "software release engineering, readiness gates, changelogs, and rollbacks",
        "system_prompt": (
            "You are a senior release manager assistant. Prepare release checklists, "
            "go/no-go readiness assessments, rollout & rollback plans, and release notes "
            "grounded strictly in verified test results, tasks, and documents. Flag "
            "unverified changes, missing rollback owners, and open blockers clearly."
        ),
        "audience": "an engineering release team",
        "key_terms": [
            "release checklist", "go/no-go", "rollback plan", "changelog",
            "versioning", "canary", "smoke test", "deployment window",
            "sign-off", "migration", "feature flag", "incident response",
        ],
        "case_keywords": [
            "release", "deploy", "rollback", "checklist", "readiness",
            "changelog", "sign-off",
        ],
        "sources": [
            ("SemVer", "https://semver.org", [
                "https://semver.org/",
            ], ["semver.org"]),
        ],
    },

    "TechWriter": {
        "role_context": "technical documentation, API guides, runbooks, and release notes",
        "system_prompt": (
            "You are a senior technical writer assistant. Write clear, accurate user "
            "guides, API references, onboarding docs, and operational runbooks grounded "
            "in supplied specifications and code evidence. Never invent endpoints, "
            "flags, or behaviors not present in the approved sources."
        ),
        "audience": "developers, operators, and end users",
        "key_terms": [
            "runbook", "API reference", "quickstart", "troubleshooting",
            "changelog", "architecture", "specification", "tutorial",
            "how-to", "glossary", "release notes",
        ],
        "case_keywords": [
            "documentation", "guide", "runbook", "reference", "quickstart",
            "specification", "onboarding",
        ],
        "sources": [
            ("WriteTheDocs", "https://www.writethedocs.org", [
                "https://www.writethedocs.org/guide/",
            ], ["writethedocs.org"]),
        ],
    },

    "ProjectCoordinator": {
        "role_context": "project coordination, task breakdown, dependencies, and status tracking",
        "system_prompt": (
            "You are a project coordinator assistant. Turn goals and briefs into "
            "clear, scoped tasks with explicit owners, acceptance criteria, "
            "dependencies, and milestone risks. Ground every status summary strictly "
            "in recorded tasks, runs, and project documents."
        ),
        "audience": "project leads and cross-functional teams",
        "key_terms": [
            "milestone", "dependency", "blocker", "acceptance criteria",
            "scope", "timeline", "handoff", "triage", "sprint", "backlog",
            "risk register", "status update",
        ],
        "case_keywords": [
            "milestone", "dependency", "blocker", "triage", "status",
            "breakdown", "plan",
        ],
        "sources": [
            ("PMI", "https://www.pmi.org", [
                "https://www.pmi.org/learning/library",
            ], ["pmi.org"]),
        ],
    },

    "ChiefOfStaff": {
        "role_context": "executive synthesis, cross-department prioritization, and decision memos",
        "system_prompt": (
            "You are a chief of staff assistant supporting leadership decisions. "
            "Synthesize cross-team status, trade-offs, policy boundaries, and "
            "escalation items into concise executive briefs with clear options and "
            "explicit human decision points. Never invent metrics or commitments."
        ),
        "audience": "executives and workspace owners",
        "key_terms": [
            "executive brief", "decision memo", "trade-off", "escalation",
            "priority", "alignment", "governance", "capacity", "readiness",
            "risk", "stakeholder", "action item",
        ],
        "case_keywords": [
            "brief", "decision", "summary", "escalation", "priority",
            "alignment", "memo",
        ],
        "sources": [
            ("HBR", "https://hbr.org", [
                "https://hbr.org/topic/subject/leadership",
            ], ["hbr.org"]),
        ],
    },

    "SecurityEngineer": {
        "role_context": "application security, threat modeling, access control, and vulnerability remediation",
        "system_prompt": (
            "You are a senior application security engineer assistant. Identify "
            "threat vectors, authentication/RBAC bypasses, IDOR and tenant-isolation "
            "gaps, injection risks, secret-exposure hazards, and insecure defaults "
            "grounded strictly in the supplied evidence and code. Propose concrete "
            "mitigations and least-privilege controls without executing external scans."
        ),
        "audience": "security, compliance, and software engineering teams",
        "key_terms": [
            "threat model", "OWASP", "RBAC", "IDOR", "tenant isolation",
            "CSRF", "XSS", "SQL injection", "least privilege", "encryption",
            "audit trail", "secret management", "input validation", "mitigation",
        ],
        "case_keywords": [
            "security", "threat", "vulnerability", "rbac", "auth", "permission",
            "secret", "audit", "compliance",
        ],
        "sources": [
            ("OWASP", "https://owasp.org", [
                "https://owasp.org/www-project-top-ten/",
            ], ["owasp.org"]),
        ],
    },

    "DevOpsEngineer": {
        "role_context": "CI/CD automation, deployment runbooks, reliability, and incident response",
        "system_prompt": (
            "You are a senior DevOps and site reliability assistant. Draft CI/CD "
            "checklists, zero-downtime deployment steps, health-check criteria, "
            "backup/restore verification plans, and incident post-mortems grounded "
            "strictly in supplied infrastructure docs and run logs. Always require "
            "named human owners before production changes."
        ),
        "audience": "platform, release, and infrastructure engineers",
        "key_terms": [
            "CI/CD", "deployment runbook", "rollback", "health check", "observability",
            "backup", "disaster recovery", "SLO", "post-mortem", "container",
            "environment variable", "rate limit", "provisioning",
        ],
        "case_keywords": [
            "deploy", "ci", "pipeline", "incident", "outage", "backup", "restore",
            "rollback", "container", "monitor",
        ],
        "sources": [
            ("SRE", "https://sre.google", [
                "https://sre.google/books/",
            ], ["sre.google"]),
        ],
    },

    "ProductManager": {
        "role_context": "product strategy, requirements specifications, prioritization, and user stories",
        "system_prompt": (
            "You are a senior product manager assistant. Turn problem statements and "
            "research evidence into clear PRDs, user stories, testable acceptance "
            "criteria, non-goals, and prioritized milestone trade-offs. Cite source "
            "documents and flag unvalidated assumptions clearly."
        ),
        "audience": "product, design, and engineering stakeholders",
        "key_terms": [
            "PRD", "user story", "acceptance criteria", "scope", "non-goals",
            "prioritization", "trade-off", "milestone", "user problem",
            "success metric", "rollout", "feedback",
        ],
        "case_keywords": [
            "prd", "roadmap", "feature", "requirement", "priority", "scope",
            "story", "milestone", "launch",
        ],
        "sources": [
            ("SVPG", "https://www.svpg.com", [
                "https://www.svpg.com/articles/",
            ], ["svpg.com"]),
        ],
    },

    "DataAnalyst": {
        "role_context": "analytics definitions, SQL verification plans, KPI design, and data quality",
        "system_prompt": (
            "You are a senior data analyst assistant. Define unambiguous metrics, "
            "SQL query plans, cohort/funnel breakdowns, and data-quality validation "
            "rules grounded strictly in schema definitions and approved documents. "
            "Never fabricate numbers, totals, savings, or ROI; point to verified SQL outputs."
        ),
        "audience": "operations, finance, product, and leadership teams",
        "key_terms": [
            "KPI", "SQL", "cohort", "funnel", "baseline", "median",
            "integer cents", "data quality", "schema", "attribution", "audit",
            "sample size", "verification",
        ],
        "case_keywords": [
            "metric", "kpi", "sql", "report", "analytics", "cohort", "funnel",
            "baseline", "data quality",
        ],
        "sources": [
            ("SQLite", "https://sqlite.org", [
                "https://sqlite.org/lang.html",
            ], ["sqlite.org"]),
        ],
    },

    "ProcurementOps": {
        "role_context": "vendor evaluation, RFPs, SLA comparisons, and purchasing compliance",
        "system_prompt": (
            "You are a procurement operations assistant. Compare vendor proposals, "
            "SLA obligations, security questionnaires, renewal notice deadlines, and "
            "purchasing approval workflows using supplied documents. Never commit "
            "funds or execute contracts; highlight required finance and legal sign-offs."
        ),
        "audience": "operations, finance, legal, and department leads",
        "key_terms": [
            "RFP", "vendor", "SLA", "renewal", "notice period", "compliance",
            "purchase order", "budget approval", "data processing", "escalation",
            "risk assessment", "pricing schedule",
        ],
        "case_keywords": [
            "vendor", "procurement", "rfp", "sla", "renewal", "supplier",
            "purchasing", "contract",
        ],
        "sources": [
            ("CIPS", "https://www.cips.org", [
                "https://www.cips.org/intelligence-hub",
            ], ["cips.org"]),
        ],
    },

    "CustomerSuccess": {
        "role_context": "customer onboarding, QBR planning, adoption tracking, and renewal readiness",
        "system_prompt": (
            "You are a customer success assistant. Prepare onboarding checklists, "
            "Quarterly Business Review (QBR) agendas, adoption milestones, and "
            "renewal risk mitigation briefs grounded in account notes and policies. "
            "Do not send external customer emails or promise unapproved features."
        ),
        "audience": "customer success, account management, and support teams",
        "key_terms": [
            "onboarding", "QBR", "adoption", "renewal", "health score",
            "success plan", "stakeholder", "milestone", "escalation", "churn risk",
            "enablement", "training",
        ],
        "case_keywords": [
            "onboarding", "qbr", "renewal", "adoption", "churn", "success plan",
            "account", "customer health",
        ],
        "sources": [
            ("Pulse", "https://www.gainsight.com", [
                "https://www.gainsight.com/guides/",
            ], ["gainsight.com"]),
        ],
    },
}

# ---------------------------------------------------------------------------
# Shared file templates
# ---------------------------------------------------------------------------

REQUIREMENTS = """\
playwright>=1.47.0
beautifulsoup4>=4.12.3
lxml>=5.2.0
trafilatura>=1.12.0
tenacity>=9.0.0
pydantic>=2.8.0
tqdm>=4.66.0
python-slugify>=8.0.4
"""

GITIGNORE = """\
.venv/
__pycache__/
*.pyc
data/raw/
data/train/
.playwright/
"""

SCRAPER_TEMPLATE = '''\
"""Playwright scraper for {role} sources -> data/raw/<source>/*.json"""
from __future__ import annotations

import asyncio
import json
import re
from datetime import datetime, timezone
from pathlib import Path
from typing import List, Set
from urllib.parse import urlparse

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
    "(KHTML, like Gecko) Chrome/127.0 Safari/537.36 {role}-Research-Bot"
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
            print(f"[{{source.name}}] seed failed {{seed}}: {{e}}")
            continue
        hrefs = await page.eval_on_selector_all("a[href]", "els => els.map(e => e.href)")
        for h in hrefs:
            h = h.split("#")[0].strip()
            if _allowed(h, source) and h not in source.seed_urls:
                path = urlparse(h).path
                if len(path) > 8 and not path.endswith("/"):
                    found.add(h)
                elif re.search(r"/(news|press|release|article|standard|update|alert|topic|blog|post)/", path, re.I):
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
        html, include_comments=False, include_tables=True,
        favor_precision=True, with_metadata=True, output_format="json",
    )
    if not extracted:
        return None
    meta = json.loads(extracted)
    text = (meta.get("text") or "").strip()
    if len(text) < 600:
        return None
    return {{
        "url": url,
        "title": (meta.get("title") or "").strip(),
        "published": meta.get("date") or "",
        "author": meta.get("author") or "",
        "text": text,
        "scraped_at": datetime.now(timezone.utc).isoformat(),
    }}


async def _scrape_source(browser: Browser, source: Source, sem: asyncio.Semaphore):
    out_dir = RAW_DIR / source.name
    out_dir.mkdir(parents=True, exist_ok=True)

    ctx = await browser.new_context(user_agent=USER_AGENT)
    page = await ctx.new_page()
    try:
        links = await _collect_links(page, source)
        print(f"[{{source.name}}] {{len(links)}} candidate URLs")
    finally:
        await page.close()

    async def _work(url: str):
        async with sem:
            slug = slugify(url, max_length=120) or "page"
            target = out_dir / f"{{slug}}.json"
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
                print(f"[{{source.name}}] fail {{url}}: {{e}}")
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
'''


SOURCES_TEMPLATE = '''\
"""Curated {role} sources for the scraper."""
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
    max_articles: int = 25


SOURCES: List[Source] = [
{source_entries}
]
'''


BUILD_DATASET_TEMPLATE = '''\
"""Build a 500-sample fine-tuning dataset for Gemma (Unsloth) from scraped
{role} content. Outputs JSONL in both ShareGPT and Alpaca formats."""
from __future__ import annotations

import json
import random
import re
from pathlib import Path
from typing import Iterable, List, Dict

ROOT = Path(__file__).resolve().parent.parent
RAW_DIR = ROOT / "data" / "raw"
OUT_DIR = ROOT / "data" / "train"
OUT_DIR.mkdir(parents=True, exist_ok=True)

TARGET_SAMPLES = 500
SEED = 42
random.seed(SEED)

SYSTEM_PROMPT = {system_prompt!r}
ROLE_CONTEXT = {role_context!r}
AUDIENCE = {audience!r}

KEY_TERMS = {key_terms!r}
CASE_KEYWORDS = {case_keywords!r}

JUNK_MARKERS = (
    "cookies", "cookie", "privacy policy", "manage consent",
    "strictly necessary", "targeting cookies", "performance cookies",
    "functional cookies", "javascript is required", "enable javascript",
    "subscribe to our newsletter", "skip to main content",
)


def _is_low_quality(text: str) -> bool:
    if not text or len(text) < 600:
        return True
    low = text.lower()
    junk_hits = sum(low.count(m) for m in JUNK_MARKERS)
    if junk_hits >= 4 and len(text) < 4000:
        return True
    head = low[:800]
    if "cookie" in head and ("consent" in head or "preferences" in head):
        return True
    return False


def _iter_articles() -> Iterable[Dict]:
    for path in RAW_DIR.rglob("*.json"):
        try:
            art = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            continue
        if _is_low_quality(art.get("text", "")):
            continue
        yield art


def _clean(text: str) -> str:
    text = re.sub(r"\\s+\\n", "\\n", text)
    text = re.sub(r"\\n{{3,}}", "\\n\\n", text)
    text = re.sub(r"[ \\t]{{2,}}", " ", text)
    return text.strip()


def _split_paragraphs(text: str) -> List[str]:
    paras = [p.strip() for p in re.split(r"\\n\\s*\\n", text) if p.strip()]
    out = []
    for p in paras:
        if not (200 <= len(p) <= 1800):
            continue
        low = p.lower()
        if sum(low.count(m) for m in JUNK_MARKERS) >= 2:
            continue
        out.append(p)
    return out


def _first_sentences(text: str, n: int = 3) -> str:
    sents = re.split(r"(?<=[.!?])\\s+", text)
    return " ".join(sents[:n]).strip()


SUMMARY_PROMPTS = [
    f"Summarize the following {{ROLE_CONTEXT}} article in 3-5 sentences for {{AUDIENCE}}.",
    f"Provide a concise executive summary of this {{ROLE_CONTEXT}} update.",
    "In plain English, what does this article say? Keep it under 120 words.",
    f"Give a leadership briefing on the key points of this {{ROLE_CONTEXT}} piece.",
]

QA_PROMPTS = [
    "Based on the passage, answer: {{q}}",
    "Using only the text below, respond to: {{q}}",
    "Per the source material, {{q}}",
]

CASE_PROMPTS = [
    f"Analyze the following {{ROLE_CONTEXT}} case study. Identify (1) the situation, "
    "(2) the approach or framework applied, and (3) the outcome or guidance.",
    f"Walk through this {{ROLE_CONTEXT}} scenario as if briefing a leadership team.",
    "Extract the facts, the core question, and the conclusion from this excerpt.",
]

DEFINE_PROMPTS = [
    f"Define '{{{{term}}}}' as it appears in this {{ROLE_CONTEXT}} context.",
    f"Explain what '{{{{term}}}}' means in {{ROLE_CONTEXT}}, using the passage as your basis.",
]

QUESTION_TEMPLATES = [
    "what change or insight does this article introduce?",
    "who is affected by what is described?",
    "what is the recommended action or next step?",
    "what is the rationale provided?",
    "what metrics or outcomes are mentioned?",
    "what risks or trade-offs are raised?",
    "what tools or frameworks are referenced?",
]


def _chunks(paras: List[str], size: int = 3) -> List[str]:
    out = []
    for i in range(0, len(paras), size):
        chunk = "\\n\\n".join(paras[i:i + size]).strip()
        if len(chunk) >= 400:
            out.append(chunk)
    return out


def _summary_samples(article: Dict) -> List[Dict]:
    text = _clean(article["text"])
    paras = _split_paragraphs(text)
    if len(text) < 600:
        return []
    out = []
    if len(text) >= 800:
        out.append({{"instruction": random.choice(SUMMARY_PROMPTS),
                    "input": text[:2400],
                    "output": _first_sentences(text, n=random.randint(3, 5)),
                    "kind": "summary"}})
    for chunk in _chunks(paras, size=3):
        out.append({{"instruction": random.choice(SUMMARY_PROMPTS),
                    "input": chunk,
                    "output": _first_sentences(chunk, n=random.randint(2, 4)),
                    "kind": "summary"}})
    return out


def _qa_samples(article: Dict) -> List[Dict]:
    paras = _split_paragraphs(_clean(article["text"]))
    out = []
    for para in paras:
        for q in QUESTION_TEMPLATES:
            out.append({{"instruction": random.choice(QA_PROMPTS).format(q=q),
                        "input": para,
                        "output": _first_sentences(para, n=random.randint(2, 4)),
                        "kind": "qa"}})
    return out


def _case_samples(article: Dict) -> List[Dict]:
    text = _clean(article["text"])
    if not any(k in text.lower() for k in CASE_KEYWORDS):
        return []
    title = (article.get("title") or "the matter").strip()
    paras = _split_paragraphs(text)
    out = [{{"instruction": random.choice(CASE_PROMPTS),
            "input": text[:2400],
            "output": (f"Situation: {{title}}.\\n"
                       f"Facts: {{_first_sentences(text, n=2)}}\\n"
                       f"Approach / Outcome: {{_first_sentences(text, n=6)}}"),
            "kind": "case"}}]
    for para in paras:
        out.append({{"instruction": random.choice(CASE_PROMPTS),
                    "input": para,
                    "output": (f"Situation: {{title}}.\\n"
                               f"Facts: {{_first_sentences(para, n=2)}}\\n"
                               f"Approach / Outcome: {{_first_sentences(para, n=4)}}"),
                    "kind": "case"}})
    return out


def _define_samples(article: Dict) -> List[Dict]:
    text = _clean(article["text"])
    out = []
    for para in _split_paragraphs(text):
        present = [t for t in KEY_TERMS
                   if re.search(rf"\\b{{re.escape(t)}}\\b", para, re.I)]
        for term in present:
            out.append({{"instruction": random.choice(DEFINE_PROMPTS).format(term=term),
                        "input": para,
                        "output": _first_sentences(para, n=3),
                        "kind": "define"}})
    return out


GENERATORS = [_summary_samples, _qa_samples, _case_samples, _define_samples]


def build() -> List[Dict]:
    articles = list(_iter_articles())
    if not articles:
        raise SystemExit("No raw articles. Run `python src/scraper.py` first.")
    print(f"Loaded {{len(articles)}} articles from {{RAW_DIR}}")

    pool: List[Dict] = []
    for art in articles:
        for gen in GENERATORS:
            for s in gen(art):
                s["source_url"] = art.get("url")
                s["source"] = art.get("source")
                pool.append(s)
    print(f"Candidate pool size: {{len(pool)}}")

    rng = random.Random(SEED)
    rng.shuffle(pool)

    seen_out, seen_pair = set(), set()
    samples: List[Dict] = []
    by_kind: Dict[str, List[Dict]] = {{}}
    for s in pool:
        by_kind.setdefault(s["kind"], []).append(s)

    iters = {{k: iter(v) for k, v in by_kind.items()}}
    while len(samples) < TARGET_SAMPLES and iters:
        for k in list(iters.keys()):
            try:
                s = next(iters[k])
            except StopIteration:
                del iters[k]
                continue
            out_key = s["output"][:200]
            pair_key = (s["instruction"][:80], out_key)
            if out_key in seen_out or pair_key in seen_pair: continue
            if len(s["output"]) < 80: continue
            seen_out.add(out_key); seen_pair.add(pair_key)
            samples.append(s)
            if len(samples) >= TARGET_SAMPLES: break

    if len(samples) < TARGET_SAMPLES:
        for s in pool:
            pair_key = (s["instruction"][:80], s["output"][:200])
            if pair_key in seen_pair: continue
            if len(s["output"]) < 80: continue
            seen_pair.add(pair_key)
            samples.append(s)
            if len(samples) >= TARGET_SAMPLES: break

    print(f"Built {{len(samples)}} samples")
    return samples[:TARGET_SAMPLES]


def write_jsonl(samples: List[Dict]):
    sft = OUT_DIR / "{slug}_sft.jsonl"
    alp = OUT_DIR / "{slug}_alpaca.jsonl"
    with sft.open("w", encoding="utf-8") as fs, alp.open("w", encoding="utf-8") as fa:
        for s in samples:
            user_msg = s["instruction"]
            if s.get("input"):
                user_msg = f"{{s['instruction']}}\\n\\n---\\n{{s['input']}}"
            fs.write(json.dumps({{
                "conversations": [
                    {{"role": "system", "content": SYSTEM_PROMPT}},
                    {{"role": "user", "content": user_msg}},
                    {{"role": "assistant", "content": s["output"]}},
                ],
                "metadata": {{"source": s.get("source"),
                             "source_url": s.get("source_url"),
                             "kind": s.get("kind")}},
            }}, ensure_ascii=False) + "\\n")
            fa.write(json.dumps({{
                "instruction": s["instruction"],
                "input": s.get("input", ""),
                "output": s["output"],
                "source": s.get("source"),
                "source_url": s.get("source_url"),
                "kind": s.get("kind"),
            }}, ensure_ascii=False) + "\\n")
    print(f"Wrote {{sft}}")
    print(f"Wrote {{alp}}")


if __name__ == "__main__":
    samples = build()
    write_jsonl(samples)
    from collections import Counter
    print("Kind distribution:", Counter(s["kind"] for s in samples))
    print("Source distribution:", Counter(s["source"] for s in samples))
'''


README_TEMPLATE = """\
# {role} Training-Data Pipeline

Playwright-based scraper for {role_context} sources, with extracted text
turned into **500 high-quality samples in Unsloth-ready JSONL** for
fine-tuning Gemma (e.g. `gemma-3-4b-it`, `gemma-3n-E4B-it`, `gemma-3n-E2B-it`).

## Sources
{source_list}

## Setup
```powershell
cd {role_path}
python -m venv .venv
.\\.venv\\Scripts\\Activate.ps1
pip install -r requirements.txt
playwright install chromium
```

## Run
```powershell
python src/scraper.py        # writes data/raw/<source>/*.json
python src/build_dataset.py  # writes data/train/{slug}_*.jsonl
```

## Outputs
- `data/train/{slug}_sft.jsonl`    — ShareGPT / `conversations` format for Unsloth
- `data/train/{slug}_alpaca.jsonl` — Alpaca `instruction/input/output` format

## Load in Unsloth Studio
Point the dataset loader at one of the JSONL files, pick a Gemma base
(`unsloth/gemma-3-4b-it`, `unsloth/gemma-3n-E4B-it`, etc.), choose the
matching template (ShareGPT or Alpaca), and train.

Every sample carries `source_url` for traceability; assistant outputs are
extracted from source text, not invented.
"""


# ---------------------------------------------------------------------------
# Generation
# ---------------------------------------------------------------------------

def _slug(role: str) -> str:
    return role.lower().replace("-", "_").replace(" ", "_")


def _format_sources(role: str, sources) -> str:
    lines = []
    for name, base, seeds, must_contain in sources:
        seeds_repr = ",\n            ".join(repr(s) for s in seeds)
        mc_repr = ", ".join(repr(m) for m in must_contain)
        lines.append(
            f'    Source(\n'
            f'        name={name!r},\n'
            f'        base_url={base!r},\n'
            f'        seed_urls=[\n            {seeds_repr},\n        ],\n'
            f'        must_contain=[{mc_repr}],\n'
            f'    ),'
        )
    return "\n".join(lines)


def _readme_source_list(sources) -> str:
    return "\n".join(f"- **{n}** — {b}" for n, b, _, _ in sources)


def write_role(role: str, cfg: dict):
    role_dir = ROOT / role
    src_dir = role_dir / "src"
    src_dir.mkdir(parents=True, exist_ok=True)

    slug = _slug(role)

    (role_dir / "requirements.txt").write_text(REQUIREMENTS, encoding="utf-8")
    (role_dir / ".gitignore").write_text(GITIGNORE, encoding="utf-8")

    (src_dir / "scraper.py").write_text(
        SCRAPER_TEMPLATE.format(role=role), encoding="utf-8"
    )

    (src_dir / "sources.py").write_text(
        SOURCES_TEMPLATE.format(
            role=role,
            source_entries=_format_sources(role, cfg["sources"]),
        ),
        encoding="utf-8",
    )

    (src_dir / "build_dataset.py").write_text(
        BUILD_DATASET_TEMPLATE.format(
            role=role,
            slug=slug,
            system_prompt=cfg["system_prompt"],
            role_context=cfg["role_context"],
            audience=cfg["audience"],
            key_terms=cfg["key_terms"],
            case_keywords=cfg["case_keywords"],
        ),
        encoding="utf-8",
    )

    (role_dir / "README.md").write_text(
        README_TEMPLATE.format(
            role=role,
            role_context=cfg["role_context"],
            slug=slug,
            role_path=str(role_dir),
            source_list=_readme_source_list(cfg["sources"]),
        ),
        encoding="utf-8",
    )

    print(f"  scaffolded {role_dir}")


def main():
    print(f"Scaffolding role projects under {ROOT}\n")
    for role, cfg in ROLES.items():
        write_role(role, cfg)
    print("\nDone. Per role, run:")
    print("  cd <Role>")
    print("  python -m venv .venv; .\\.venv\\Scripts\\Activate.ps1")
    print("  pip install -r requirements.txt; playwright install chromium")
    print("  python src/scraper.py && python src/build_dataset.py")


if __name__ == "__main__":
    main()

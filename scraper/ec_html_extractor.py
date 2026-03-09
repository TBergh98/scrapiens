"""EC Europa local HTML extractor.

Parses GrantSpider2-like HTML pages exported from the EC opportunities portal UI.
The parser is designed to be robust against noisy markup and plain <p> sections.
"""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional

from bs4 import BeautifulSoup
from bs4.element import Tag
from dateutil import parser as date_parser


_META_PATTERNS = {
    'ec_id': re.compile(r'ID\s*:\s*(.+?)(?=\s*-\s*Min\.\s*budget\s*:|$)', re.IGNORECASE),
    'ec_min_budget': re.compile(r'Min\.\s*budget\s*:\s*(.+?)(?=\s*-\s*Max\.\s*budget\s*:|$)', re.IGNORECASE),
    'ec_max_budget': re.compile(r'Max\.\s*budget\s*:\s*(.+?)(?=\s*-\s*Application\s+deadline\s*:|$)', re.IGNORECASE),
    'ec_application_deadline_raw': re.compile(r'Application\s+deadline\s*:\s*(.+?)(?=\s*-\s*Application\s+type\s*:|$)', re.IGNORECASE),
    'ec_application_type': re.compile(r'Application\s+type\s*:\s*(.+?)\s*$', re.IGNORECASE),
}

_SECTION_PATTERNS = {
    'ec_introduction': re.compile(r'^\s*-?\s*Introduction\s*:\s*(.*)$', re.IGNORECASE),
    'ec_objectives': re.compile(r'^\s*-?\s*Objectives\s*:\s*(.*)$', re.IGNORECASE),
    'ec_eligibility': re.compile(r'^\s*-?\s*Eligibility\s*:\s*(.*)$', re.IGNORECASE),
    'ec_application': re.compile(r'^\s*-?\s*Application\s*:\s*(.*)$', re.IGNORECASE),
}


def _clean_text(value: Optional[str]) -> Optional[str]:
    if not value:
        return None
    compact = re.sub(r'\s+', ' ', value).strip()
    return compact or None


def _parse_deadline(deadline_raw: Optional[str]) -> Optional[str]:
    if not deadline_raw:
        return None
    try:
        parsed = date_parser.parse(deadline_raw, dayfirst=True)
        return parsed.strftime('%Y-%m-%d')
    except Exception:
        return None


def _normalize_budget(raw_budget: Optional[str]) -> Optional[str]:
    if not raw_budget:
        return None
    value = raw_budget.strip()
    if value.lower() in {'na', 'n/a', '-', ''}:
        return None
    return value


def _extract_meta_fields(meta_text: str) -> Dict[str, Optional[str]]:
    result: Dict[str, Optional[str]] = {
        'ec_id': None,
        'ec_min_budget': None,
        'ec_max_budget': None,
        'ec_application_deadline_raw': None,
        'ec_application_type': None,
    }

    for field_name, pattern in _META_PATTERNS.items():
        match = pattern.search(meta_text)
        if match:
            result[field_name] = _clean_text(match.group(1))

    return result


def _build_abstract(fields: Dict[str, Optional[str]]) -> Optional[str]:
    ordered = [
        ('Introduction', fields.get('ec_introduction')),
        ('Objectives', fields.get('ec_objectives')),
        ('Eligibility', fields.get('ec_eligibility')),
        ('Application', fields.get('ec_application')),
    ]
    chunks = [f"{label}: {text}" for label, text in ordered if text]
    return ' '.join(chunks) if chunks else None


def parse_ec_grants_html(html_file: Path) -> List[Dict[str, Any]]:
    """Parse EC grants from a local HTML file and return extracted grants list."""
    html_file = Path(html_file)
    if not html_file.exists():
        raise FileNotFoundError(f"HTML file not found: {html_file}")

    content = html_file.read_text(encoding='utf-8', errors='ignore')
    soup = BeautifulSoup(content, 'html.parser')

    grant_entries: List[Dict[str, Any]] = []

    for details_node in soup.find_all('details'):
        if not isinstance(details_node, Tag):
            continue

        summary = details_node.find('summary')
        if not isinstance(summary, Tag):
            continue

        meta_line = None
        title = None

        for paragraph in summary.find_all('p'):
            if not isinstance(paragraph, Tag):
                continue
            text = _clean_text(paragraph.get_text(' ', strip=True))
            if not text:
                continue
            if text.lower().startswith('id:'):
                meta_line = text
            elif title is None:
                title = text

        if not meta_line:
            continue

        meta_fields = _extract_meta_fields(meta_line)
        ec_id = meta_fields.get('ec_id')
        if not ec_id:
            continue

        section_fields: Dict[str, Optional[str]] = {
            'ec_introduction': None,
            'ec_objectives': None,
            'ec_eligibility': None,
            'ec_application': None,
        }
        source_url: Optional[str] = None
        topics_text: Optional[str] = None

        current_section: Optional[str] = None

        for paragraph in details_node.find_all('p'):
            if not isinstance(paragraph, Tag):
                continue
            text = _clean_text(paragraph.get_text(' ', strip=True))
            if not text:
                continue

            if text.lower() == 'select this grant':
                continue

            section_matched = False
            for field_name, pattern in _SECTION_PATTERNS.items():
                section_match = pattern.match(text)
                if section_match:
                    section_fields[field_name] = _clean_text(section_match.group(1))
                    current_section = field_name
                    section_matched = True
                    break

            if section_matched:
                continue

            source_match = re.match(r'^\s*Source\s*:\s*(.*)$', text, re.IGNORECASE)
            if source_match:
                source_anchor = paragraph.find('a', href=True)
                if isinstance(source_anchor, Tag):
                    href_attr = source_anchor.attrs.get('href')
                    href_value = href_attr if isinstance(href_attr, str) else None
                    source_url = _clean_text(href_value) or _clean_text(source_match.group(1))
                else:
                    source_url = _clean_text(source_match.group(1))
                current_section = None
                continue

            topics_match = re.match(r'^\s*Topics\s*:\s*(.*)$', text, re.IGNORECASE)
            if topics_match:
                topics_text = _clean_text(topics_match.group(1))
                current_section = None
                continue

            if current_section in section_fields:
                existing = section_fields.get(current_section)
                section_fields[current_section] = _clean_text(f"{existing} {text}" if existing else text)

        deadline_raw = meta_fields.get('ec_application_deadline_raw')
        parsed_deadline = _parse_deadline(deadline_raw)
        min_budget = _normalize_budget(meta_fields.get('ec_min_budget'))
        max_budget = _normalize_budget(meta_fields.get('ec_max_budget'))

        topics_list = [item.strip() for item in (topics_text or '').split(',') if item.strip()]
        abstract = _build_abstract(section_fields)

        grant = {
            'url': source_url,
            'title': title,
            'organization': 'European Commission',
            'deadline': parsed_deadline,
            'funding_amount': max_budget or min_budget,
            'abstract': abstract,
            'extraction_date': datetime.now().isoformat(),
            'extraction_success': True,
            'source_type': 'ec_europa_html',
            'ec_id': ec_id,
            'ec_min_budget': min_budget,
            'ec_max_budget': max_budget,
            'ec_application_deadline_raw': deadline_raw,
            'ec_application_type': meta_fields.get('ec_application_type'),
            'ec_introduction': section_fields.get('ec_introduction'),
            'ec_objectives': section_fields.get('ec_objectives'),
            'ec_eligibility': section_fields.get('ec_eligibility'),
            'ec_application': section_fields.get('ec_application'),
            'ec_source': source_url,
            'ec_topics': topics_list,
            'ec_topics_text': topics_text,
        }

        if not grant['url'] and ec_id:
            grant['url'] = f"https://ec.europa.eu/info/funding-tenders/opportunities/portal/screen/opportunities/topic-details/{ec_id}"
            grant['ec_source'] = grant['url']

        grant_entries.append(grant)

    deduped: List[Dict[str, Any]] = []
    seen_keys = set()
    for grant in grant_entries:
        key = grant.get('url') or grant.get('ec_id')
        if not key or key in seen_keys:
            continue
        seen_keys.add(key)
        deduped.append(grant)

    return deduped

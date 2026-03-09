import importlib.util
from pathlib import Path


def _load_parse_function():
    parser_file = Path(__file__).resolve().parent.parent / 'scraper' / 'ec_html_extractor.py'
    spec = importlib.util.spec_from_file_location('ec_html_extractor', parser_file)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.parse_ec_grants_html


parse_ec_grants_html = _load_parse_function()


def test_parse_ec_grants_html_extracts_expected_fields():
    html_file = Path(__file__).resolve().parent.parent / 'input' / 'GrantSpider2.html'

    grants = parse_ec_grants_html(html_file)

    assert grants, 'Expected at least one grant extracted from HTML'

    first = grants[0]
    required_keys = {
        'url',
        'title',
        'deadline',
        'abstract',
        'extraction_success',
        'source_type',
        'ec_id',
        'ec_min_budget',
        'ec_max_budget',
        'ec_application_type',
        'ec_introduction',
        'ec_objectives',
        'ec_eligibility',
        'ec_application',
        'ec_source',
        'ec_topics',
        'ec_topics_text',
    }

    missing = required_keys.difference(first.keys())
    assert not missing, f'Missing expected EC fields: {missing}'

    assert first['source_type'] == 'ec_europa_html'
    assert first['ec_id']
    assert first['url'] and 'ec.europa.eu' in first['url']
    assert isinstance(first['ec_topics'], list)


def test_parse_ec_grants_html_deduplicates_by_url_or_id():
    html_file = Path(__file__).resolve().parent.parent / 'input' / 'GrantSpider2.html'

    grants = parse_ec_grants_html(html_file)

    keys = [grant.get('url') or grant.get('ec_id') for grant in grants]
    assert len(keys) == len(set(keys)), 'Expected parser to deduplicate grants by URL/ID'

import json
from datetime import date, timedelta
from pathlib import Path

from processors.grant_email_matcher import GrantEmailMatcher
from processors.mailer import DigestBuilder


def test_deadline_today_is_expired():
    matcher = GrantEmailMatcher()
    assert matcher._is_deadline_expired(date.today().isoformat())
    assert not matcher._is_deadline_expired((date.today() + timedelta(days=1)).isoformat())


def test_recipient_without_matches_gets_notice_and_fake_links_are_hidden(tmp_path: Path):
    source = tmp_path / 'matches.json'
    source.write_text(json.dumps({
        'filter_stats': {'per_recipient_stats': {'hit@x.it': {}, 'none@x.it': {}}},
        'results': [{'url': 'grantspider:CALL-1', 'title': 'Call',
                     'matched_emails': [{'email': 'hit@x.it', 'matched_keywords': ['ai']}]}],
    }), encoding='utf-8')
    templates = Path(__file__).parent.parent / 'templates'

    output = DigestBuilder(template_dir=templates).build_digests(source, tmp_path / 'digests.json')
    digests = {d['email']: d for d in output['digests']}

    assert digests['none@x.it']['total_grants'] == 0
    assert 'non sono stati trovati nuovi bandi' in digests['none@x.it']['html_body']
    assert 'non sono stati trovati nuovi bandi' in digests['none@x.it']['text_body']
    assert 'Link: non disponibile' in digests['hit@x.it']['html_body']
    assert 'href="grantspider:' not in digests['hit@x.it']['html_body']
    assert 'grantspider:' not in digests['hit@x.it']['text_body']
    assert digests['hit@x.it']['grants'][0]['url'] == 'grantspider:CALL-1'  # dedup key preserved


def test_normalize_grantspider_records_deduplicates_and_parses_deadline():
    grants = [
        {
            'titolo': 'Call',
            'id': 'CALL-1',
            'deadline': '01/10/2026',
            'summary': 'Summary',
            'budget': '10.000 EUR',
            'submission': 'Single stage',
            'topics': 'AI',
        },
        {
            'titolo': 'Duplicate',
            'id': 'CALL-1',
            'deadline': '01/10/2026',
            'summary': 'Ignored',
        },
    ]

    normalized, duplicates_removed = GrantEmailMatcher()._normalize_grantspider_grants(grants)

    assert duplicates_removed == 1
    assert len(normalized) == 1
    assert normalized[0]['title'] == 'Call'
    assert normalized[0]['abstract'] == 'Summary'
    assert normalized[0]['deadline'] == '2026-10-01'
    assert normalized[0]['url'] == 'grantspider:CALL-1'
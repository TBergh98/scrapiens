from __future__ import annotations

import os

from utils.ec_html_history_manager import ECGrantHistoryManager, resolve_latest_ec_html_file


def test_resolve_latest_ec_html_file_picks_newest_mtime(tmp_path):
    versions_dir = tmp_path / "grantspider_versions"
    versions_dir.mkdir()

    older = versions_dir / "GrantSpider2_20260601.html"
    newer = versions_dir / "GrantSpider2_20260603.html"

    older.write_text("<html>older</html>", encoding="utf-8")
    newer.write_text("<html>newer</html>", encoding="utf-8")

    older_time = 1_750_000_000
    newer_time = 1_750_086_400
    os.utime(older, (older_time, older_time))
    os.utime(newer, (newer_time, newer_time))

    assert resolve_latest_ec_html_file(versions_dir) == newer


def test_ec_history_manager_filters_seen_grants(tmp_path):
    history_file = tmp_path / "ec_html_history.json"
    manager = ECGrantHistoryManager(history_file)

    grants = [
        {"url": "https://example.com/grant-a", "title": "A"},
        {"url": "https://example.com/grant-b", "title": "B"},
    ]

    filtered, excluded = manager.filter_new_grants(grants)
    assert excluded == 0
    assert filtered == grants

    manager.record_processed_version(tmp_path / "GrantSpider2_20260603.html", grants)

    filtered_again, excluded_again = manager.filter_new_grants(
        [
            {"url": "https://example.com/grant-a", "title": "A"},
            {"url": "https://example.com/grant-c", "title": "C"},
        ]
    )

    assert excluded_again == 1
    assert [grant["url"] for grant in filtered_again] == ["https://example.com/grant-c"]
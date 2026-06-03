"""Track versioned EC GrantSpider HTML inputs and previously seen grants."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

from utils.file_utils import ensure_directory, load_json, save_json
from utils.logger import get_logger

logger = get_logger(__name__)


def resolve_latest_ec_html_file(versions_dir: Path) -> Path:
    """Return the newest EC HTML file from a versioned input directory."""
    versions_dir = Path(versions_dir)
    if not versions_dir.exists():
        raise FileNotFoundError(f"EC HTML versions directory not found: {versions_dir}")

    candidates = [path for path in versions_dir.glob("*.html") if path.is_file()]
    if not candidates:
        raise FileNotFoundError(f"No HTML versions found in {versions_dir}")

    return max(candidates, key=lambda path: (path.stat().st_mtime, path.name.lower()))


class ECGrantHistoryManager:
    """Persistently tracks EC grant keys already processed from older HTML versions."""

    def __init__(self, history_file: Optional[Path] = None) -> None:
        self.history_file = Path(history_file) if history_file else Path("intermediate_outputs") / "ec_html_history.json"
        ensure_directory(self.history_file.parent)
        self.history = self._load_history()

    def _load_history(self) -> Dict[str, Any]:
        if self.history_file.exists():
            data = load_json(self.history_file)
            if isinstance(data, dict):
                data.setdefault("seen_grant_keys", [])
                data.setdefault("processed_versions", [])
                data.setdefault("stats", {})
                return data

        return {
            "seen_grant_keys": [],
            "processed_versions": [],
            "stats": {
                "total_seen_grants": 0,
                "last_updated": None,
            },
        }

    def _grant_key(self, grant: Dict[str, Any]) -> Optional[str]:
        key = grant.get("url") or grant.get("ec_id")
        if key is None:
            return None
        return str(key)

    def get_seen_keys(self) -> set[str]:
        return set(self.history.get("seen_grant_keys", []))

    def filter_new_grants(self, grants: Iterable[Dict[str, Any]]) -> Tuple[List[Dict[str, Any]], int]:
        seen_keys = self.get_seen_keys()
        filtered: List[Dict[str, Any]] = []
        excluded = 0

        for grant in grants:
            if not isinstance(grant, dict):
                continue
            key = self._grant_key(grant)
            if key and key in seen_keys:
                excluded += 1
                continue
            filtered.append(grant)

        return filtered, excluded

    def record_processed_version(self, html_file: Path, grants: Sequence[Dict[str, Any]]) -> None:
        html_file = Path(html_file)
        keys = self.get_seen_keys()
        new_keys = 0

        for grant in grants:
            if not isinstance(grant, dict):
                continue
            key = self._grant_key(grant)
            if not key or key in keys:
                continue
            keys.add(key)
            new_keys += 1

        self.history["seen_grant_keys"] = sorted(keys)
        versions = self.history.setdefault("processed_versions", [])
        versions.append(
            {
                "html_file": str(html_file),
                "html_version": html_file.name,
                "processed_at": datetime.now().isoformat(),
                "new_grants": new_keys,
            }
        )
        self.history["stats"] = {
            "total_seen_grants": len(keys),
            "last_updated": datetime.now().isoformat(),
        }
        save_json(self.history, self.history_file)

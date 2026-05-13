from pathlib import Path
import shutil
import json
import datetime

p = Path("intermediate_outputs/sent_grants_history.json")
if not p.exists():
    print("No history file found at", p)
else:
    ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
    bak = p.with_name(f"sent_grants_history.json.bak_{ts}")
    shutil.copy2(p, bak)
    print("Backup created:", bak)
    empty = {
        "url_to_recipients": {},
        "stats": {
            "total_sent_records": 0,
            "unique_urls": 0,
            "total_recipients": 0,
            "last_updated": None,
        },
    }
    p.write_text(json.dumps(empty, ensure_ascii=False, indent=2), encoding="utf-8")
    print("History cleared and overwritten at", p)

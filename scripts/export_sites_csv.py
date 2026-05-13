from csv import DictWriter
import importlib.util
from pathlib import Path
import sys

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

SITES_READER_PATH = PROJECT_ROOT / "scraper" / "sites_reader.py"


def load_sites_reader_module():
    spec = importlib.util.spec_from_file_location("sites_reader", SITES_READER_PATH)
    if spec is None or spec.loader is None:
        raise ImportError(f"Unable to load sites reader module from {SITES_READER_PATH}")

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def export_sites_csv(yaml_path: Path | None = None, csv_path: Path | None = None) -> Path:
    source_path = yaml_path or PROJECT_ROOT / "input" / "sites.yaml"
    target_path = csv_path or source_path.with_name("sites.csv")

    load_sites_from_yaml = load_sites_reader_module().load_sites_from_yaml
    sites = load_sites_from_yaml(source_path)

    with target_path.open("w", encoding="utf-8", newline="") as csv_file:
        writer = DictWriter(csv_file, fieldnames=["website", "url"])
        writer.writeheader()

        for site in sites:
            writer.writerow({"website": site["name"], "url": site["url"]})

    return target_path


if __name__ == "__main__":
    output_path = export_sites_csv()
    print(f"Exported sites CSV to {output_path}")
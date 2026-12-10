import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.data_utils import load_faq
from src.experiments import build_dashboard_payload


def main() -> None:
    base = Path(__file__).resolve().parents[1]
    df = load_faq(base / "data" / "faq_knowledge_base.csv")
    payload = build_dashboard_payload(df)
    target = base / "data" / "eval_dashboard.json"
    target.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(payload["overall"], ensure_ascii=False))
    print(json.dumps(payload["methods"], ensure_ascii=False))
    print("written", target)


if __name__ == "__main__":
    main()

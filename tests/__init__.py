

# --- 测试隔离：避免污染工作区 ---
import atexit
from pathlib import Path as _Path

_SNAPSHOT_FILES = [
    _Path("data/splits/train.jsonl"),
    _Path("data/splits/val.jsonl"),
    _Path("data/splits/test.jsonl"),
    _Path("data/models/metrics.json"),
]
_SNAPSHOT = {p: p.read_bytes() for p in _SNAPSHOT_FILES if p.exists()}


def _restore_repo_state():
    for p, payload in _SNAPSHOT.items():
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(payload)


atexit.register(_restore_repo_state)

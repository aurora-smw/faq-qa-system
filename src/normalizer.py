"""Conservative Chinese question normalization for FAQ retrieval.

The normalizer only handles surface variation (full-width characters, spaces,
punctuation, common campus abbreviations and typos). It does not paraphrase or
expand the user's intent; the alias file is intentionally small and reviewable.
"""

import json
import os
import re
import unicodedata
from pathlib import Path
from typing import List, Tuple

BASE_DIR = Path(__file__).resolve().parents[1]
DEFAULT_ALIAS_PATH = BASE_DIR / "data" / "query_aliases.json"

_PUNCTUATION = re.compile(r"[\s，。！？、；：,.!?;:]+")


def _clean(text: object) -> str:
    return unicodedata.normalize("NFKC", str(text or "")).lower().strip()


def load_aliases(path: Path = None) -> List[Tuple[str, str]]:
    alias_path = Path(path or os.environ.get("FAQ_ALIAS_PATH") or DEFAULT_ALIAS_PATH)
    if not alias_path.exists():
        return []
    try:
        payload = json.loads(alias_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    rules = payload.get("replacements") if isinstance(payload, dict) else []
    parsed: List[Tuple[str, str]] = []
    for rule in rules if isinstance(rules, list) else []:
        if not isinstance(rule, dict):
            continue
        source = _clean(rule.get("from"))
        target = _clean(rule.get("to"))
        if source and target and source != target:
            parsed.append((source, target))
    # Replace longer phrases before shorter ones so "转专业咋办" wins over "咋".
    parsed.sort(key=lambda pair: len(pair[0]), reverse=True)
    return parsed


_ALIASES = load_aliases()


def normalize_question(text: object) -> str:
    """Return a stable, punctuation-free form used only for matching.

    The display text and matched question remain the original strings, so this
    function is safe to use inside the retriever's indexing/search path.
    """
    normalized = _clean(text)
    if not normalized:
        return ""
    normalized = _PUNCTUATION.sub("", normalized)
    for source, target in _ALIASES:
        if source in normalized:
            normalized = normalized.replace(source, target)
    return normalized

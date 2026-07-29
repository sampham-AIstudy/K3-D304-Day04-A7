from __future__ import annotations

from collections import Counter
from typing import Any

from tools._shared import domain


def check_sources(items: list[dict[str, Any]] | None = None, min_sources: int = 2) -> dict[str, Any]:
    items = items or []
    domains = [domain(item.get("url", "")) or item.get("source", "") or "unknown" for item in items]
    counts = Counter(domains)
    warnings: list[str] = []

    if len(counts) < min_sources:
        warnings.append(f"Only {len(counts)} distinct source(s); expected at least {min_sources}.")

    missing_url = sum(1 for item in items if not item.get("url"))
    missing_summary = sum(1 for item in items if not item.get("summary") and not item.get("title"))
    if missing_url:
        warnings.append(f"{missing_url} item(s) are missing URLs.")
    if missing_summary:
        warnings.append(f"{missing_summary} item(s) are missing summary/title text.")

    dominant = counts.most_common(1)[0] if counts else None
    if dominant and len(items) > 1 and dominant[1] == len(items):
        warnings.append(f"All items come from the same source: {dominant[0]}.")

    return {
        "tool": "source_check",
        "item_count": len(items),
        "source_count": len(counts),
        "domains": dict(counts),
        "warnings": warnings,
        "passed": not warnings,
    }

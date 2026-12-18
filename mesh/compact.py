"""Plan compaction: bundle small files into batches near a target size."""
from __future__ import annotations

MB = 1024 * 1024


def plan(files: list[tuple[str, int]], small: int = 64 * MB, target: int = 256 * MB) -> list[list[str]]:
    batches, cur, size = [], [], 0
    for name, sz in sorted(files):
        if sz >= small:
            continue
        if size + sz > target and cur:
            batches.append(cur)
            cur, size = [], 0
        cur.append(name)
        size += sz
    if len(cur) > 1:
        batches.append(cur)
    return [b for b in batches if len(b) > 1]

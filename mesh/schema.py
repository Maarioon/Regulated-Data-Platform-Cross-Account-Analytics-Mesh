"""Backward-compatibility rules for producer schema changes."""
from __future__ import annotations


def check(old: dict, new: dict) -> list[str]:
    """schema: {field: {"type": str, "required": bool}}"""
    problems = []
    for f, spec in old.items():
        if f not in new:
            if spec.get("required"):
                problems.append(f"required field {f} removed")
            continue
        if new[f]["type"] != spec["type"]:
            problems.append(f"field {f} changed type {spec['type']} -> {new[f]['type']}")
    for f, spec in new.items():
        if f not in old and spec.get("required"):
            problems.append(f"new field {f} is required (existing producers cannot supply it)")
    return problems

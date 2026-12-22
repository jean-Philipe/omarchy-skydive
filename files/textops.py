"""Small, deterministic text operations. No code, regular expressions or system commands in requests."""

import json
from dataclasses import dataclass

PREFIX = "[[UI]]"


@dataclass(frozen=True)
class Edit:
    op: str
    text: str = ""
    find: str = ""
    multiple: bool = False
    label: str = ""


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("Duplicate key")
    return dict(pairs)


def parse(raw):
    if len(raw) > 16384:
        raise ValueError("Oversize request")
    if raw.startswith(PREFIX):
        data = json.loads(raw[len(PREFIX) :], object_pairs_hook=unique)
    else:
        data = {"op": "insert", "text": raw}
    if not isinstance(data, dict):
        raise ValueError("Object required")
    op = data.get("op")
    required = {
        "show": {"op", "label"},
        "focus": {"op", "label"},
        "select": {"op", "find"},
        "replace": {"op", "find", "text"},
        "insert": {"op", "text"},
        "field": {"op", "text"},
    }
    keys = set(data)
    if op == "replace":
        keys.discard("all")
    if (
        not isinstance(op, str)
        or keys != required.get(op)
        or type(data.get("all", False)) is not bool
    ):
        raise ValueError("Invalid operation")
    for k in ("find", "label", "text"):
        v = data.get(k, "")
        if (
            not isinstance(v, str)
            or len(v) > 4000
            or any(not c.isprintable() and c not in "\r\n\xa0" for c in v)
        ):
            raise ValueError("Invalid text")
        if k in data:
            data[k] = v.replace("\r\n", "\n").replace("\xa0", " ")
            if (
                "\r" in data[k]
                or not data[k].strip()
                and (k != "text" or op != "replace")
            ):
                raise ValueError("Empty or invalid parameter")
    return Edit(
        op,
        data.get("text", ""),
        data.get("find", ""),
        data.get("all", False),
        data.get("label", ""),
    )


def ranges(before, edit):
    """All matches refer to the original value, never to inserted text."""
    if not edit.find:
        raise ValueError("Empty match")
    hits = []
    offset = 0
    while (start := before.find(edit.find, offset)) >= 0:
        offset = start + len(edit.find)
        hits.append((start, offset))
        if len(hits) > 32 or len(hits) > 1 and not edit.multiple:
            raise ValueError("Ambiguous or excessive matches")
    if not hits or len(hits) * len(edit.text) > 4000:
        raise ValueError("No match or excessive output")
    return hits


def change(value, start, end, replacement):
    """Express deletion with one neighboring printable character, never a blind Delete."""
    if not replacement:
        if end < len(value) and value[end].isalnum():
            replacement = value[end]
            end += 1
        elif start and value[start - 1].isalnum():
            start -= 1
            replacement = value[start]
        else:
            raise ValueError("No safe deletion boundary")
    return start, end, replacement

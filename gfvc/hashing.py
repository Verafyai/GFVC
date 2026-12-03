"""Canonical JSON and SHA-256. Every hash GFVC writes goes through here."""

import hashlib
import json


def canonical(obj) -> bytes:
    """Sorted keys, no whitespace, UTF-8. The same object always gives the same bytes."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    """Hash text after normalising line endings and trailing whitespace on each line."""
    lines = [line.rstrip() for line in text.replace("\r\n", "\n").split("\n")]
    return sha256_bytes("\n".join(lines).strip("\n").encode("utf-8"))


def sha256_json(obj) -> str:
    return sha256_bytes(canonical(obj))

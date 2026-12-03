"""Stage 6: lay out the on-chain record. Prints bytes; never sends a transaction.

What goes on Solana is a small, fixed-layout account that commits to the work, not
the work itself. Lean proofs and kernels do not fit in a transaction, and a stored
proof is only worth something if someone can fetch it and re-check it. So:

  on chain   hashes of the intent, spec, impl, proof and toolchain; the hash of the
             ratification; expiry; challenge window; a pointer to the bundle
  off chain  the bundle: intent, artifact.lean, manifest and log, addressed by hash
  optional   a zkVM receipt that a Lean kernel accepted the bundle (not built here)

The record lives in an account derived from seeds ["gfvc", intent_hash], so an
inference program that stores the intent can find its verified cache entry.
"""

import struct

from .hashing import sha256_text

MAGIC = b"GFVC"
VERSION = 1
STATUS = {"checked": 0, "ratified": 1, "challenged": 2, "overturned": 3, "expired": 4}

FIELDS = [
    ("magic", "4s", 4),
    ("version", "B", 1),
    ("status", "B", 1),
    ("intent_hash", "32s", 32),
    ("spec_hash", "32s", 32),
    ("impl_hash", "32s", 32),
    ("proof_hash", "32s", 32),
    ("toolchain_hash", "32s", 32),
    ("ratification_hash", "32s", 32),
    ("checked_at", "q", 8),
    ("expires_at", "q", 8),
    ("challenge_window_s", "I", 4),
    ("bundle_hash", "32s", 32),
]
LAYOUT = "<" + "".join(f for _, f, _ in FIELDS)
SIZE = struct.calcsize(LAYOUT)


def _h(hexstr: str) -> bytes:
    return bytes.fromhex(hexstr) if hexstr else bytes(32)


def record(entry: dict, status: str, ratification_hash: str, bundle_hash: str) -> bytes:
    hs = entry["hashes"]
    return struct.pack(
        LAYOUT, MAGIC, VERSION, STATUS[status],
        _h(hs["intent"]), _h(hs["spec"]), _h(hs["impl"]), _h(hs["proof"]),
        _h(entry["toolchain_hash"]), _h(ratification_hash),
        entry["checked_at"], entry["expires_at"], entry["challenge_window_s"],
        _h(bundle_hash),
    )


def decode(data: bytes) -> dict:
    values = struct.unpack(LAYOUT, data[:SIZE])
    out = {}
    for (name, _, _), v in zip(FIELDS, values):
        out[name] = v.hex() if isinstance(v, bytes) and name != "magic" else v
    out["magic"] = values[0].decode()
    out["status"] = {v: k for k, v in STATUS.items()}[values[2]]
    return out


def describe(entry: dict, status: str, ratification_hash: str, bundle_hash: str) -> str:
    raw = record(entry, status, ratification_hash, bundle_hash)
    lines = [
        f"GFVC record v{VERSION}  {SIZE} bytes  status={status}",
        f"PDA seeds: [\"gfvc\", intent_hash={entry['hashes']['intent'][:16]}...]",
        "",
    ]
    offset = 0
    for name, _, size in FIELDS:
        chunk = raw[offset:offset + size]
        shown = chunk.hex()
        lines.append(f"  {offset:>3}  {name:<20} {shown[:64]}{'...' if len(shown) > 64 else ''}")
        offset += size
    lines += ["", "No transaction sent. This is the layout an inference program would store."]
    return "\n".join(lines)


def ratification_hash(log_rows: list, spec_hash: str) -> str:
    rows = [r for r in log_rows if r["kind"] == "ratify" and r["spec"] == spec_hash]
    return rows[-1]["hash"] if rows else ""


__all__ = ["record", "decode", "describe", "ratification_hash", "SIZE", "sha256_text"]

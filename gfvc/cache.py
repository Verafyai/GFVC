"""Stage 5: the verified cache.

Content-addressed and append-only, in the spirit of a skill library that only admits
entries a kernel has checked.

  .gfvc/blobs/<sha256>          artifact files, by hash
  .gfvc/entries/<entry_id>.json what was checked, against which spec, with which toolchain
  .gfvc/by-intent/<intent_hash> entry ids for an intent, newest last
  .gfvc/log.jsonl               ratifications and challenges; never rewritten

Four rules keep the cache from becoming the "encoded judgment" it is meant to replace:
  1. It is keyed by the intent hash. The words stay the source of truth.
  2. Entries expire. Expired code is recompiled from the intent, not trusted forever.
  3. Entries can be challenged. A challenged entry is not served until resolved.
  4. Nothing is served until a person (or a jury) ratifies the spec reading.
"""

import json
import os
import time

from .hashing import sha256_json, sha256_text


def _read(path: str) -> str:
    with open(path, encoding="utf-8") as fh:
        return fh.read()

DEFAULT_TTL_S = 90 * 24 * 3600
DEFAULT_CHALLENGE_WINDOW_S = 7 * 24 * 3600


class Cache:
    def __init__(self, home: str):
        self.home = home
        for sub in ("blobs", "entries", "by-intent", "bundles"):
            os.makedirs(os.path.join(home, sub), exist_ok=True)
        self.log_path = os.path.join(home, "log.jsonl")

    # blobs ---------------------------------------------------------------
    def put_blob(self, text: str) -> str:
        h = sha256_text(text)
        path = os.path.join(self.home, "blobs", h)
        if not os.path.exists(path):
            with open(path, "w", encoding="utf-8") as fh:
                fh.write(text)
        return h

    def blob(self, h: str) -> str:
        return _read(os.path.join(self.home, "blobs", h))

    # entries -------------------------------------------------------------
    def put(self, art, kernel, reading: dict, now: int = None, ttl_s: int = DEFAULT_TTL_S) -> dict:
        now = int(now if now is not None else time.time())
        hashes = art.hashes()
        self.put_blob(art.intent)
        self.put_blob(art.lean)
        manifest_hash = self.put_blob(json.dumps(art.manifest, indent=2, sort_keys=True))
        body = {
            "schema": "gfvc-entry/1",
            "name": art.name,
            "namespace": art.namespace,
            "entry": art.manifest.get("entry"),
            "theorems": art.theorems,
            "hashes": dict(hashes, manifest=manifest_hash),
            "toolchain": kernel.toolchain,
            "toolchain_hash": sha256_text(kernel.toolchain),
            "axioms": kernel.axioms,
            "reading": reading,
            "checked_at": now,
            "expires_at": now + ttl_s,
            "challenge_window_s": DEFAULT_CHALLENGE_WINDOW_S,
        }
        entry_id = sha256_json(body)
        entry = dict(body, id=entry_id)
        with open(os.path.join(self.home, "entries", entry_id + ".json"), "w", encoding="utf-8") as fh:
            json.dump(entry, fh, indent=2, sort_keys=True)
        idx = os.path.join(self.home, "by-intent", hashes["intent"])
        ids = _read(idx).split() if os.path.exists(idx) else []
        if entry_id not in ids:
            ids.append(entry_id)
            with open(idx, "w") as fh:
                fh.write("\n".join(ids) + "\n")
        return entry

    def entry(self, entry_id: str) -> dict:
        matches = [f for f in os.listdir(os.path.join(self.home, "entries")) if f.startswith(entry_id)]
        if len(matches) != 1:
            raise KeyError(f"{'no' if not matches else 'ambiguous'} entry for {entry_id}")
        return json.loads(_read(os.path.join(self.home, "entries", matches[0])))

    def entries(self) -> list:
        d = os.path.join(self.home, "entries")
        return [json.loads(_read(os.path.join(d, f))) for f in sorted(os.listdir(d))]

    # the log -------------------------------------------------------------
    def append(self, record: dict) -> dict:
        record = dict(record, at=int(record.get("at") or time.time()))
        record["hash"] = sha256_json(record)
        with open(self.log_path, "a", encoding="utf-8") as fh:
            fh.write(json.dumps(record, sort_keys=True) + "\n")
        return record

    def log(self, entry_id: str = None) -> list:
        if not os.path.exists(self.log_path):
            return []
        rows = [json.loads(line) for line in _read(self.log_path).splitlines() if line.strip()]
        return [r for r in rows if entry_id is None or r.get("entry") == entry_id]

    def ratify(self, entry_id: str, by: str, now: int = None) -> dict:
        e = self.entry(entry_id)
        return self.append({"kind": "ratify", "entry": e["id"], "by": by,
                            "spec": e["hashes"]["spec"], "reading": e["reading"]["hash"], "at": now})

    def challenge(self, entry_id: str, by: str, reason: str, now: int = None) -> dict:
        e = self.entry(entry_id)
        return self.append({"kind": "challenge", "entry": e["id"], "by": by, "reason": reason, "at": now})

    def resolve(self, entry_id: str, by: str, outcome: str, now: int = None) -> dict:
        if outcome not in ("affirm", "overturn"):
            raise ValueError("outcome is affirm or overturn")
        e = self.entry(entry_id)
        return self.append({"kind": "resolve", "entry": e["id"], "by": by, "outcome": outcome, "at": now})

    # status --------------------------------------------------------------
    def status(self, entry: dict, now: int = None) -> str:
        now = int(now if now is not None else time.time())
        if now >= entry["expires_at"]:
            return "expired"
        state = "checked"
        for r in self.log(entry["id"]):
            if r["kind"] == "ratify" and r["spec"] == entry["hashes"]["spec"]:
                state = "ratified" if state == "checked" else state
            elif r["kind"] == "challenge" and state != "overturned":
                state = "challenged"
            elif r["kind"] == "resolve":
                state = "ratified" if r["outcome"] == "affirm" else "overturned"
        return state

    def lookup(self, intent: str, now: int = None) -> tuple:
        """What an agent calls: is there verified code I may run for these words?"""
        idx = os.path.join(self.home, "by-intent", sha256_text(intent))
        if not os.path.exists(idx):
            return None, "miss: no entry for this intent; compile it"
        reasons = []
        for entry_id in reversed(_read(idx).split()):
            e = self.entry(entry_id)
            s = self.status(e, now)
            if s == "ratified":
                return e, "hit"
            reasons.append(f"{entry_id[:12]} {s}")
        return None, "refused: " + "; ".join(reasons)

    # bundles -------------------------------------------------------------
    def bundle(self, entry_id: str) -> tuple:
        """The off-chain object an inscription points at: everything needed to re-check."""
        e = self.entry(entry_id)
        body = {
            "schema": "gfvc-bundle/1",
            "entry": e,
            "intent": self.blob(e["hashes"]["intent"]),
            "artifact": self.blob(e["hashes"]["artifact"]),
            "manifest": json.loads(self.blob(e["hashes"]["manifest"])),
            "log": self.log(e["id"]),
        }
        h = sha256_json(body)
        with open(os.path.join(self.home, "bundles", h + ".json"), "w", encoding="utf-8") as fh:
            json.dump(body, fh, indent=2, sort_keys=True)
        return h, body

"""An artifact is one Lean file with three marked sections, an intent and a manifest.

    examples/treasury-cap/
      intent.md       the words a person wrote; the source of truth
      artifact.lean   -- @spec ... -- @end, -- @impl ... -- @end, -- @proof ... -- @end
      gfvc.json       namespace, entry function, theorem names, the spec reading
"""

import json
import os
import re
from dataclasses import dataclass, field

from .hashing import sha256_text


def _read(path: str) -> str:
    with open(path, encoding="utf-8") as fh:
        return fh.read()

SECTION = re.compile(r"^-- @(spec|impl|proof)\s*$(.*?)^-- @end\s*$", re.M | re.S)


class ArtifactError(Exception):
    pass


@dataclass
class Artifact:
    root: str
    intent: str
    lean: str
    manifest: dict
    sections: dict = field(default_factory=dict)

    @property
    def name(self) -> str:
        return self.manifest.get("name") or os.path.basename(os.path.abspath(self.root))

    @property
    def namespace(self) -> str:
        return self.manifest["namespace"]

    @property
    def theorems(self) -> list:
        return list(self.manifest.get("theorems", []))

    @property
    def lean_path(self) -> str:
        return os.path.join(self.root, "artifact.lean")

    def hashes(self) -> dict:
        return {
            "intent": sha256_text(self.intent),
            "spec": sha256_text(self.sections["spec"]),
            "impl": sha256_text(self.sections["impl"]),
            "proof": sha256_text(self.sections["proof"]),
            "artifact": sha256_text(self.lean),
        }


def split_sections(lean: str) -> dict:
    found = {}
    for kind, body in SECTION.findall(lean):
        if kind in found:
            raise ArtifactError(f"section @{kind} appears more than once")
        found[kind] = body.strip("\n")
    missing = [k for k in ("spec", "impl", "proof") if k not in found]
    if missing:
        raise ArtifactError("missing section(s): " + ", ".join("@" + k for k in missing))
    return found


def load(root: str, require_lean: bool = True) -> Artifact:
    intent_path = os.path.join(root, "intent.md")
    if not os.path.exists(intent_path):
        raise ArtifactError(f"no intent.md in {root}")
    intent = _read(intent_path).strip()
    manifest_path = os.path.join(root, "gfvc.json")
    manifest = json.loads(_read(manifest_path)) if os.path.exists(manifest_path) else {}
    lean_path = os.path.join(root, "artifact.lean")
    if not os.path.exists(lean_path):
        if require_lean:
            raise ArtifactError(f"no artifact.lean in {root}; run `gfvc formalize {root}` first")
        return Artifact(root, intent, "", manifest)
    lean = _read(lean_path)
    art = Artifact(root, intent, lean, manifest, split_sections(lean))
    if "namespace" not in manifest:
        m = re.search(r"^namespace\s+(\S+)", lean, re.M)
        if not m:
            raise ArtifactError("gfvc.json has no namespace and the file declares none")
        manifest["namespace"] = m.group(1)
    if not art.theorems:
        raise ArtifactError("gfvc.json lists no theorems; nothing would be checked")
    return art

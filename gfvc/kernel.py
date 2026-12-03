"""Stage 3: hand the artifact to the Lean kernel and read back what it accepted.

Lean treats `sorry` as a warning, not an error, so a file can "compile" with a hole
in it. GFVC therefore asks Lean which axioms each theorem depends on and refuses
anything outside the three that ship with Lean's standard logic.
"""

import os
import re
import shutil
import subprocess
import tempfile
from dataclasses import dataclass, field

STANDARD_AXIOMS = {"propext", "Classical.choice", "Quot.sound"}

AXIOMS_LINE = re.compile(r"'([^']+)' depends on axioms: \[([^\]]*)\]")
NO_AXIOMS_LINE = re.compile(r"'([^']+)' does not depend on any axioms")


@dataclass
class KernelResult:
    ok: bool
    toolchain: str
    axioms: dict = field(default_factory=dict)
    errors: list = field(default_factory=list)
    output: str = ""


def lean_binary() -> str:
    found = shutil.which("lean")
    if found:
        return found
    candidate = os.path.expanduser("~/.elan/bin/lean")
    if os.path.exists(candidate):
        return candidate
    raise FileNotFoundError("lean not found. Install elan (https://github.com/leanprover/elan) and run from the repo root so lean-toolchain is picked up.")


def toolchain(cwd: str) -> str:
    out = subprocess.run([lean_binary(), "--version"], capture_output=True, text=True, cwd=cwd)
    return out.stdout.strip()


def run_lean(source: str, cwd: str, timeout: int = 300) -> subprocess.CompletedProcess:
    with tempfile.NamedTemporaryFile("w", suffix=".lean", delete=False, encoding="utf-8") as fh:
        fh.write(source)
        path = fh.name
    try:
        return subprocess.run([lean_binary(), path], capture_output=True, text=True, cwd=cwd, timeout=timeout)
    finally:
        os.unlink(path)


def check(art, repo_root: str) -> KernelResult:
    probe = art.lean.rstrip() + "\n\n" + "\n".join(
        f"#print axioms {art.namespace}.{name}" for name in art.theorems
    ) + "\n"
    proc = run_lean(probe, cwd=repo_root)
    output = (proc.stdout or "") + (proc.stderr or "")
    result = KernelResult(ok=False, toolchain=toolchain(repo_root), output=output)

    if proc.returncode != 0:
        result.errors.append("Lean rejected the file")

    for full, axioms in AXIOMS_LINE.findall(output):
        result.axioms[full] = sorted(a.strip() for a in axioms.split(",") if a.strip())
    for full in NO_AXIOMS_LINE.findall(output):
        result.axioms[full] = []

    for name in art.theorems:
        full = f"{art.namespace}.{name}"
        if full not in result.axioms:
            result.errors.append(f"theorem {full} was not found or did not elaborate")
            continue
        extra = [a for a in result.axioms[full] if a not in STANDARD_AXIOMS]
        if "sorryAx" in extra:
            result.errors.append(f"{full} depends on sorry: it is not proved")
        elif extra:
            result.errors.append(f"{full} depends on non-standard axioms: {', '.join(extra)}")

    result.ok = not result.errors
    return result


def evaluate(art_lean: str, namespace: str, entry: str, args: str, repo_root: str) -> str:
    """Run the verified entry function on concrete arguments with `#eval`."""
    source = art_lean.rstrip() + f"\n\nopen {namespace} in\n#eval {entry} {args}\n"
    proc = run_lean(source, cwd=repo_root, timeout=120)
    if proc.returncode != 0:
        raise RuntimeError((proc.stdout or "") + (proc.stderr or ""))
    return proc.stdout.strip().splitlines()[-1] if proc.stdout.strip() else ""

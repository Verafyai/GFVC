"""gfvc: compile words into verified code, cache it, and lay out its on-chain record.

  gfvc compile  <dir>             formalize (if needed) -> kernel -> reading -> cache
  gfvc check    <dir>             kernel only; prints axioms per theorem
  gfvc ratify   <entry> --by NAME a person accepts the spec reading as the intent
  gfvc challenge <entry> --by NAME --reason TEXT
  gfvc resolve  <entry> --by NAME --outcome affirm|overturn
  gfvc get      <dir|intent text> what an agent calls before acting
  gfvc run      <entry> -- ARGS   run the verified entry function on arguments
  gfvc ls                         every cache entry and its status
  gfvc inscribe <entry>           the on-chain record layout; sends nothing
  gfvc demo                       the whole pipeline on examples/treasury-cap
"""

import argparse
import json
import os
import sys

from . import artifact as artmod
from . import inscribe as ins
from . import kernel, models
from .cache import Cache
from .hashing import sha256_text


def _read(path: str) -> str:
    with open(path, encoding="utf-8") as fh:
        return fh.read()

REPO = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))


def cache() -> Cache:
    return Cache(os.environ.get("GFVC_HOME", os.path.join(REPO, ".gfvc")))


def say(msg=""):
    print(msg, flush=True)


def stage(n, name, detail=""):
    say(f"[{n}] {name:<12} {detail}")


# --------------------------------------------------------------------------
def do_formalize(root: str, rounds: int = 4) -> None:
    art = artmod.load(root, require_lean=False)
    feedback = ""
    for attempt in range(1, rounds + 1):
        lean, meta, model = models.formalize(art.intent, feedback)
        meta.setdefault("name", os.path.basename(os.path.abspath(root)))
        with open(os.path.join(root, "artifact.lean"), "w", encoding="utf-8") as fh:
            fh.write(lean)
        with open(os.path.join(root, "gfvc.json"), "w", encoding="utf-8") as fh:
            json.dump(meta, fh, indent=2)
        try:
            candidate = artmod.load(root)
        except artmod.ArtifactError as exc:
            feedback = str(exc)
            stage(1, "formalize", f"attempt {attempt} by {model}: {exc}")
            continue
        result = kernel.check(candidate, REPO)
        stage(1, "formalize", f"attempt {attempt} by {model}: {'kernel accepted' if result.ok else 'kernel rejected'}")
        if result.ok:
            return
        feedback = "\n".join(result.errors) + "\n" + result.output
    raise SystemExit(f"formalize: no checked artifact after {rounds} attempts")


def cmd_compile(a) -> int:
    root = a.dir
    if not os.path.exists(os.path.join(root, "artifact.lean")):
        try:
            do_formalize(root)
        except models.NotConfigured as exc:
            stage(1, "formalize", str(exc))
            say("Write artifact.lean by hand, or set the keys above, and run again.")
            return 2
    else:
        stage(1, "formalize", "artifact.lean present; using it as written")

    art = artmod.load(root)
    h = art.hashes()
    stage(2, "intent", f"sha256 {h['intent'][:16]}  \"{art.intent[:70]}{'...' if len(art.intent) > 70 else ''}\"")
    stage(2, "sections", f"spec {h['spec'][:12]}  impl {h['impl'][:12]}  proof {h['proof'][:12]}")

    result = kernel.check(art, REPO)
    for name, axioms in sorted(result.axioms.items()):
        stage(3, "kernel", f"{name}  axioms: {', '.join(axioms) or 'none'}")
    if not result.ok:
        for err in result.errors:
            stage(3, "REJECTED", err)
        if a.verbose:
            say(result.output)
        return 1
    stage(3, "kernel", f"accepted by {result.toolchain}")

    try:
        text, model = models.informalize(art.sections["spec"])
        reading = {"text": text.strip(), "source": model}
    except models.NotConfigured as exc:
        if "spec_reading" not in art.manifest:
            stage(4, "reading", f"{exc}; and gfvc.json has no spec_reading")
            return 2
        reading = {"text": art.manifest["spec_reading"], "source": "manifest"}
    reading["hash"] = sha256_text(reading["text"])
    stage(4, "reading", f"({reading['source']}) {reading['text']}")

    entry = cache().put(art, result, reading)
    stage(5, "cache", f"entry {entry['id'][:16]}  status checked, not yet served")
    say("")
    say("Intent : " + art.intent)
    say("Reading: " + reading["text"])
    say(f"If the reading says what the intent means:  gfvc ratify {entry['id'][:16]} --by <name>")
    return 0


def cmd_check(a) -> int:
    art = artmod.load(a.dir)
    result = kernel.check(art, REPO)
    for name, axioms in sorted(result.axioms.items()):
        say(f"{name}: {', '.join(axioms) or 'no axioms'}")
    for err in result.errors:
        say("REJECTED: " + err)
    if a.verbose or not result.ok:
        say(result.output.strip())
    say("ok" if result.ok else "failed")
    return 0 if result.ok else 1


def _tries(entry, c):
    manifest = json.loads(c.blob(entry["hashes"]["manifest"]))
    lean = c.blob(entry["hashes"]["artifact"])
    out = []
    for args in manifest.get("try", []):
        try:
            out.append((args, kernel.evaluate(lean, entry["namespace"], entry["entry"], args, REPO)))
        except RuntimeError as exc:
            out.append((args, "error: " + str(exc).strip().splitlines()[0]))
    return out


def cmd_ratify(a) -> int:
    c = cache()
    e = c.entry(a.entry)
    say("Intent : " + c.blob(e["hashes"]["intent"]))
    say(f"Reading: {e['reading']['text']}  ({e['reading']['source']})")
    for args, val in _tries(e, c):
        say(f"  {e['entry']} {args}  =>  {val}")
    if not a.yes:
        answer = input("Does the reading say what the intent means? [y/N] ").strip().lower()
        if answer != "y":
            say("Not ratified. Fix the spec (or the intent) and compile again.")
            return 1
    r = c.ratify(e["id"], a.by)
    say(f"ratified by {a.by}  record {r['hash'][:16]}")
    return 0


def cmd_challenge(a) -> int:
    r = cache().challenge(a.entry, a.by, a.reason)
    say(f"challenged  record {r['hash'][:16]}; entry is not served until resolved")
    return 0


def cmd_resolve(a) -> int:
    r = cache().resolve(a.entry, a.by, a.outcome)
    say(f"{a.outcome}  record {r['hash'][:16]}")
    return 0


def _intent_arg(value: str) -> str:
    if os.path.isdir(value):
        return _read(os.path.join(value, "intent.md")).strip()
    if os.path.isfile(value):
        return _read(value).strip()
    return value.strip()


def cmd_get(a) -> int:
    e, why = cache().lookup(_intent_arg(a.intent))
    if not e:
        say(why)
        return 1
    say(json.dumps({"hit": True, "entry": e["id"], "namespace": e["namespace"], "function": e["entry"],
                    "spec": e["hashes"]["spec"], "expires_at": e["expires_at"]}, indent=2))
    return 0


def cmd_run(a) -> int:
    c = cache()
    e = c.entry(a.entry)
    s = c.status(e)
    if s != "ratified" and not a.unratified:
        say(f"refused: entry is {s}. Only ratified, unexpired, unchallenged code runs.")
        return 1
    say(kernel.evaluate(c.blob(e["hashes"]["artifact"]), e["namespace"], e["entry"], " ".join(a.args), REPO))
    return 0


def cmd_ls(a) -> int:
    c = cache()
    rows = c.entries()
    if not rows:
        say("cache is empty")
    for e in rows:
        say(f"{e['id'][:16]}  {c.status(e):<11} {e['name']:<16} intent {e['hashes']['intent'][:12]}  spec {e['hashes']['spec'][:12]}")
    return 0


def cmd_inscribe(a) -> int:
    c = cache()
    e = c.entry(a.entry)
    bundle_hash, _ = c.bundle(e["id"])
    rat = ins.ratification_hash(c.log(e["id"]), e["hashes"]["spec"])
    say(ins.describe(e, c.status(e), rat, bundle_hash))
    say(f"Bundle written to .gfvc/bundles/{bundle_hash}.json (pin it anywhere; the hash is the address).")
    return 0


def cmd_demo(a) -> int:
    root = os.path.join(REPO, "examples", "treasury-cap")
    say("== compile"); rc = cmd_compile(argparse.Namespace(dir=root, verbose=False))
    if rc:
        return rc
    c = cache()
    e, _ = c.lookup(_intent_arg(root))
    entry = sorted(c.entries(), key=lambda x: x["checked_at"])[-1]
    say("\n== an agent asks before ratification"); cmd_get(argparse.Namespace(intent=root))
    say("\n== ratify"); cmd_ratify(argparse.Namespace(entry=entry["id"], by="demo", yes=True))
    say("\n== an agent asks again"); cmd_get(argparse.Namespace(intent=root))
    say("\n== run the verified code")
    for args in ["1000 { amount := 50, approvedByVote := false }", "1000 { amount := 51, approvedByVote := false }"]:
        say(f"  allow {args}  =>  " + kernel.evaluate(c.blob(entry["hashes"]["artifact"]), entry["namespace"], entry["entry"], args, REPO))
    say("\n== inscribe"); cmd_inscribe(argparse.Namespace(entry=entry["id"]))
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="gfvc", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("compile"); s.add_argument("dir"); s.add_argument("-v", "--verbose", action="store_true"); s.set_defaults(fn=cmd_compile)
    s = sub.add_parser("check"); s.add_argument("dir"); s.add_argument("-v", "--verbose", action="store_true"); s.set_defaults(fn=cmd_check)
    s = sub.add_parser("ratify"); s.add_argument("entry"); s.add_argument("--by", required=True); s.add_argument("--yes", action="store_true"); s.set_defaults(fn=cmd_ratify)
    s = sub.add_parser("challenge"); s.add_argument("entry"); s.add_argument("--by", required=True); s.add_argument("--reason", required=True); s.set_defaults(fn=cmd_challenge)
    s = sub.add_parser("resolve"); s.add_argument("entry"); s.add_argument("--by", required=True); s.add_argument("--outcome", required=True, choices=["affirm", "overturn"]); s.set_defaults(fn=cmd_resolve)
    s = sub.add_parser("get"); s.add_argument("intent"); s.set_defaults(fn=cmd_get)
    s = sub.add_parser("run"); s.add_argument("entry"); s.add_argument("--unratified", action="store_true"); s.add_argument("args", nargs=argparse.REMAINDER); s.set_defaults(fn=cmd_run)
    s = sub.add_parser("ls"); s.set_defaults(fn=cmd_ls)
    s = sub.add_parser("inscribe"); s.add_argument("entry"); s.set_defaults(fn=cmd_inscribe)
    s = sub.add_parser("demo"); s.set_defaults(fn=cmd_demo)
    a = p.parse_args(argv)
    if getattr(a, "args", None) and a.args[:1] == ["--"]:
        a.args = a.args[1:]
    try:
        return a.fn(a)
    except (artmod.ArtifactError, KeyError, FileNotFoundError) as exc:
        say(f"gfvc: {exc}")
        return 2


if __name__ == "__main__":
    sys.exit(main())

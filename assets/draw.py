"""Draws the README figures as SVG, then renders PNG with rsvg-convert.

    python3 assets/draw.py
"""

import os
import subprocess
from html import escape

HERE = os.path.dirname(os.path.abspath(__file__))
BG, SUNK, INK, DIM, RULE, SIG, OK = "#0d1210", "#161d19", "#e2e8e2", "#8f9d96", "#2d3933", "#ef6253", "#7fc8a9"
SANS = "Inter, 'Helvetica Neue', Arial, sans-serif"
MONO = "'DejaVu Sans Mono', 'IBM Plex Mono', Menlo, monospace"


class Fig:
    def __init__(self, w, h):
        self.w, self.h, self.parts = w, h, []
        self.parts.append(f'<rect width="{w}" height="{h}" fill="{BG}"/>')
        self.parts.append(
            '<defs>'
            f'<marker id="a" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{DIM}"/></marker>'
            f'<marker id="r" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0,0 L10,5 L0,10 z" fill="{SIG}"/></marker>'
            '</defs>')

    def text(self, x, y, s, size=18, fill=INK, font=SANS, weight=400, anchor="start", italic=False):
        style = ' font-style="italic"' if italic else ""
        self.parts.append(
            f'<text x="{x}" y="{y}" font-family="{font}" font-size="{size}" font-weight="{weight}" fill="{fill}" text-anchor="{anchor}" xml:space="preserve"{style}>{escape(s)}</text>')

    def lines(self, x, y, rows, size=16, fill=DIM, font=SANS, gap=None, anchor="start"):
        gap = gap or size * 1.4
        for i, r in enumerate(rows):
            self.text(x, y + i * gap, r, size, fill, font, anchor=anchor)

    def box(self, x, y, w, h, stroke=RULE, fill=SUNK, sw=2, dash=None):
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" fill="{fill}" stroke="{stroke}" stroke-width="{sw}"{d}/>')

    def line(self, x1, y1, x2, y2, color=DIM, sw=2, arrow=True, dash=None, red=False):
        m = (' marker-end="url(#r)"' if red else ' marker-end="url(#a)"') if arrow else ""
        d = f' stroke-dasharray="{dash}"' if dash else ""
        self.parts.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" stroke="{color}" stroke-width="{sw}"{d}{m}/>')

    def path(self, d, color=DIM, sw=2, red=False, dash=None):
        da = f' stroke-dasharray="{dash}"' if dash else ""
        m = ' marker-end="url(#r)"' if red else ' marker-end="url(#a)"'
        self.parts.append(f'<path d="{d}" fill="none" stroke="{color}" stroke-width="{sw}"{da}{m}/>')

    def save(self, name):
        svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" height="{self.h}">' + "".join(self.parts) + "</svg>"
        p = os.path.join(HERE, name + ".svg")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(svg)
        subprocess.run(["rsvg-convert", "-w", str(self.w * 2), p, "-o", os.path.join(HERE, name + ".png")], check=True)


def stage(f, x, y, w, h, num, title, body, trust, trust_color, mono_line=None):
    f.box(x, y, w, h)
    f.text(x + 18, y + 34, num, 15, SIG, MONO, 700)
    f.text(x + 18, y + 64, title, 22, INK, SANS, 700)
    f.lines(x + 18, y + 96, body, 15, DIM)
    if mono_line:
        f.text(x + 18, y + h - 52, mono_line, 13, INK, MONO)
    f.text(x + 18, y + h - 20, trust, 13, trust_color, MONO, 700)


def pipeline():
    f = Fig(1800, 820)
    f.text(60, 70, "The GFVC pipeline", 34, INK, SANS, 700)
    f.text(60, 108, "Words go in. Code that a kernel has proved against a person-ratified spec comes out, cached and committed on chain.", 19, DIM)

    W, H, Y, X0, GAP = 228, 300, 170, 60, 22
    stages = [
        ("01", "Intent", ["The rule in words.", "Hashed. Stays the", "source of truth."], "TRUTH: THE WORDS", INK, "sha256(intent)"),
        ("02", "Formalize", ["Model A writes a", "Lean spec, an", "implementation", "and a proof."], "UNTRUSTED", SIG, "@spec @impl @proof"),
        ("03", "Kernel", ["Lean checks the", "proof. GFVC refuses", "sorry and any", "non-standard axiom."], "TRUSTED (SMALL)", OK, "lean ⊢ meets_spec"),
        ("04", "Read back", ["Model B sees only", "the spec and says", "in English what", "it requires."], "UNTRUSTED", SIG, "informalize(spec)"),
        ("05", "Ratify", ["A person or a", "cross-lab jury", "compares the reading", "with the intent."], "JUDGMENT", "#e8c26b", "reading ≡ intent ?"),
        ("06", "Cache", ["Keyed by intent", "hash. Expires.", "Challengeable.", "Append-only log."], "SERVED IF RATIFIED", OK, "get(intent) → code"),
        ("07", "Inscribe", ["250-byte record:", "hashes, expiry,", "challenge window,", "bundle pointer."], "COMMITMENT ONLY", INK, "seeds [gfvc, intent]"),
    ]
    xs = []
    for i, (n, t, b, tr, tc, ml) in enumerate(stages):
        x = X0 + i * (W + GAP)
        xs.append(x)
        stage(f, x, Y, W, H, n, t, b, tr, tc, ml)
        if i:
            f.line(x - GAP + 2, Y + H / 2, x - 3, Y + H / 2)

    # feedback loops
    kx, fx_, rx = xs[2], xs[1], xs[4]
    f.path(f"M{kx + W / 2},{Y} C{kx + W / 2},{Y - 34} {fx_ + W / 2},{Y - 34} {fx_ + W / 2},{Y - 4}", SIG, 2, red=True, dash="6 5")
    f.text((kx + fx_) / 2 + W / 2, Y - 34, "rejected: retry with kernel errors", 13, SIG, MONO, anchor="middle")
    f.path(f"M{rx + W / 2},{Y + H} C{rx + W / 2},{Y + H + 60} {fx_ + W / 2},{Y + H + 60} {fx_ + W / 2},{Y + H + 4}", SIG, 2, red=True, dash="6 5")
    f.text((rx + fx_) / 2 + W / 2, Y + H + 74, "reading does not match the intent: fix the spec, not the proof", 13, SIG, MONO, anchor="middle")

    # the agent at run time
    ay = 610
    f.box(60, ay, 1680, 160, RULE, "#111815")
    f.text(84, ay + 40, "At run time", 22, INK, SANS, 700)
    f.lines(84, ay + 74, ["The agent never executes the words directly.", "It asks the cache first."], 16, DIM)
    cols = [
        (520, "hit", OK, ["ratified, unexpired, unchallenged", "run the verified function"]),
        (930, "miss", INK, ["no entry for these words", "compile, then wait for ratification"]),
        (1340, "refused", SIG, ["checked only, expired, challenged", "or overturned: escalate to a jury"]),
    ]
    for x, label, c, rows in cols:
        f.text(x, ay + 50, "get(intent) → " + label, 18, c, MONO, 700)
        f.lines(x, ay + 84, rows, 15, DIM)
    f.save("pipeline")


def two_agents():
    f = Fig(1800, 980)
    f.text(60, 70, "Two kinds of agents, and the bridge between them", 34, INK, SANS, 700)
    f.text(60, 108, "Agents either run code (judgment already written down) or turn language into code on the fly. GFVC makes the second produce something the first can trust.", 19, DIM)

    def panel(x, title, kicker, rows, good, bad, demo):
        w, y = 800, 160
        f.box(x, y, w, 470)
        f.text(x + 28, y + 46, kicker, 14, SIG, MONO, 700)
        f.text(x + 28, y + 84, title, 28, INK, SANS, 700)
        f.lines(x + 28, y + 124, rows, 17, DIM)
        f.box(x + 28, y + 220, w - 56, 64, RULE, BG)
        f.text(x + 48, y + 260, demo, 16, INK, MONO)
        f.text(x + 28, y + 330, "Strong at", 15, OK, MONO, 700)
        f.lines(x + 28, y + 358, good, 16, INK)
        f.text(x + 420, y + 330, "Breaks on", 15, SIG, MONO, 700)
        f.lines(x + 420, y + 358, bad, 16, INK)

    panel(60, "Agents that run code", "JUDGMENT AS CODE",
          ["Skills, tools, policies, cached functions.", "The decision was made once, written down,", "and is replayed every time."],
          ["the same answer every time", "fast and cheap to run", "easy to audit line by line"],
          ["who checked it matches the rule?", "frozen judgment goes stale", "code drifts from the words"],
          "allow(reserves, payment) → Bool")
    panel(940, "Agents that compile language", "LANGUAGE INTO CODE",
          ["Read a constitution, a policy, a prompt.", "Decide what it means for this case,", "often by writing code on the spot."],
          ["new situations, no prewritten rule", "reads the rule as people wrote it", "updates when the words change"],
          ["different output each run", "prompt injection in the context", "plausible code that is wrong"],
          "\"no payment over 5% without a vote\"")

    # bridge
    by = 680
    f.box(60, by, 1680, 250, SIG, "#1a1311", 2)
    f.text(88, by + 44, "THE BRIDGE: GFVC", 15, SIG, MONO, 700)
    f.text(88, by + 82, "Inference prompt  →  compile + prove + ratify  →  inference program", 26, INK, SANS, 700)
    steps = [
        (88, "Inference prompt", ["The words, stored on chain.", "A jury reads them each time", "it rules. Slow, flexible."]),
        (520, "GFVC", ["Lean proves the code meets a", "spec; a person ratifies that", "the spec means the words."]),
        (952, "Inference program", ["Verified code in the cache,", "committed on chain by hash.", "Fast, repeatable, checkable."]),
        (1384, "Back to the jury", ["Miss, expiry or challenge", "falls back to the prompt.", "The words always win."]),
    ]
    for i, (x, t, rows) in enumerate(steps):
        f.text(x, by + 130, t, 19, INK if i != 1 else SIG, SANS, 700)
        f.lines(x, by + 160, rows, 15, DIM)
        if i < 3:
            f.line(x + 380, by + 124, x + 420, by + 124)
    f.save("two-agents")


def storage():
    f = Fig(1800, 760)
    f.text(60, 70, "What goes on Solana, and what does not", 34, INK, SANS, 700)
    f.text(60, 108, "Verify the code against a spec; ratify the spec against the words. The chain commits to all three and stores none of the heavy parts.", 19, DIM)

    cols = [
        (60, "ON CHAIN", "Inference program account", INK, [
            "the intent (or its hash): the rule",
            "GFVC record, 250 bytes:",
            "  intent, spec, impl, proof hashes",
            "  toolchain hash",
            "  ratification hash",
            "  checked_at, expires_at",
            "  challenge window",
            "  bundle hash (the pointer)",
        ]),
        (640, "OFF CHAIN, PINNED BY HASH", "The bundle", INK, [
            "intent.md",
            "artifact.lean: spec, impl, proof",
            "gfvc.json manifest",
            "the spec reading",
            "ratify / challenge / resolve log",
            "",
            "Anyone can fetch it and re-run",
            "the Lean kernel to check the claim.",
        ]),
        (1220, "OPTIONAL", "A zk receipt", DIM, [
            "a zkVM proof that a Lean kernel",
            "accepted this bundle",
            "",
            "lets a program check the claim",
            "without running Lean itself",
            "",
            "research: not built here",
            "",
        ]),
    ]
    for x, kicker, title, c, rows in cols:
        dash = "8 6" if kicker == "OPTIONAL" else None
        f.box(x, 160, 520, 440, RULE, SUNK, 2, dash)
        f.text(x + 28, 202, kicker, 14, SIG, MONO, 700)
        f.text(x + 28, 240, title, 26, c, SANS, 700)
        f.lines(x + 28, 290, rows, 16, DIM if kicker == "OPTIONAL" else INK, MONO, 30)
    f.line(580, 380, 636, 380)
    f.line(1160, 380, 1216, 380, dash="6 5")
    f.text(608, 366, "hash", 13, DIM, MONO, anchor="middle")
    f.text(1188, 366, "attests", 13, DIM, MONO, anchor="middle")

    f.text(60, 660, "Why not store the proof on chain?", 20, INK, SANS, 700)
    f.lines(60, 692, ["A Lean proof and the kernel that checks it are far larger than a transaction, and a stored proof is only worth something if someone",
                      "can re-check it. The chain holds the commitment; the bundle holds the evidence; a challenge window lets anyone dispute it."], 16, DIM)
    f.save("storage")


def economics():
    f = Fig(1800, 900)
    f.text(60, 70, "What a decision costs: a model, a jury, or verified code", 34, INK, SANS, 700)
    f.text(60, 108, "Measured: Lean timings on one machine (Lean 4.36.0, x86_64). Modeled: model and chain costs, from list prices. Not yet measured: a model formalizing these rules end to end.", 18, DIM)

    cols = [
        ("JUST DO IT", "One model decides", INK, [
            ("cost", "~$0.05 per decision", "modeled"),
            ("time", "5 to 15 s per decision", "modeled"),
            ("same answer twice", "not guaranteed", ""),
            ("proof", "none", ""),
            ("paid", "every time", ""),
        ]),
        ("ASK A JURY", "Inference prompt, 5 jurors", INK, [
            ("cost", "~$0.25 per decision", "modeled"),
            ("time", "10 to 30 s per decision", "modeled"),
            ("same answer twice", "agreement bar, not identity", ""),
            ("proof", "signed votes, no logic proof", ""),
            ("paid", "every time", ""),
        ]),
        ("COMPILE ONCE", "GFVC: formalize, check, ratify", SIG, [
            ("cost", "~$0.15 per attempt; $0.50 to $10", "modeled"),
            ("time", "minutes, plus a person's review", "modeled"),
            ("kernel", "0.22 to 0.33 s per check", "measured"),
            ("chain", "0.0019 SOL deposit, refundable", "list rate"),
            ("paid", "once per rule, per expiry", ""),
        ]),
        ("CACHE HIT", "Run the verified function", OK, [
            ("cost", "$0 in model calls", ""),
            ("time", "~3 ns per call, compiled", "measured"),
            ("prototype", "0.27 s via a lean process", "measured"),
            ("same answer twice", "yes, by construction", ""),
            ("proof", "meets the ratified spec", ""),
        ]),
    ]
    W, X0, GAP, Y = 405, 60, 20, 160
    for i, (kicker, title, kc, rows) in enumerate(cols):
        x = X0 + i * (W + GAP)
        f.box(x, Y, W, 470, SIG if kicker == "CACHE HIT" else RULE, SUNK, 2)
        f.text(x + 24, Y + 40, kicker, 14, kc, MONO, 700)
        f.text(x + 24, Y + 76, title, 22, INK, SANS, 700)
        for j, (k, v, lab) in enumerate(rows):
            yy = Y + 130 + j * 66
            f.text(x + 24, yy, k, 13, DIM, MONO)
            f.text(x + 24, yy + 26, v, 17, INK, SANS)
            if lab:
                f.text(x + W - 24, yy, lab, 12, OK if lab == "measured" else DIM, MONO, anchor="end")

    by = 680
    f.text(60, by, "Break-even", 22, INK, SANS, 700)
    f.lines(60, by + 34, [
        "A $0.50 compile pays for itself after about 10 decisions a single model would have made; a $10 compile after about 200 (modeled).",
        "After that every call is free of model cost and gives the same answer. What is never free: reading the inputs (reserves, signers, prices)",
        "from the chain, and re-compiling when the words change, the entry expires, or a challenge succeeds.",
    ], 17, DIM)
    f.text(60, by + 160, "Sources: Opus 5.5 list price $4 in / $20 out per million tokens; Solana rent (128 + 250 bytes) x 5,080 lamports per byte; Verina proof success rates.", 14, DIM, MONO)
    f.save("economics")


if __name__ == "__main__":
    pipeline()
    two_agents()
    storage()
    economics()
    print("ok")

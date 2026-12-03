import math, subprocess, sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from draw import Fig, INK, DIM, RULE, SIG, OK, SANS, MONO

W, H = 1600, 900
f = Fig(W, H)
f.parts[0] = f'<rect width="{W}" height="{H}" fill="#121714"/>'
f.text(60, 78, "Proving code is getting cheaper, and the code is getting bigger", 38, INK, SANS, 700)
f.text(60, 116, "Generative formal verification: models write the proofs, a small kernel checks them.", 19, DIM)

def panel(x0, x1, top, title, sub, rows, lo, hi, ticks, fmt):
    f.text(x0, top, title, 24, INK, SANS, 700)
    f.text(x0, top + 28, sub, 15, DIM)
    gx0, gx1 = x0, x1 - 170
    def X(v): return gx0 + (math.log10(v) - lo) / (hi - lo) * (gx1 - gx0)
    y0 = top + 66
    rh = 162
    for t in ticks:
        x = X(t)
        f.line(x, y0 + 40, x, y0 + rh * len(rows) - 40, RULE, 1, arrow=False)
        f.text(x, y0 + rh * len(rows) - 16, fmt(t), 14, DIM, MONO, anchor="middle")
    for i, (yr, name, l1, l2, v, rng, label, c) in enumerate(rows):
        y = y0 + i * rh
        f.text(x0, y + 18, yr, 15, SIG if c == SIG else DIM, MONO, 700)
        f.text(x0 + 56, y + 18, name, 19, INK, SANS, 700)
        f.text(x0 + 56, y + 42, l1 + ", " + l2, 14, DIM)
        by = y + 60
        f.box(gx0, by, X(v) - gx0, 40, c, c, 0)
        if rng:
            m = by + 20
            f.line(X(rng[0]), m, X(rng[1]), m, INK, 3, arrow=False)
            for e in rng:
                f.line(X(e), m - 10, X(e), m + 10, INK, 3, arrow=False)
        lx = max(X(v), X(rng[1]) if rng else 0) + 12
        f.text(lx, by + 28, label, 18, INK, MONO, 700)

# Left: cost per line of code verified (falls)
panel(60, 760, 190, "Cost per line of code verified", "US dollars, log scale. Lower is better.",
      [
        ("2009", "seL4 kernel, by people", "8,700 lines of C", "published estimate", 500, (350, 700), "$350 to $700", "#e2e8e2"),
        ("2026", "SymCrypt in Lean, by agents", "Rust cryptography", "authors' estimate", 3, None, "a few dollars", SIG),
        ("2026", "GFVC policy rules", "48-line rule, spec and proof", "modeled, $0.50 to $10 a rule", 0.08, (0.01, 0.21), "1 to 21 cents", SIG),
      ], -2, 3, [0.01, 0.1, 1, 10, 100, 1000], lambda t: f"${t:,.0f}" if t >= 1 else f"${t:.2f}")

# Right: size of code verified, and how long it took (grows)
panel(860, 1540, 190, "Size of code verified", "Log scale. Higher is better. Time and team under each.",
      [
        ("2009", "seL4 kernel", "8,700 lines of C", "~25 person-years", 8700, None, "8,700 lines", "#e2e8e2"),
        ("2026", "CompCert in Lean", "149,038-line Rocq development", "~6 weeks, 1 person + agents", 149038, None, "149,038", SIG),
        ("2026", "Signal machine code", "libsignal on AArch64", "4 weeks, 5 people + agents", 140000, None, "140,000 instr.", SIG),
      ], 3, 6, [1000, 10000, 100000, 1000000], lambda t: f"{t:,}")

f.text(60, 840, "Not like for like: seL4 is a whole kernel; the SymCrypt and GFVC figures are estimates for smaller units. Speed is not assurance: every", 14, DIM, MONO)
f.text(60, 864, "result rests on specs people reviewed. Sources: Klein et al. (seL4), arXiv 2609.15648 (SymCrypt), arXiv 2611.21084, Google DeepMind; GFVC modeled.", 14, DIM, MONO)
out = os.path.join(os.path.dirname(os.path.abspath(__file__)), "cost-over-time")
open(out + ".svg", "w").write(f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}">' + "".join(f.parts) + "</svg>")
subprocess.run(["rsvg-convert", "-w", "3200", out + ".svg", "-o", out + ".png"], check=True)
print("ok")

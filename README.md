<p align="center">
  <img src="assets/logo.png" alt="GFVC: Verafy Generative Formal Verification Compiler" width="820">
</p>

<p align="center">
  <b>Compile words into code a kernel has proved, cache it, and commit it on Solana.</b><br>
  A Verafy research project. Prototype: not audited, no token, sends no transactions.
</p>

---

## Why this exists

Formal verification has always been the strongest guarantee software can carry: a proof, checked by a machine, that code does what a specification says for every input. It has also been slow and expensive. Specialists write specs and proofs by hand, so it has been reserved for chips, kernels, and the handful of smart contracts that hold enough money to justify it.

Two things changed. Models now write Lean, Dafny and Verus well enough to generate a spec, an implementation and a proof together, and a small trusted kernel can check the result without trusting the model at all. At the same time, agents moved on chain. They read a treasury policy, a DAO constitution or a bonded agent contract written in plain language and decide what it means, often by writing code on the spot. That code changes from run to run, can be steered by text injected into its context, and carries no evidence that it follows the words it came from.

GFVC joins the two. It takes the words (or code an agent already wrote), compiles them into Lean, has the Lean kernel check the proof, has a person or a cross-lab jury confirm that the spec means the words, and caches the verified code under the hash of the words. Agents then run that code instead of re-deciding, and Solana holds a 250-byte commitment that anyone can re-check.

This is the compiler behind the essay [Generative Formal Verification for Blockchain Agents](https://www.rexstjohn.com/writing/generative-formal-verification-for-blockchain-agents), and a way to turn the inference prompts in [Verafy Harness](https://github.com/Verafyai/verafyHarness) into inference programs.

## Why now

<p align="center"><img src="assets/cost-over-time.png" alt="Cost per line of code verified falls from $350 to $700 for seL4 in 2009 to a few dollars for agent-written SymCrypt proofs in 2026 and cents for GFVC policy rules (modeled), while the size of verified code grows from 8,700 lines to about 140,000 instructions" width="100%"></p>

The cost of a verified line has fallen by orders of magnitude, and the programs being verified have grown by more than an order of magnitude. Sources:
- seL4: [Klein et al.](https://www.trustworthy.systems/publications/nicta_full_text/4180.pdf) and [Trustworthy Systems](https://trustworthy.systems/projects/OLD/l4.verified/numbers)
- SymCrypt: [Aeneas, Rust and Lean](https://arxiv.org/html/2609.15648)
- CompCert in Lean: [CompCert4Lean](https://arxiv.org/abs/2611.21084)
- Signal: [AlphaProof Code](https://deepmind.google/blog/introducing-alphaproof-code/)
- GFVC: modeled

The comparisons are not like for like, and every result rests on specs people reviewed.

## The pipeline

<p align="center"><img src="assets/pipeline.png" alt="The seven GFVC stages: intent, formalize, kernel, read back, ratify, cache, inscribe" width="100%"></p>

| Stage | What happens | Trusted? |
|---|---|---|
| 1 Intent | The rule in words, hashed. It stays the source of truth. | It is the truth |
| 2 Formalize | Model A writes `@spec`, `@impl` and `@proof` sections in one Lean file, retrying with kernel errors. Optional: hand-written artifacts skip it. | No |
| 3 Kernel | Lean checks the file. GFVC also asks which axioms each theorem uses and refuses `sorry` and anything outside `propext`, `Classical.choice`, `Quot.sound`. | Yes, and it is small |
| 4 Read back | Model B, ideally from another lab, sees **only the spec** and says in English what it requires. It never sees the intent, so it cannot echo it back. | No |
| 5 Ratify | A person or a jury compares the reading with the intent. | Judgment |
| 6 Cache | Content-addressed, keyed by the intent hash, with expiry, challenges and an append-only log. Nothing is served until ratified. | Served only if ratified |
| 7 Inscribe | Prints the on-chain record: hashes, expiry, challenge window, bundle pointer. | A commitment only |

## Quick start

Needs Python 3.10 or later (no packages) and Lean through [elan](https://github.com/leanprover/elan). The repo pins `leanprover/lean4:v4.36.0`.

```bash
curl https://raw.githubusercontent.com/leanprover/elan/master/elan-init.sh -sSf | sh
git clone https://github.com/Verafyai/GFVC && cd GFVC
python3 -m gfvc demo                          # compile, refuse, ratify, serve, run, inscribe
python3 -m unittest discover -s tests -v      # 18 tests
```

```
[1] formalize    artifact.lean present; using it as written
[2] intent       sha256 2bd6bbdd98ee2e2e  "No single payment may exceed 5% of the treasury's reserves..."
[3] kernel       GFVC.TreasuryCap.meets_spec  axioms: propext
[3] kernel       accepted by Lean (version 4.36.0, ...)
[4] reading      (manifest) A payment is allowed exactly when it was approved by a vote, or when
                 twenty times its amount is at most the reserves (that is, it is at most 5% of reserves).
[5] cache        entry 456e9784822a05ab  status checked, not yet served

== an agent asks before ratification
refused: 456e9784822a checked
== ratify
  allow 1000 { amount := 50, approvedByVote := false }  =>  true
  allow 1000 { amount := 51, approvedByVote := false }  =>  false
ratified by demo
== an agent asks again
{ "hit": true, "function": "allow", ... }
== inscribe
GFVC record v1  250 bytes  status=ratified
No transaction sent. This is the layout an inference program would store.
```

To let a model write the Lean, set `ANTHROPIC_API_KEY` (formalize) and `OPENAI_API_KEY` with `GFVC_INFORMALIZE_MODEL` (read back), then `python3 -m gfvc compile <dir>` on a directory that holds only `intent.md`. Without keys those stages say "not configured" and nothing pretends.

### Commands

```
gfvc compile  <dir>                     formalize if needed, kernel, read back, cache
gfvc check    <dir>                     kernel and axiom audit only
gfvc ratify   <entry> --by NAME         accept the reading as meaning the intent
gfvc challenge <entry> --by NAME --reason TEXT
gfvc resolve  <entry> --by NAME --outcome affirm|overturn
gfvc get      <dir | intent text>       what an agent calls before acting: hit, miss or refused
gfvc run      <entry> -- ARGS           run the verified function (ratified entries only)
gfvc ls                                 every entry and its status
gfvc inscribe <entry>                   the on-chain record layout; sends nothing
```

## An artifact

One Lean file, three marked sections, hashed separately so a record can say exactly which spec a proof was checked against.

```lean
-- @spec
structure Payment where
  amount : Nat
  approvedByVote : Bool

def withinCap (reserves : Nat) (p : Payment) : Prop := p.amount * 20 ≤ reserves

def Spec (reserves : Nat) (p : Payment) (allowed : Bool) : Prop :=
  allowed = true ↔ (p.approvedByVote = true ∨ withinCap reserves p)
-- @end

-- @impl
def allow (reserves : Nat) (p : Payment) : Bool :=
  p.approvedByVote || decide (p.amount * 20 ≤ reserves)
-- @end

-- @proof
theorem meets_spec (reserves : Nat) (p : Payment) : Spec reserves p (allow reserves p) := by
  unfold Spec allow withinCap
  simp
-- @end
```

| Example | The words | Theorems |
|---|---|---|
| [`treasury-cap`](examples/treasury-cap) | No single payment over 5% of reserves without a vote | `meets_spec`, `no_large_unvoted_payment` |
| [`signer-quorum`](examples/signer-quorum) | 3 of 5 named signers; a repeated signer counts once | `meets_spec`, `one_signer_never_enough` |
| [`daily-outflow`](examples/daily-outflow) | Never more than the daily limit in total; refused payments do not count | `meets_spec`, `day_total_bounded` |

| Test fixture | What it shows | Result |
|---|---|---|
| `off-by-one` | `<` where the spec says `≤` | Kernel rejects |
| `sorry` | A hole where the proof should be. Lean only warns | GFVC rejects on the axiom audit |
| `custom-axiom` | `axiom trust_me` | GFVC rejects on the axiom audit |
| `spec-drift` | A 50% cap where the words say 5%, proved correctly | **Kernel accepts.** The reading says 50%; unratified, so never served |

The last row is the whole argument for stages 4 and 5.

## Two kinds of agents

<p align="center"><img src="assets/two-agents.png" alt="Agents that run code versus agents that compile language, and GFVC as the bridge from inference prompt to inference program" width="100%"></p>

Some agents run code: skills, tools, cached functions, judgment written down once and replayed. They are fast and repeatable, but nobody has checked that the code still matches the rule it came from. Other agents compile language: they read a policy and decide, often by writing code on the spot. They handle new situations, but give different answers on different runs and can be steered by what is in their context.

In Verafy Harness an **inference prompt** is the words stored on chain, with a jury that reads them every time it rules. GFVC compiles an inference prompt into an **inference program**: verified code that runs directly, committed on chain by hash. A miss, an expiry or a challenge falls back to the prompt and the jury. The words always win.

## Do we verify the code or the prompt?

The code. A prompt has no formal meaning, so there is nothing for a kernel to check it against. What GFVC verifies is that the implementation meets a **formal spec**, and that is a theorem.

The link from the spec to the prompt cannot be proved, only judged. GFVC makes that judgment small, explicit and recorded: a second model reads the spec back without seeing the prompt, a person or a cross-lab jury compares the two, and the ratification is hashed into the record. Recent work measures why this matters: a tool-augmented agent compiled 89.5% of Lean statements but only 60.5% were judged faithful, a 29-point gap ([Zhang et al. 2026](https://arxiv.org/abs/2606.31002)).

So: verify code against spec with a kernel, ratify spec against words with judgment, keep the words as the source of truth.

## What goes on Solana

<p align="center"><img src="assets/storage.png" alt="On chain: the intent and a 250-byte GFVC record. Off chain: the bundle, pinned by hash. Optional: a zk receipt" width="100%"></p>

Should the proof live on chain? No. A Lean proof and the kernel that checks it are far bigger than a transaction, and a stored proof only helps if someone can re-check it. Should the verified cache live on chain? Its **commitment** should:

- **On chain:** the intent (or its hash), and a 250-byte record in an account derived from `["gfvc", intent_hash]`: the hashes of the intent, spec, implementation, proof, toolchain and ratification, `checked_at`, `expires_at`, the challenge window, and the bundle hash. Measured: `gfvc inscribe` prints exactly this layout.
- **Off chain, pinned by hash:** the bundle, holding `intent.md`, `artifact.lean`, the manifest, the reading and the log. Anyone can fetch it and run the kernel again.
- **Optional, not built:** a zkVM receipt that a Lean kernel accepted the bundle, so a program could check the claim without running Lean.

An agent then runs verified code, and anyone can check which words, spec and proof it came from.

## Compiling a constitution

Can a whole constitution, policy or contract be compiled so that if it says to do something a certain way, the agent does? There is precedent: [Catala](https://arxiv.org/abs/2103.03198) translates statutory law into executable code, with its core compilation steps proved correct in F*, and found a bug in an official implementation along the way. Cedar does the same for access policies.

Legal text has a shape (permissions, prohibitions, defaults and exceptions), so the path GFVC is taking is three steps, not one:

1. **Split the document.** Mechanical clauses ("no payment over 5% without a vote") are compiled. Judgment clauses ("act in good faith") stay as words for a jury.
2. **Compile mechanical clauses into a small rule layer first**, shaped like the document (closer to Catala or Cedar than to raw Lean), so the people it governs can read it back and ratify it. Lean proves the code meets those rules.
3. **Make the check the only path to action.** A proof binds an agent only if it cannot act around it, as with the judiciary signer in Verafy Harness, which signs only what passes. Verification without enforcement is advice.

## Where the kernel lives

The Lean kernel is not generated per application. It is one small, generic checker, the same for every rule. What changes per application is the artifact it checks. That makes it a harness component, not a product feature: [`packages/lean`](https://github.com/Verafyai/verafyHarness/tree/main/packages/lean) in Verafy Harness runs the same pinned kernel and axiom audit over the same artifact format, and adds `--spec <hash>` so a harness can hold a proof to the spec a ratification approved. GFVC compiles; every harness can re-check.

```
verafy lean check examples/treasury-cap --spec 2ba7fb48...
```

## What it costs, and how fast

<p align="center"><img src="assets/economics.png" alt="Cost and time per decision: a single model, a jury, compiling once with GFVC, and a cache hit" width="100%"></p>

| | Just do it (one model) | Ask a jury (5 jurors) | Compile once (GFVC) | Cache hit |
|---|---|---|---|---|
| Model cost | ~$0.05 per decision (modeled) | ~$0.25 per decision (modeled) | ~$0.15 per attempt; $0.50 to $10 per rule (modeled) | $0 |
| Time | 5 to 15 s (modeled) | 10 to 30 s (modeled) | minutes, plus a person's review (modeled) | ~3 ns per call compiled (measured) |
| Kernel | none | none | 0.22 to 0.33 s per check (measured) | none |
| Same answer twice | not guaranteed | agreement bar | n/a | yes |
| On chain | none | ruling | 0.0019 SOL refundable deposit (list rate) | an account read |

How the numbers were made:
- Model costs assume Opus 5.5 list prices ($4 in, $20 out per million tokens), ~8K tokens in and 1K out per decision, ~6K in and 6K out per formalize attempt.
- Attempts per rule are the big unknown. Short policy rules like the examples here should take a few attempts. Harder tasks take many: on Verina, the best model proved 3.6% of tasks in one try and 22.2% with 64 rounds of compiler feedback ([Ye et al.](https://arxiv.org/abs/2505.23135)). End-to-end formalization of these examples by a model has **not been measured yet**.
- Rent: (128 + 250 bytes) × 5,080 lamports per byte = 1,920,240 lamports, returned when the account closes.
- Kernel and call timings: measured on one x86_64 machine with Lean 4.36.0. The 3 ns figure is the compiled `allow` function in a loop of one million calls; the prototype's `gfvc run` starts a Lean process and takes about 0.27 s.

**Once it is cached, can an agent just call it again without question?** For the question the proof answers, yes. The theorem covers every input, so a hit needs no re-verification and costs what a function call costs. Four questions remain open by design:
1. **Are the inputs true?** The proof is about `reserves` and `amount`, not about whether an oracle or an account read was manipulated.
2. **Have the words changed?** The cache is keyed by their hash, so new words miss.
3. **Has the entry expired?** It is re-compiled from the words, not trusted forever.
4. **Has someone challenged it?** It is not served until a jury affirms it.

## Deployed programs: a verification registry

Most Solana programs are not formally verified, and nothing on chain links a deployed program to a proof. What exists today:
- **Verified builds.** They link deployed bytecode to source by hash ([Solana docs](https://solana.com/docs/programs/verified-builds)), and the docs say they should not be considered more secure on their own.
- **Audit reports**, as PDFs.
- **Engagements with formal-methods firms.** Certora has verified programs including Squads v4, Jito, Kamino and SPL Token 2022.

Is it worth checking the programs [Fuzzy](https://fuzzy.verafy.ai) scans the same way?

**Does it make a program more secure?** Not by itself. Verifying a deployed program after the fact does not change its code. It does two useful things:
- It finds bugs: a failed proof attempt is often a concrete counterexample, which is a finding for the owner.
- It turns "audited" into a checkable claim about named properties, such as "only the multisig can move vault funds" or "token totals are conserved".

Security improves when a bug is fixed, or when agents and users refuse to touch a program whose claimed properties are missing or have lapsed.

**Is it realistic?** For a narrow set of properties, yes:
- **Cheap and reusable:** generic properties such as authority checks, conservation of balances and no unauthorized close. They are written once as templates and applied to many programs.
- **Expensive:** protocol-specific economics, like what a lending market should do at a given price. That is where most of the cost of a formal verification engagement goes.
- **Not realistic:** full functional correctness of a large program. It is not cheap with or without models.

Three rules a registry would need:
1. **Bind the proof to the deployed bytes.** Prove properties of the program-data hash, through a verified build or a prover that reads sBPF bytecode, or the proof is about different code.
2. **Watch for upgrades.** An upgradeable program can change after any check; the entry lapses on upgrade.
3. **Ratify the properties.** Model-written properties have the same faithfulness gap as model-written specs, so the program's team or a jury ratifies them, exactly like stage 5.

Fuzzy and a registry fit together. The fuzzer finds counterexamples cheaply and proves them with a transaction. Verification runs on the properties that survived and can prove there are no counterexamples at all. This is the next experiment, not built here.

## What formal verification cannot do

- **It cannot tell whether the spec means what you meant.** It proves code meets a spec. See `spec-drift`.
- **It cannot check the world.** Prices, oracles, account contents and other inputs are assumptions of the theorem, not conclusions.
- **It cannot cover what was left out.** A spec that never mentions reentrancy, ordering or fees proves nothing about them.
- **It trusts its toolchain.** That means the kernel, the compiler from Lean to whatever runs, and the build. GFVC records a toolchain hash; it does not verify the toolchain.
- **It is not yet cheap for hard properties.** See the Verina numbers above.
- **It does not stop prompt injection upstream.** It stops injected text from reaching the decision if the decision runs from the cache. Before ratification, a poisoned formalization is caught only if the reading exposes it.

## Research this builds on

| Area | Work |
|---|---|
| Checking untrusted code with a small trusted checker | Necula, [Proof-Carrying Code](https://dl.acm.org/doi/10.1145/263699.263712) (1997) |
| Consistency among code, spec and docstring | Sun et al., [Clover: Closed-Loop Verifiable Code Generation](https://arxiv.org/abs/2310.17807) |
| Benchmarks for code, spec and proof generation in Lean | Ye et al., [Verina](https://arxiv.org/abs/2505.23135) |
| Faithfulness of autoformalization | Zhang et al., [Beyond Compilation](https://arxiv.org/abs/2606.31002); Amrollahi, Lopez, Barrett, [Roundtrip Verification and Repair](https://cs.stanford.edu/~daneshva/publications/roundtrip.pdf); [claimcheck](https://arxiv.org/abs/2610.17358); Poiroux et al., [Reliable Evaluation of Statement Autoformalization](https://arxiv.org/abs/2406.07222) |
| Autoformalization | Wu et al., [Autoformalization with Large Language Models](https://arxiv.org/abs/2205.12615) (2022) |
| Law and policy as code | Merigoux, Chataing, Protzenko, [Catala](https://arxiv.org/abs/2103.03198); [Cedar](https://www.cedarpolicy.com/) |
| Specs for existing programs | [FormalBench](https://arxiv.org/abs/2503.04779); [bimodal spec generation](https://arxiv.org/abs/2610.32053) |
| Lean for production code | [Aeneas](https://github.com/AeneasVerif/aeneas) (Rust to Lean); [Cedar](https://www.cedarpolicy.com/) verified in Lean |
| Solana programs | [Verified builds](https://solana.com/docs/programs/verified-builds); [Certora Solana Prover](https://docs.certora.com/en/latest/docs/solana/index.html); OtterSec, [Formally verifying Solana programs](https://osec.io/blog/2023-01-26-formally-verifying-solana-programs) |
| Skill libraries for agents | Wang et al., [Voyager](https://arxiv.org/abs/2305.16291) |

## Layout

```
gfvc/           the compiler (Python, zero dependencies)
  artifact.py     sections, manifest, hashes
  kernel.py       Lean check, axiom audit, #eval
  models.py       formalize and read back (optional; keys from the environment)
  cache.py        content-addressed cache, ratify, challenge, resolve, expiry, bundles
  inscribe.py     the 250-byte on-chain record layout
  cli.py          the gfvc command
examples/       three rules with intent, artifact and manifest
tests/          18 tests and the four fixtures that must fail or must not be served
assets/         logo and figures (python3 assets/draw.py redraws them)
```

## Status

| Part | State |
|---|---|
| Kernel check, axiom audit, cache, ratify, challenge, expiry, inscribe layout | Works; 18 tests |
| Formalize and read back with real models | Written, not yet run end to end |
| Inference program on Solana storing the record | Layout only; no program, no transactions |
| zk receipt of the Lean kernel | Research |
| Verification registry for deployed programs | Proposed |
| Rule layer between words and Lean; judgment clauses routed to a jury | Next |

MIT licensed. Part of [Verafy](https://verafy.ai).

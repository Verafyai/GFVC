"""Run with: python3 -m unittest discover -s tests -v   (needs lean on PATH via elan)"""

import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = os.path.dirname(HERE)
sys.path.insert(0, REPO)

from gfvc import artifact, inscribe, kernel  # noqa: E402
from gfvc.cache import Cache  # noqa: E402
from gfvc.hashing import sha256_text  # noqa: E402

EXAMPLES = ["treasury-cap", "signer-quorum", "daily-outflow"]


def ex(name):
    return artifact.load(os.path.join(REPO, "examples", name))


def fx(name):
    return artifact.load(os.path.join(HERE, "fixtures", name))


def reading_of(art):
    text = art.manifest["spec_reading"]
    return {"text": text, "source": "manifest", "hash": sha256_text(text)}


class KernelAccepts(unittest.TestCase):
    def test_examples_are_proved(self):
        for name in EXAMPLES:
            with self.subTest(example=name):
                res = kernel.check(ex(name), REPO)
                self.assertTrue(res.ok, res.errors + [res.output])
                for thm, axioms in res.axioms.items():
                    self.assertTrue(set(axioms) <= kernel.STANDARD_AXIOMS, (thm, axioms))


class KernelRejects(unittest.TestCase):
    def test_off_by_one_implementation(self):
        res = kernel.check(fx("off-by-one"), REPO)
        self.assertFalse(res.ok)
        self.assertIn("Lean rejected the file", res.errors)

    def test_sorry_is_not_a_proof(self):
        res = kernel.check(fx("sorry"), REPO)
        self.assertFalse(res.ok)
        self.assertTrue(any("sorry" in e for e in res.errors), res.errors)

    def test_custom_axiom_is_refused(self):
        res = kernel.check(fx("custom-axiom"), REPO)
        self.assertFalse(res.ok)
        self.assertTrue(any("trust_me" in e for e in res.errors), res.errors)

    def test_missing_section(self):
        with self.assertRaises(artifact.ArtifactError):
            artifact.split_sections("-- @spec\ndef x := 1\n-- @end\n")


class SpecDrift(unittest.TestCase):
    """The limit of formal verification, as a test: a valid proof of the wrong rule."""

    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.cache = Cache(self.home)

    def test_kernel_accepts_wrong_spec_but_cache_will_not_serve_it(self):
        drift = fx("spec-drift")
        res = kernel.check(drift, REPO)
        self.assertTrue(res.ok, "Lean should accept a consistent proof of the 50% rule")
        entry = self.cache.put(drift, res, reading_of(drift))
        self.assertIn("50%", entry["reading"]["text"])
        hit, why = self.cache.lookup(drift.intent)
        self.assertIsNone(hit)
        self.assertIn("checked", why)

    def test_drift_changes_the_spec_hash(self):
        self.assertNotEqual(ex("treasury-cap").hashes()["spec"], fx("spec-drift").hashes()["spec"])
        self.assertEqual(ex("treasury-cap").hashes()["intent"], fx("spec-drift").hashes()["intent"])


class CacheLifecycle(unittest.TestCase):
    def setUp(self):
        self.home = tempfile.mkdtemp()
        self.cache = Cache(self.home)
        self.art = ex("treasury-cap")
        self.res = kernel.check(self.art, REPO)
        self.now = 1_800_000_000
        self.entry = self.cache.put(self.art, self.res, reading_of(self.art), now=self.now)

    def test_unratified_is_not_served(self):
        self.assertEqual(self.cache.lookup(self.art.intent, now=self.now)[0], None)

    def test_ratified_is_served(self):
        self.cache.ratify(self.entry["id"], "rex", now=self.now)
        hit, why = self.cache.lookup(self.art.intent, now=self.now + 1)
        self.assertEqual(why, "hit")
        self.assertEqual(hit["id"], self.entry["id"])

    def test_challenge_blocks_until_resolved(self):
        self.cache.ratify(self.entry["id"], "rex", now=self.now)
        self.cache.challenge(self.entry["id"], "auditor", "reserves can be manipulated in-block", now=self.now + 5)
        self.assertIsNone(self.cache.lookup(self.art.intent, now=self.now + 6)[0])
        self.cache.resolve(self.entry["id"], "jury", "affirm", now=self.now + 10)
        self.assertIsNotNone(self.cache.lookup(self.art.intent, now=self.now + 11)[0])

    def test_overturn_is_final_for_that_entry(self):
        self.cache.ratify(self.entry["id"], "rex", now=self.now)
        self.cache.challenge(self.entry["id"], "auditor", "wrong", now=self.now + 5)
        self.cache.resolve(self.entry["id"], "jury", "overturn", now=self.now + 10)
        self.assertEqual(self.cache.status(self.entry, now=self.now + 11), "overturned")
        self.assertIsNone(self.cache.lookup(self.art.intent, now=self.now + 11)[0])

    def test_expired_is_not_served(self):
        self.cache.ratify(self.entry["id"], "rex", now=self.now)
        later = self.entry["expires_at"] + 1
        self.assertEqual(self.cache.status(self.entry, now=later), "expired")
        self.assertIsNone(self.cache.lookup(self.art.intent, now=later)[0])

    def test_different_words_miss(self):
        self.cache.ratify(self.entry["id"], "rex", now=self.now)
        hit, why = self.cache.lookup(self.art.intent.replace("5%", "10%"), now=self.now)
        self.assertIsNone(hit)
        self.assertTrue(why.startswith("miss"))

    def test_log_is_append_only(self):
        self.cache.ratify(self.entry["id"], "rex", now=self.now)
        self.cache.challenge(self.entry["id"], "a", "b", now=self.now + 1)
        rows = self.cache.log(self.entry["id"])
        self.assertEqual([r["kind"] for r in rows], ["ratify", "challenge"])

    def test_cached_code_runs(self):
        lean = self.cache.blob(self.entry["hashes"]["artifact"])
        ok = kernel.evaluate(lean, "GFVC.TreasuryCap", "allow", "1000 { amount := 50, approvedByVote := false }", REPO)
        no = kernel.evaluate(lean, "GFVC.TreasuryCap", "allow", "1000 { amount := 51, approvedByVote := false }", REPO)
        self.assertEqual((ok, no), ("true", "false"))

    def test_inscription_round_trips(self):
        rec = self.cache.ratify(self.entry["id"], "rex", now=self.now)
        bundle_hash, _ = self.cache.bundle(self.entry["id"])
        raw = inscribe.record(self.entry, "ratified", rec["hash"], bundle_hash)
        self.assertEqual(len(raw), inscribe.SIZE)
        back = inscribe.decode(raw)
        self.assertEqual(back["magic"], "GFVC")
        self.assertEqual(back["status"], "ratified")
        self.assertEqual(back["spec_hash"], self.entry["hashes"]["spec"])
        self.assertEqual(back["bundle_hash"], bundle_hash)


class Hashing(unittest.TestCase):
    def test_whitespace_does_not_change_the_intent_hash(self):
        self.assertEqual(sha256_text("a rule.\n"), sha256_text("a rule.   \r\n\n"))

    def test_words_do(self):
        self.assertNotEqual(sha256_text("5% of reserves"), sha256_text("5 percent of reserves"))


if __name__ == "__main__":
    unittest.main()

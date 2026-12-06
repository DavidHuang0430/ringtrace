import unittest
from collections import Counter

from ringtrace.generate import generate


class GenerateTests(unittest.TestCase):
    def test_seeded_and_sized(self):
        a = generate(seed=42, n=2000)
        b = generate(seed=42, n=2000)
        self.assertEqual(len(a), 2000)
        self.assertEqual([e.to_dict() for e in a], [e.to_dict() for e in b])
        c = generate(seed=43, n=2000)
        self.assertNotEqual([e.to_dict() for e in a], [e.to_dict() for e in c])

    def test_rings_and_reuse(self):
        events = generate(seed=42, n=2000)
        rings = {e.ring_id for e in events if e.ring_id}
        self.assertGreaterEqual(len(rings), 5)
        patterns = {e.ring_pattern for e in events if e.ring_pattern}
        self.assertGreaterEqual(len(patterns), 3)
        counts = Counter(e.ring_pattern for e in events if e.is_takeover)
        for pat, n in counts.items():
            self.assertGreaterEqual(n, 2, f"{pat} should be reused")
        for ring in rings:
            rows = [e for e in events if e.ring_id == ring]
            self.assertTrue(any(e.is_takeover for e in rows), ring)
            self.assertTrue(all(e.label == "attack" for e in rows), ring)
        self.assertGreater(sum(1 for e in events if e.label == "benign"), 1800)
        ids = [e.id for e in events]
        self.assertEqual(ids, sorted(ids))
        self.assertEqual(len(set(ids)), 2000)


if __name__ == "__main__":
    unittest.main()

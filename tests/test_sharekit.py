import copy
import json
from pathlib import Path
from fractions import Fraction
import random
import subprocess
import sys
import tempfile
import unittest

from household_sharekit import allocate, replay, shareable


class ShareKitTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(Path("examples/fictional-group.json").read_text())

    def test_example(self):
        self.assertEqual(replay(self.data)["balances_minor"], {"A": 167, "B": 266, "C": -433})

    def test_before_reimbursement(self):
        self.data["events"].pop()
        self.assertEqual(replay(self.data)["balances_minor"], {"A": 467, "B": 266, "C": -733})

    def test_tie(self):
        self.assertEqual(allocate(1001, {"C": 1, "B": 1, "A": 1}), {"A": 334, "B": 334, "C": 333})

    def test_unequal(self):
        self.assertEqual(allocate(7, {"A": 2, "B": 3}), {"A": 3, "B": 4})

    def test_small(self):
        self.assertEqual(allocate(1, {"A": 1, "B": 1}), {"A": 1, "B": 0})

    def test_max(self):
        self.assertEqual(allocate(10**15, {"A": 10**9}), {"A": 10**15})

    def test_weight_bounds(self):
        for w in [0, -1, 1.5, True, 10**9+1]:
            with self.subTest(w=w), self.assertRaises(ValueError):
                allocate(10, {"A": w})

    def test_amount_bounds(self):
        for a in [0, -1, True, 1.5, 10**15+1]:
            with self.subTest(a=a), self.assertRaises(ValueError):
                allocate(a, {"A": 1})

    def test_empty_split(self):
        with self.assertRaises(ValueError):
            allocate(1, {})

    def test_oracle(self):
        rnd = random.Random(923)
        for _ in range(1000):
            weights = {str(i): rnd.randrange(1, 10**5) for i in range(rnd.randrange(1, 25))}
            a = rnd.randrange(1, 10**12)
            exact = {k: Fraction(a*v, sum(weights.values())) for k,v in weights.items()}
            floor = {k: int(v) for k,v in exact.items()}
            for k in sorted(exact, key=lambda k: (floor[k]-exact[k], k))[:a-sum(floor.values())]:
                floor[k] += 1
            self.assertEqual(allocate(a, weights), floor)
            self.assertEqual(sum(floor.values()), a)

    def test_unknown_member(self):
        self.data["events"][0]["weights"]["Z"] = 1
        with self.assertRaises(ValueError):
            replay(self.data)

    def test_unknown_payer(self):
        self.data["events"][0]["payer"] = "Z"
        with self.assertRaises(ValueError):
            replay(self.data)

    def test_duplicate_event_exact(self):
        self.data["events"].append(copy.deepcopy(self.data["events"][0]))
        with self.assertRaises(ValueError):
            replay(self.data)

    def test_duplicate_member(self):
        self.data["members"].append("A")
        with self.assertRaises(ValueError):
            replay(self.data)

    def test_currency_mismatch(self):
        self.data["events"][1]["currency"] = "USD"
        with self.assertRaises(ValueError):
            replay(self.data)

    def test_currency_shape(self):
        self.data["currency"] = "inr"
        with self.assertRaises(ValueError):
            replay(self.data)

    def test_overpay(self):
        self.data["events"][2]["amount_minor"] = 468
        with self.assertRaises(ValueError):
            replay(self.data)

    def test_wrong_direction(self):
        self.data["events"][2].update(sender="A", recipient="C")
        with self.assertRaises(ValueError):
            replay(self.data)

    def test_self_reimburse(self):
        self.data["events"][2]["recipient"] = "C"
        with self.assertRaises(ValueError):
            replay(self.data)

    def test_unknown_field(self):
        self.data["events"][1]["note"] = "hidden"
        with self.assertRaises(ValueError):
            replay(self.data)

    def test_shareable(self):
        result = shareable(replay(self.data))
        self.assertEqual(result, {"currency": "INR", "balances_minor": [
            {"position": 1, "net_minor": 167}, {"position": 2, "net_minor": 266},
            {"position": 3, "net_minor": -433}], "payment_authorized": False})

    def test_no_mutation(self):
        old = copy.deepcopy(self.data)
        replay(self.data)
        self.assertEqual(self.data, old)

    def cli(self, raw, *args):
        with tempfile.TemporaryDirectory() as td:
            path = Path(td)/"test.json"
            path.write_text(raw)
            return subprocess.run([sys.executable, "-m", "household_sharekit", str(path), *args],
                                  text=True, capture_output=True)

    def test_cli(self):
        r = self.cli(json.dumps(self.data), "--shareable")
        self.assertEqual(r.returncode, 0)
        self.assertEqual(json.loads(r.stdout), shareable(replay(self.data)))

    def test_cli_duplicate(self):
        r = self.cli('{"currency":"INR","currency":"USD","members":[],"events":[]}')
        self.assertEqual((r.returncode, r.stdout), (2, ""))

    def test_cli_nan(self):
        r = self.cli('{"currency":NaN,"members":[],"events":[]}')
        self.assertEqual((r.returncode, r.stdout), (2, ""))

    def test_cli_failure_no_partial_output(self):
        self.data["events"][-1]["amount_minor"] = 100000
        r = self.cli(json.dumps(self.data))
        self.assertEqual((r.returncode, r.stdout), (2, ""))


if __name__ == "__main__":
    unittest.main()

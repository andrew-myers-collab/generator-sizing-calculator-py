import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from gensizing import (amps_at, load_sample, safety_text, total_load,
                       validate_item, verdict)

ROOT = Path(__file__).resolve().parent.parent
GOLDEN = ROOT / "golden"


def it(id, r, s, qty=1, **extra):
    d = {"id": id, "name": id, "runningW": r, "startingW": s, "qty": qty}
    d.update(extra)
    return d


def evaluate(case):
    """Build the same result structure as the golden files."""
    items = case["items"]
    volts = case.get("volts", 120)
    total = total_load(items)
    res = {"invalid": [], "total": total,
           "runningA": amps_at(total["runningW"], volts),
           "peakA": amps_at(total["peakW"], volts), "verdicts": []}
    for i, x in enumerate(items):
        v = validate_item(x)
        if not v["ok"]:
            res["invalid"].append({"index": i, "errors": v["errors"]})
    for h in case.get("headrooms", [None]):
        for g in case["generators"]:
            try:
                v = verdict(total, g) if h is None else verdict(total, g, h)
                res["verdicts"].append(dict(generator=g["name"], headroom=h, **v))
            except ValueError:
                res["verdicts"].append({"generator": g["name"], "headroom": h,
                                        "error": "RangeError"})
    res["safety"] = safety_text()
    return res


def golden(name):
    case = json.loads((GOLDEN / (name + ".input.json")).read_text(encoding="utf-8"))
    want = json.loads((GOLDEN / (name + ".expected.json")).read_text(encoding="utf-8"))
    return evaluate(case), want


def run_cli(*args):
    return subprocess.run([sys.executable, "-m", "gensizing", *args], cwd=ROOT,
                          capture_output=True, text=True, encoding="utf-8")


class GoldenTests(unittest.TestCase):
    def check(self, name):
        got, want = golden(name)
        self.assertEqual(got, want)

    def test_golden_clean(self):
        self.check("clean")

    def test_golden_defects(self):
        self.check("defects")

    def test_golden_edge_empty(self):
        self.check("edge_empty")

    def test_golden_edge_tight(self):
        self.check("edge_tight")

    def test_golden_edge_small(self):
        self.check("edge_small")

    def test_golden_edge_headroom_bad(self):
        self.check("edge_headroom_bad")

    def test_golden_demo_text(self):
        r = run_cli("demo")
        want = (GOLDEN / "demo.expected.txt").read_text(encoding="utf-8")
        self.assertEqual(r.stdout.replace("\r\n", "\n"), want.replace("\r\n", "\n"))


class TotalTests(unittest.TestCase):
    def test_one_item(self):
        self.assertEqual(total_load([it("a", 700, 2200)]),
                         {"runningW": 700, "startingW": 2200, "peakW": 2200, "surgeItem": "a"})

    def test_qty_multiplies_running_not_surge(self):
        t = total_load([it("a", 100, 300, 3)])
        self.assertEqual((t["runningW"], t["peakW"]), (300, 500))

    def test_surge_is_largest_not_sum(self):
        t = total_load([it("a", 100, 400), it("b", 100, 600)])
        self.assertEqual(t["peakW"], 700)
        self.assertEqual(t["surgeItem"], "b")

    def test_empty(self):
        self.assertEqual(total_load([]),
                         {"runningW": 0, "startingW": 0, "peakW": 0, "surgeItem": None})

    def test_no_surge_for_plain_load(self):
        t = total_load([it("a", 500, 500)])
        self.assertEqual((t["peakW"], t["surgeItem"]), (500, None))

    def test_equal_surges_pick_first(self):
        self.assertEqual(total_load([it("a", 100, 300), it("b", 200, 400)])["surgeItem"], "a")

    def test_unticked_ignored(self):
        t = total_load([it("a", 100, 300), it("b", 900, 2000, 1, ticked=False)])
        self.assertEqual((t["runningW"], t["surgeItem"]), (100, "a"))

    def test_invalid_not_counted(self):
        self.assertEqual(total_load([it("a", 100, 100), it("b", 500, 100)])["runningW"], 100)


class VerdictTests(unittest.TestCase):
    TOTAL = {"runningW": 1350, "startingW": 3550, "peakW": 3550, "surgeItem": "Freezer"}

    def test_fit002_ok(self):
        v = verdict(self.TOTAL, {"ratedW": 3500, "startingW": 4375})
        self.assertEqual((v["status"], v["usableW"], v["marginW"], v["reasons"]),
                         ("OK", 2800, 1450, []))

    def test_fit003_tight(self):
        v = verdict({"runningW": 1800, "peakW": 2000}, {"ratedW": 2000, "startingW": 2200})
        self.assertEqual(v["status"], "TIGHT")
        self.assertEqual(v["reasons"], ["running 1800 W is above usable 1600 W (80% of 2000 W)"])

    def test_fit004_too_small_running(self):
        v = verdict({"runningW": 2500, "peakW": 2600}, {"ratedW": 2000, "startingW": 4000})
        self.assertEqual(v["status"], "TOO_SMALL")
        self.assertEqual(v["reasons"], ["running 2500 W is above 2000 W"])

    def test_fit004_too_small_starting(self):
        v = verdict(self.TOTAL, {"ratedW": 2000, "startingW": 2200})
        self.assertEqual(v["reasons"], ["starting 3550 W is above 2200 W"])

    def test_two_reasons_in_order(self):
        v = verdict({"runningW": 2500, "peakW": 5000}, {"ratedW": 2000, "startingW": 2200})
        self.assertEqual(len(v["reasons"]), 2)
        self.assertIn("running", v["reasons"][0])

    def test_fit001_headroom_one_makes_ok(self):
        t, g = {"runningW": 1800, "peakW": 2000}, {"ratedW": 2000, "startingW": 2200}
        self.assertEqual(verdict(t, g, 0.8)["status"], "TIGHT")
        self.assertEqual(verdict(t, g, 1.0)["status"], "OK")

    def test_headroom_out_of_range_raises(self):
        g = {"ratedW": 3500, "startingW": 4375}
        for bad in (0.4, 1.1, True, "0.8", float("nan")):
            with self.assertRaises(ValueError):
                verdict(self.TOTAL, g, bad)

    def test_margin_can_be_negative(self):
        self.assertEqual(verdict(self.TOTAL, {"ratedW": 1000, "startingW": 5000})["marginW"], -550)


class AmpsTests(unittest.TestCase):
    def test_amp001(self):
        self.assertEqual(amps_at(1200), 10.0)
        self.assertEqual(amps_at(1350), 11.3)
        self.assertEqual(amps_at(1000), 8.3)
        self.assertEqual(amps_at(2400, 240), 10.0)


class ValidationTests(unittest.TestCase):
    def codes(self, item):
        return [e[:6] for e in validate_item(item)["errors"]]

    def test_val001(self):
        self.assertEqual(self.codes(it("a", 1, 1, name="  ")), ["VAL001"])
        self.assertEqual(self.codes(None)[0], "VAL001")

    def test_val002(self):
        self.assertIn("VAL002", self.codes(it("a", 20001, 20001)))
        self.assertIn("VAL002", self.codes(it("a", 10.5, 20)))
        self.assertIn("VAL002", self.codes(it("a", -1, 20)))
        self.assertIn("VAL002", self.codes(it("a", True, 20)))

    def test_val003(self):
        self.assertIn("VAL003", self.codes(it("a", 500, 400)))

    def test_val004(self):
        self.assertIn("VAL004", self.codes(it("a", 1, 1, 0)))
        self.assertIn("VAL004", self.codes(it("a", 1, 1, 21)))

    def test_valid_item(self):
        self.assertEqual(validate_item(it("a", 0, 20000, 20)), {"ok": True, "errors": []})

    def test_whole_float_is_accepted(self):
        self.assertTrue(validate_item(it("a", 10.0, 20.0))["ok"])


class SafetyAndSampleTests(unittest.TestCase):
    def test_six_statements_with_sources(self):
        s = safety_text()
        self.assertEqual(len(s), 6)
        for e in s:
            self.assertTrue(e["id"] and e["text"] and e["source"])

    def test_backfeed_and_co(self):
        s = safety_text()
        backfeed = next(e for e in s if "backfeed" in e["text"])
        self.assertIn("never", backfeed["text"].lower())
        self.assertTrue(any("outdoors" in e["text"] for e in s))

    def test_sample_matches_file(self):
        apps = json.loads((ROOT / "samples" / "appliances.json").read_text(encoding="utf-8"))
        self.assertEqual(apps, load_sample())
        self.assertEqual(len(apps), 14)


class DemoTests(unittest.TestCase):
    def test_demo_exits_0(self):
        r = run_cli("demo")
        self.assertEqual(r.returncode, 0)
        self.assertIn("2000/2200 W  TOO_SMALL  starting 3550 W is above 2200 W", r.stdout)
        self.assertIn("SAFETY (6 statements)", r.stdout)

    def test_missing_file_exits_2(self):
        self.assertEqual(run_cli("demo", "no-such-file.json").returncode, 2)

    def test_empty_file_exits_2(self):
        self.assert_bad_file("")

    def test_bad_value_exits_2(self):
        self.assert_bad_file('[{"id":"x","name":"","runningW":1,"startingW":1,"qty":1}]')

    def test_not_a_list_exits_2(self):
        self.assert_bad_file('{"a": 1}')

    def test_wrong_option_exits_2(self):
        self.assertEqual(run_cli("--bogus").returncode, 2)
        self.assertEqual(run_cli().returncode, 2)

    def assert_bad_file(self, text):
        fd, path = tempfile.mkstemp(suffix=".json")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as f:
                f.write(text)
            r = run_cli("demo", path)
        finally:
            os.unlink(path)
        self.assertEqual(r.returncode, 2)
        self.assertIn("Bad sample file", r.stderr)


if __name__ == "__main__":
    unittest.main()

"""Run with python3 -m unittest discover -s tests from the skill directory."""

import json
import subprocess
import sys
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "estimate.py"


def run(*args, data=None):
    return subprocess.run(
        [sys.executable, str(SCRIPT), *args],
        input=json.dumps(data) if data is not None else "",
        capture_output=True, text=True, encoding="utf-8",
    )


class TestEffort(unittest.TestCase):
    def report(self, *args, data=None):
        result = run("--json", *args, data=data)
        self.assertEqual(result.returncode, 0, result.stderr)
        return json.loads(result.stdout)

    def test_baseline_and_project_examples(self):
        examples = [
            ("AN1 API1 DB1 AU1 QA1", "S", [6, 12, 22], 1.50),
            ("AN2 API2 BL1 DB3 DB4 INT1 EV1 EV5 AU2 BE1 QA2", "M", [31, 63, 123], 7.88),
            ("AN2 EV2 EV3 EV5 BL2 DB3 DB4 EV1 EV4 QA2 QA3 PL2", "L", [43, 86, 170], 10.75),
            ("AN1 WEB2=2 WEB10 QA1", "M", [9, 18, 36], 2.25),
            ("AN2 WEB4 API1 NS5 AU1 QA2 QA6", "M", [24, 48, 94], 6.00),
            ("NS8 NS10 QA3", "L", [20, 40, 80], 5.00),
        ]
        for codes, level, hours, base_days in examples:
            with self.subTest(codes=codes):
                result = self.report(*codes.split())
                self.assertEqual(result["level"], level)
                self.assertEqual(result["total"]["hours"], hours)
                self.assertEqual(result["total"]["person_days"][1], base_days)
                totals = [sum(values) for values in zip(*(r["hours"] for r in result["roles"].values()))]
                self.assertEqual(totals, hours)

    def test_web_backend_split_and_configurable_day(self):
        estimate = self.report("WEB4", "API1", "NS5", "DB6", "QA6", "--day", "6")
        self.assertEqual(estimate["roles"]["Backend"]["hours"], [9, 18, 34])
        self.assertEqual(estimate["roles"]["Клиент"]["person_days"], [1, 2, 4])
        self.assertEqual(estimate["roles"]["QA"]["hours"], [3, 6, 12])
        self.assertEqual(estimate["total"]["person_days"][1], 6)

    def test_adjustments_custom_work_and_zero_quantity(self):
        result = self.report("--input", "-", data=[
            "NS10=0",
            {"code": "API1", "unit": "read", "qty": 2},
            {"code": "API1", "unit": "write", "hours": [1, 2.5, 4], "reason": "Analogue"},
            {"code": "X1", "title": "Text", "role": "Editor", "level": "M",
             "hours": [0, 1, 2], "reason": "New content"},
        ])
        self.assertEqual(result["level"], "M")
        self.assertEqual(result["total"]["hours"], [5, 11.5, 18])
        self.assertEqual(result["roles"]["Backend"]["hours"][1], 10.5)
        self.assertEqual(len(result["items"]), 3)

    def test_round_total_once(self):
        result = self.report("AN1", "QA1")
        self.assertEqual(result["roles"]["QA"]["person_days"][0], 0.13)
        self.assertEqual(result["total"]["person_days"][0], 0.25)

    def test_reject_invalid_input_without_partial_totals(self):
        invalid = [
            [], ["API1=0"], ["UNKNOWN9"], ["WEB1=1.2"], ["DB1", "db1"],
            [{"code": "NS1", "qty": -1}], [{"code": "DB1", "qty": True}],
            [{"code": "NS1", "quantity": 5}], [{"code": "WEB1", "hours": [1, 2, 3]}],
            [{"code": "NS1", "hours": [3, 2, 4], "reason": "x"}],
            [{"code": "X1", "title": "Other"}],
        ]
        for data in invalid:
            with self.subTest(data=data):
                result = run("--input", "-", data=data)
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertNotIn("Traceback", result.stderr)
        for day in ("0", "25", "NaN"):
            self.assertEqual(run("QA1", "--day", day).returncode, 2)

    def test_alternatives_are_scoped_to_one_operation(self):
        items = [{"code": "NS2", "unit": "order"}, {"code": "NS3", "unit": "Order"}]
        self.assertEqual(run("--input", "-", data=items).returncode, 2)
        items[1]["unit"] = "invoice"
        self.assertEqual(self.report("--input", "-", data=items)["total"]["hours"], [5, 10, 20])

    def test_markdown(self):
        result = run("API1=3", "DB1")
        self.assertEqual(result.returncode, 0)
        self.assertIn("| **Итого** | 7 | 14 | 22 | 0,88 | 1,75 | 2,75 |", result.stdout)


if __name__ == "__main__":
    unittest.main()

"""Run with python3 -m unittest discover -s tests from the skill directory."""

import json
import subprocess
import sys
import tempfile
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

    def test_engineering_examples(self):
        examples = [
            ("LOG1=2 OTEL1 OTEL4", [7, 14, 28], [0.88, 1.75, 3.50]),
            ("UT3 UT1=3 UT2=2", [11, 22, 44], [1.38, 2.75, 5.50]),
            ("SDK2=2 SDK4 LIB1", [16, 32, 64], [2, 4, 8]),
        ]
        for codes, hours, days in examples:
            with self.subTest(codes=codes):
                result = self.report(*codes.split())
                self.assertEqual(result["catalog_version"], "0.6")
                self.assertEqual(result["level"], "M")
                self.assertEqual(result["total"], {
                    "hours": hours, "person_days": days,
                    "base_hours": hours[1], "base_person_days": days[1],
                })

    def test_scalar_base_values_for_every_summary(self):
        report = self.report("API1=2", "ARCH3", "QA1", "--grade", "senior",
                             "--compare-grades", "--day", "6")
        summaries = [report["total"], report["architecture_impact"],
                     *report["roles"].values(), *report["grade_totals"].values(),
                     *report["grade_comparison"].values()]
        for task in report["subtasks"]:
            summaries.extend([task["total"], *task["grade_comparison"].values()])
        base = report["scenarios"].index("base")
        for summary in summaries:
            for field in ("hours", "person_days"):
                scalar = summary["base_" + field]
                self.assertIn(type(scalar), (int, float))
                self.assertEqual(scalar, summary[field][base])
        self.assertEqual(report["total"]["base_hours"], 14.4)
        self.assertEqual(report["total"]["base_person_days"], 2.4)
        self.assertEqual(report["grade_comparison"]["junior"]["base_hours"], 20)

    def test_scalar_base_uses_unrounded_total_and_middle_by_default(self):
        data = [{"code": "API1", "unit": unit, "hours": [0.5, 1, 4], "reason": "Аналог"}
                for unit in ("orders", "products")]
        report = self.report("--input", "-", data=data)
        self.assertEqual(report["total"]["hours"], [1, 2, 8])
        self.assertEqual(report["total"]["base_hours"], 2)
        self.assertEqual([s["total"]["base_person_days"] for s in report["subtasks"]], [0.13, 0.13])
        self.assertEqual(report["total"]["base_person_days"], 0.25)

    def test_shared_observability_pipeline_counted_once(self):
        result = self.report("LOG2", "LOG3", "OTEL2", "OTEL3", "OTEL5", "PL3")
        self.assertEqual(result["roles"]["Backend"]["hours"], [9, 18, 36])
        self.assertEqual(result["roles"]["Платформа"]["hours"], [7, 14, 28])
        self.assertEqual(result["total"]["hours"], [16, 32, 64])

    def test_technical_work_for_web_client(self):
        items = [
            {"code": code, "role": "Клиент", "reason": "Изменения в веб-клиенте"}
            for code in ("UT2", "LIB2", "SDK1")
        ]
        result = self.report("--input", "-", data=items)
        self.assertEqual(list(result["roles"]), ["Клиент"])
        self.assertEqual(result["total"]["hours"], [8, 16, 32])

    def test_migration_alternatives_require_distinct_units(self):
        for group in (("UT1", "UT2"), ("LIB1", "LIB2", "LIB3"), ("SDK1", "SDK2", "SDK3")):
            for i, code in enumerate(group):
                for other in group[i + 1:]:
                    with self.subTest(first=code, second=other):
                        items = [{"code": code, "unit": "Core"}, {"code": other, "unit": "core"}]
                        failed = run("--input", "-", data=items)
                        self.assertEqual(failed.returncode, 2)
                        self.assertIn("выберите", failed.stderr)
                        self.assertEqual(failed.stdout, "")
        result = self.report("--input", "-", data=[
            {"code": "LIB3", "unit": "shared-client"},
            {"code": "SDK3", "unit": "common"},
            {"code": "SDK2", "unit": "orders"},
            {"code": "SDK4", "unit": "pipeline"},
        ])
        self.assertEqual(result["level"], "L")
        self.assertEqual(result["roles"]["Backend"]["hours"], [26, 52, 104])
        self.assertEqual(result["roles"]["Платформа"]["hours"], [3, 6, 12])

    def test_monitoring_and_database_choices(self):
        examples = [
            ("MON1 PL3", "M", [4, 8, 16]),
            ("MON1 MON2 MON3 MON4", "M", [6, 12, 24]),
            ("SQL3 SQL1", "S", [2, 4, 8]),
            ("SQL2 CF1", "M", [5, 10, 20]),
            ("CF2", "M", [4, 8, 16]),
            ("CF3 DB5", "L", [16, 32, 64]),
        ]
        for codes, level, hours in examples:
            with self.subTest(codes=codes):
                result = self.report(*codes.split())
                self.assertEqual(result["total"]["hours"], hours)
                self.assertEqual(result["level"], level)
                self.assertIsNone(result["architecture_impact"])

    def test_no_duplicated_metrics_scripts_or_migrations(self):
        for first, second in [
            ("MON1", "OTEL3"), ("MON3", "PL3"), ("PL3", "MON4"), ("SQL1", "SQL2"),
            ("DB5", "SQL2"), ("DB4", "CF1"), ("CF2", "DB4"), ("CF3", "DB4"),
            ("CF1", "CF2"), ("CF1", "CF3"), ("CF3", "CF2"), ("SQL1", "CF2"),
        ]:
            with self.subTest(first=first, second=second):
                data = [{"code": first, "unit": "Orders"}, {"code": second, "unit": "orders"}]
                failed = run("--input", "-", data=data)
                self.assertEqual(failed.returncode, 2)
                self.assertIn("выберите", failed.stderr)
                self.assertEqual(failed.stdout, "")
        data = [{"code": "CF1", "unit": "Orders"}, {"code": "DB4", "unit": "Prices"}]
        self.assertEqual(self.report("--input", "-", data=data)["total"]["hours"], [4, 8, 16])

    def test_architecture_impact_is_a_subset_in_all_scenarios(self):
        data = [
            {"code": "BL1", "unit": "Лимит"},
            {"code": "ARCH3", "unit": "Лимиты", "architecture_reason": "Разные типы"},
        ]
        report = self.report("--input", "-", data=data)
        self.assertEqual(report["level"], "M")
        self.assertEqual(report["architecture_impact"]["hours"], [3, 6, 12])
        self.assertEqual(report["total"]["hours"], [4, 9, 17])
        data.append({"code": "EV2", "qty": 2, "architecture_reason": "Два потребителя"})
        report = self.report("--input", "-", "--day", "6", data=data)
        self.assertEqual(report["architecture_impact"]["hours"], [9, 18, 36])
        self.assertEqual(report["architecture_impact"]["person_days"], [1.5, 3, 6])
        self.assertEqual(report["total"]["hours"], [10, 21, 41])
        output = run("--input", "-", data=data).stdout
        self.assertIn("9 / 18 / 36 ч", output)
        self.assertIn("Два потребителя", output)
        data[-1]["architecture_reason"] = " "
        self.assertEqual(run("--input", "-", data=data).returncode, 2)

    def test_design_implementation_and_executor_labels(self):
        report = self.report("ARCH1", "ARCH2", "ARCH4", "SQL2")
        self.assertEqual(report["level"], "L")
        self.assertEqual(report["architecture_impact"]["hours"], [16, 32, 64])
        self.assertEqual(report["total"]["hours"], [19, 38, 76])
        self.assertEqual(report["role_labels"]["Архитектура"], "Архитектор")
        self.assertEqual(report["role_labels"]["БД"], "Разработчик БД")
        data = [{"code": "SQL2", "role": "Backend", "reason": "Готовит команда сервиса"},
                "CF1", {"code": "MON3", "role": "SRE", "reason": "Дежурная команда"}]
        report = self.report("--input", "-", data=data)
        self.assertEqual(report["role_labels"], {"Backend": "Backend-разработчик", "SRE": "SRE"})
        self.assertEqual(report["roles"]["Backend"]["hours"], [5, 10, 20])
        self.assertEqual(report["total"]["hours"], [6, 12, 24])
        output = run("AN1", "WEB4", "QA1", "PL3", "SQL1", "ARCH1", "CF1").stdout
        for label in ("Исполнитель", "Системный аналитик", "Разработчик интерфейса",
                      "Инженер по тестированию", "Инженер платформы", "Разработчик БД",
                      "Архитектор", "Backend-разработчик"):
            self.assertIn(f"| {label} |", output)
        self.assertNotIn("| Роль |", output)

    def test_defaults_are_middle_and_plain_text_independently(self):
        plain = run("API1", "DB1")
        self.assertEqual(plain.returncode, 0)
        self.assertIn("Middle ×1", plain.stdout)
        self.assertIn("| **Итого** | 3 | 6 | 10 |", plain.stdout)
        self.assertNotIn("Junior", plain.stdout)
        self.assertIn("Senior ×0,9", run("API1", "--grade", "Senior").stdout)
        self.assertIn("Middle ×1", run("--input", "-", data=["API1"]).stdout)
        report = self.report("API1", "DB1")
        self.assertEqual(report, self.report("API1", "DB1", "--grade", "middle"))
        self.assertEqual(report["grade"], "middle")
        self.assertEqual(report["grade_factors"], {"junior": 1.25, "middle": 1, "senior": 0.9})
        self.assertEqual(report["total"]["hours"], [3, 6, 10])
        self.assertNotIn("grade_comparison", report)
        self.assertEqual(len(report["subtasks"]), 2)
        self.assertEqual(report["subtasks"][0]["total"]["hours"], [2, 4, 6])

    def test_comparison_matches_three_independent_estimates(self):
        codes = ["API1=2", "DB1=2", "ARCH3", "--day", "6"]
        report = self.report(*codes, "--grade", "all")
        self.assertEqual(report, self.report(*codes, "--compare-grades"))
        self.assertEqual(report["grade"], "middle")
        self.assertEqual(report["total"]["hours"], [9, 18, 32])
        for grade in ("junior", "middle", "senior"):
            single = self.report(*codes, "--grade", grade)
            self.assertEqual(single["total"], report["grade_comparison"][grade])
            self.assertEqual(single["level"], "M")
            self.assertEqual(single["roles"]["Backend"], single["total"])
            self.assertEqual(single["grade_totals"], {grade: single["total"]})
            self.assertEqual(single["architecture_impact"], single["subtasks"][2]["total"])
            for task, alternative in zip(single["subtasks"], report["subtasks"]):
                self.assertEqual(task["total"], alternative["grade_comparison"][grade])
        self.assertEqual(report["grade_comparison"]["junior"]["hours"], [11.25, 22.5, 40])
        self.assertEqual(report["grade_comparison"]["senior"]["hours"], [8.1, 16.2, 28.8])
        self.assertEqual(report["grade_comparison"]["senior"]["person_days"], [1.35, 2.7, 4.8])
        plain = run(*codes, "--compare-grades").stdout
        self.assertIn("Junior ×1,25 | Middle ×1 | Senior ×0,9", plain)
        self.assertIn("**Итого, чел.-дн.**", plain)

    def test_grouped_subtasks_and_fixed_grades(self):
        data = [
            {"code": "API1", "subtask": "Чтение заказа", "unit": "GET /orders/{id}"},
            {"code": "DB1", "subtask": "Чтение заказа", "unit": "Заказ по ключу"},
            {"code": "QA1", "subtask": "Приёмка", "grade": "Middle"},
            {"code": "AN2", "subtask": "Анализ", "qty": 0},
        ]
        report = self.report("--input", "-", "--grade", "senior", "--compare-grades", data=data)
        self.assertEqual([s["name"] for s in report["subtasks"]], ["Чтение заказа", "Приёмка"])
        self.assertEqual(report["grade"], "senior")
        self.assertEqual(report["total"], report["grade_comparison"]["senior"])
        self.assertEqual(report["total"]["hours"], [3.7, 7.4, 13])
        self.assertEqual(report["total"]["person_days"], [0.46, 0.93, 1.63])
        self.assertEqual(report["grade_comparison"]["junior"]["hours"], [4.75, 9.5, 16.5])
        self.assertEqual(report["grade_comparison"]["middle"]["hours"], [4, 8, 14])
        self.assertEqual(report["grade_totals"]["middle"], report["roles"]["QA"])
        self.assertEqual(report["grade_totals"]["senior"], report["subtasks"][0]["total"])
        self.assertTrue(report["items"][2]["grade_fixed"])
        self.assertFalse(report["items"][0]["grade_fixed"])
        for alt in report["subtasks"][1]["grade_comparison"].values():
            self.assertEqual(alt, report["roles"]["QA"])
        plain = run("--input", "-", "--grade", "senior", data=data).stdout
        self.assertIn("| Чтение заказа | 2,7 | 5,4 | 9,0 |", plain)
        self.assertIn("| Грейд исполнителя |", plain)

    def test_custom_hours_are_scaled_once_and_not_rounded_per_unit(self):
        data = [{"code": "API1", "hours": [1, 2.5, 3], "qty": 3, "reason": "Аналог Middle"}]
        report = self.report("--input", "-", "--grade", "JUNIOR", data=data)
        row = report["items"][0]
        self.assertEqual(row["middle_hours"], [1, 2.5, 3])
        self.assertEqual(row["hours"], [1.25, 3.125, 3.75])
        self.assertEqual(row["total_hours"], [3.75, 9.375, 11.25])
        self.assertEqual(report["total"]["hours"], row["total_hours"])
        self.assertEqual(report["total"]["person_days"], [0.47, 1.17, 1.41])

    def test_override_grade_factors_and_reject_invalid_configs(self):
        with tempfile.TemporaryDirectory() as temp:
            file = Path(temp) / "grades.json"
            args = ("API1", "--grade", "all", "--grade-factors", str(file))
            factors = {"junior": 1.4, "middle": 1, "senior": 0.8}
            file.write_text(json.dumps(factors), encoding="utf-8")
            report = self.report(*args)
            self.assertEqual(report["grade_factors"], factors)
            self.assertEqual(report["grade_comparison"]["junior"]["hours"], [2.8, 5.6, 8.4])
            self.assertEqual(report["grade_comparison"]["senior"]["hours"], [1.6, 3.2, 4.8])
            for bad in [{}, [], dict(factors, middle=2), dict(factors, senior=0),
                        dict(factors, junior=-1), dict(factors, senior=True)]:
                file.write_text(json.dumps(bad), encoding="utf-8")
                result = run(*args, "--json")
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")

    def test_grade_is_not_complexity_and_subtasks_do_not_bypass_duplicates(self):
        self.assertEqual(run("API1", "--grade", "L").returncode, 2)
        for data in [
            [{"code": "API1", "grade": "S"}],
            [{"code": "API1", "grade": "all"}],
            [{"code": "API1", "grade": None}],
            [{"code": "API1", "level": "junior", "reason": "x"}],
            [{"code": "API1", "subtask": "  "}],
            [{"code": "DB4", "subtask": "A", "unit": "orders"},
             {"code": "CF1", "subtask": "B", "unit": "orders", "grade": "senior"}],
        ]:
            result = run("--input", "-", "--json", data=data)
            self.assertEqual(result.returncode, 2)
            self.assertEqual(result.stdout, "")

    def test_markdown(self):
        result = run("API1=3", "DB1")
        self.assertEqual(result.returncode, 0)
        self.assertIn("| **Итого** | 7 | 14 | 22 | 0,88 | 1,75 | 2,75 |", result.stdout)


if __name__ == "__main__":
    unittest.main()

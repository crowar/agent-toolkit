#!/usr/bin/env python3
"""Estimate effort by subtask and engineer grade from catalog codes or a JSON list."""

import argparse
import csv
import json
import re
import sys
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from pathlib import Path

CATALOG = Path(__file__).resolve().parents[1] / "references" / "catalog.tsv"
VERSION = "0.6"
LEVELS = ("S", "M", "L")
COLUMNS = ("low", "base", "high")
BASE_INDEX = COLUMNS.index("base")
GRADES = ("junior", "middle", "senior")
GRADE_FILE = CATALOG.with_name("grades.json")
# Keep the existing role keys for JSON clients and show job titles to readers.
ROLE_LABELS = {
    "Анализ": "Системный аналитик",
    "Архитектура": "Архитектор",
    "Backend": "Backend-разработчик",
    "БД": "Разработчик БД",
    "Клиент": "Разработчик интерфейса",
    "Дизайн": "UX/UI-дизайнер",
    "Платформа": "Инженер платформы",
    "QA": "Инженер по тестированию",
}
# Alternatives apply to a single named unit, never across the entire project.
ALTERNATIVES = (
    {"AN1", "AN2"}, {"API1", "API2", "API3"}, {"INT1", "INT2", "INT3"},
    {"QA1", "QA2"}, {"NS2", "NS3", "NS7"}, {"DB5", "NS10"}, {"UI1", "WEB4"},
    {"UT1", "UT2"}, {"LIB1", "LIB2", "LIB3"}, {"SDK1", "SDK2", "SDK3"},
    {"MON1", "OTEL3"}, {"MON3", "PL3"}, {"MON4", "PL3"},
    {"SQL1", "SQL2", "DB5"}, {"DB4", "CF1", "CF2", "CF3"},
    {"SQL1", "SQL2", "CF2"},
)
FIELDS = {"code", "qty", "unit", "hours", "reason", "role", "level", "title",
          "architecture_reason", "subtask", "grade"}


def required(value, label):
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Укажите {label}")
    return value.strip()


def number(value):
    if isinstance(value, bool) or not isinstance(value, (int, float, Decimal)):
        raise ValueError("Нужны числовые значения часов")
    n = Decimal(str(value))
    if not n.is_finite() or n < 0 or n > 10**9 or n != n.quantize(Decimal("0.0001")):
        raise ValueError("Часы должны быть от 0 до 10⁹ с точностью до четырёх знаков")
    return n


def triple(values):
    if not isinstance(values, list) or len(values) != 3:
        raise ValueError("Укажите массив часов [мин., база, макс.]")
    low, base, high = map(number, values)
    if base <= 0 or not low <= base <= high:
        raise ValueError("Требуется 0 ≤ минимум ≤ база ≤ максимум и база > 0")
    return [low, base, high]


def grade_name(value):
    grade = required(value, "грейд исполнителя").casefold()
    if grade not in GRADES:
        raise ValueError("Грейд должен быть junior, middle или senior")
    return grade


def read_factors(path):
    data = json.loads(Path(path).read_text(encoding="utf-8"), parse_float=Decimal)
    if not isinstance(data, dict) or set(data) != set(GRADES):
        raise ValueError("Нужны коэффициенты junior, middle и senior")
    factors = {key: number(data[key]) for key in GRADES}
    if factors["middle"] != 1 or min(factors.values()) <= 0:
        raise ValueError("Коэффициенты должны быть положительными, для Middle требуется 1")
    return factors


def read_catalog():
    catalog = {}
    with CATALOG.open(encoding="utf-8", newline="") as stream:
        for row in csv.DictReader(stream, delimiter="\t"):
            code = required(row["code"], "код")
            if code in catalog or row["level"] not in LEVELS:
                raise ValueError(f"Проверьте код и класс в каталоге для {code}")
            catalog[code] = {
                "title": required(row["title"], "название"),
                "role": required(row["role"], "роль"),
                "level": row["level"],
                "hours": triple([Decimal(row[c]) for c in COLUMNS]),
            }
    return catalog


def item(raw, catalog, default_grade, factors):
    if isinstance(raw, str):
        match = re.fullmatch(r"([A-Za-z]+[0-9]+)(?:=([0-9]+))?", raw.strip())
        if not match:
            raise ValueError("Ожидается код или код=количество, например API1=2")
        raw = {"code": match[1], "qty": int(match[2] or 1)}
    if not isinstance(raw, dict) or raw.keys() - FIELDS:
        raise ValueError("Проверьте поля строки расчёта")
    code = required(raw.get("code"), "код работы").upper()
    qty = raw.get("qty", 1)
    if type(qty) is not int or not 0 <= qty <= 9999:
        raise ValueError(f"{code} — количество должно быть целым от 0 до 9999")
    unit = required(raw["unit"], "объект работы") if "unit" in raw else ""
    reason = required(raw["reason"], "основание") if "reason" in raw else ""
    if code in catalog:
        row = catalog[code].copy()
        if "title" in raw:
            raise ValueError(f"{code} — для уточнения объекта используйте unit")
    elif re.fullmatch(r"X[1-9][0-9]*", code):
        row = {"title": required(raw.get("title"), "название своей работы")}
        if not {"role", "level", "hours"} <= raw.keys():
            raise ValueError(f"{code} — для новой работы нужны role, level, hours")
    else:
        raise ValueError(f"Неизвестный код {code}")
    if {"hours", "level", "role"} & raw.keys() and not reason:
        raise ValueError(f"{code} — укажите reason для новой или изменённой оценки")
    if "hours" in raw:
        row["hours"] = triple(raw["hours"])
    if "level" in raw:
        if raw["level"] not in LEVELS:
            raise ValueError(f"{code} — класс должен быть S, M или L")
        row["level"] = raw["level"]
    if "role" in raw:
        row["role"] = required(raw["role"], "роль")
    if "architecture_reason" in raw:
        row["architecture_reason"] = required(raw["architecture_reason"], "влияние архитектуры")
    label = row["title"] + (f" ({unit})" if unit else "")
    grade = grade_name(raw.get("grade", default_grade))
    row["middle_hours"] = row["hours"]
    row["hours"] = [v * factors[grade] for v in row["middle_hours"]]
    row.update(code=code, qty=qty, unit=unit, reason=reason, grade=grade,
               grade_fixed="grade" in raw, grade_factor=factors[grade],
               subtask=required(raw.get("subtask", label), "название подзадачи"),
               total_hours=[v * qty for v in row["hours"]])
    return row


def calculate(items, day=8, grade="middle", compare=False, factor_file=GRADE_FILE):
    day = number(day)
    if not 0 < day <= 24:
        raise ValueError("Часы в человеко-дне должны быть больше 0 и не больше 24")
    if not isinstance(items, list):
        raise ValueError("Ожидается JSON-массив работ")
    if grade == "all":
        grade, compare = "middle", True
    grade = grade_name(grade)
    factors = read_factors(factor_file)
    catalog = read_catalog()
    rows, roles, subtasks, grades, seen = [], {}, {}, {}, {}
    for index, raw in enumerate(items, 1):
        try:
            row = item(raw, catalog, grade, factors)
        except ValueError as error:
            raise ValueError(f"Строка {index}. {error}") from error
        if not row["qty"]:
            continue
        code, unit = row["code"], row["unit"].casefold()
        codes = seen.setdefault(unit, set())
        if code in codes:
            raise ValueError(f"Повтор {code}. Укажите количество или разные unit")
        if unit:
            for group in ALTERNATIVES:
                if code in group and codes & group:
                    previous = next(iter(codes & group))
                    raise ValueError(f"Для «{unit}» выберите {previous} или {code}")
        codes.add(code)
        rows.append(row)
        roles.setdefault(row["role"], []).append(row)
        subtasks.setdefault(row["subtask"], []).append(row)
        grades.setdefault(row["grade"], []).append(row)
    if not rows:
        raise ValueError("Нет работ с положительным количеством")

    def summary(group, alternative=None):
        hours = [Decimal(0)] * len(COLUMNS)
        for r in group:
            # Fixed assignments stay the same when comparing the other rows.
            amounts = r["total_hours"]
            if alternative and not r["grade_fixed"]:
                amounts = [v * factors[alternative] * r["qty"] for v in r["middle_hours"]]
            hours = [a + b for a, b in zip(hours, amounts)]
        days = [(v / day).quantize(Decimal("0.01"), rounding=ROUND_HALF_UP) for v in hours]
        return {
            "hours": hours, "person_days": days,
            "base_hours": hours[BASE_INDEX], "base_person_days": days[BASE_INDEX],
        }

    def totals(group):
        result = {"total": summary(group)}
        if compare:
            result["grade_comparison"] = {key: summary(group, key) for key in GRADES}
        return result

    architectural = [r for r in rows if r["code"].startswith("ARCH") or r.get("architecture_reason")]
    return {
        "catalog_version": VERSION, "hours_per_day": day, "scenarios": COLUMNS,
        "grade": grade, "grade_factors": factors,
        "grade_totals": {k: summary(v) for k, v in grades.items()},
        "level": max((r["level"] for r in rows), key=LEVELS.index),
        "subtasks": [{"name": name, **totals(group)} for name, group in subtasks.items()],
        "items": rows, "roles": {k: summary(v) for k, v in roles.items()},
        "role_labels": {k: ROLE_LABELS.get(k, k) for k in roles},
        "architecture_impact": summary(architectural) if architectural else None,
        **totals(rows),
    }


def cell(value):
    return " ".join(str(value).splitlines()).replace("|", r"\|")


def markdown(report):
    def values(seq, sep=" | "):
        return sep.join(format(v, "f").replace(".", ",") for v in seq)

    def grade_label(key):
        factor = format(report["grade_factors"][key], "f").replace(".", ",")
        return f"{key.title()} ×{factor}"

    comparison = "grade_comparison" in report
    fixed = any(r["grade_fixed"] for r in report["items"])
    print(f"Каталог {VERSION}, класс {report['level']}, "
          f"{report['hours_per_day']} ч в человеко-дне. Пилотные оценки.\n")
    print(f"Для работ без указанного грейда принят {grade_label(report['grade'])}. "
          "Один человек может совмещать несколько функций.\n")
    extra = " Грейд |" if fixed else ""
    print(f"| Код | Подзадача | Исполнитель |{extra} Класс | Кол-во | Мин., ч | База, ч | Макс., ч |")
    print("|---|---|---|" + ("---|" if fixed else "") + ":---:|---:|---:|---:|---:|")
    for r in report["items"]:
        label = r["title"] + (f" ({r['unit']})" if r["unit"] else "")
        if r["subtask"] != label:
            label = f"{r['subtask']} — {label}"
        extra = f" {grade_label(r['grade'])} |" if fixed else ""
        print(f"| {r['code']} | {cell(label)} | {cell(report['role_labels'][r['role']])} |{extra} {r['level']} "
              f"| {r['qty']} | {values(r['total_hours'])} |")
    if comparison:
        print("\nСравнение грейдов (мин. / база / макс.). Варианты не суммируются.\n")
        if fixed:
            print("Явно заданные грейды отдельных работ сохраняются во всех вариантах.\n")
        print("| Подзадача | " + " | ".join(grade_label(key) for key in GRADES) + " |")
        print("|---|---:|---:|---:|")

        def compare_row(label, group, field):
            cells = [values(group["grade_comparison"][key][field], " / ") for key in GRADES]
            print(f"| {cell(label)} | " + " | ".join(cells) + " |")

        for task in report["subtasks"]:
            compare_row(task["name"] + ", ч", task, "hours")
        compare_row("**Итого, ч**", report, "hours")
        compare_row("**Итого, чел.-дн.**", report, "person_days")
    elif len(report["subtasks"]) < len(report["items"]):
        print("\n| Подзадача | Мин., ч | База, ч | Макс., ч |")
        print("|---|---:|---:|---:|")
        for task in report["subtasks"]:
            print(f"| {cell(task['name'])} | {values(task['total']['hours'])} |")
    if len(report["grade_totals"]) > 1:
        print("\n| Грейд исполнителя | Мин., ч | База, ч | Макс., ч |")
        print("|---|---:|---:|---:|")
        for key, data in report["grade_totals"].items():
            print(f"| {grade_label(key)} | {values(data['hours'])} |")
    print("\n| Исполнитель | Мин., ч | База, ч | Макс., ч | Мин., чел.-дн. | База, чел.-дн. | Макс., чел.-дн. |")
    print("|---|---:|---:|---:|---:|---:|---:|")
    for role, data in [*report["roles"].items(), ("**Итого**", report["total"])]:
        label = report["role_labels"].get(role, role)
        print(f"| {cell(label)} | {values(data['hours'])} | {values(data['person_days'])} |")
    impact = report["architecture_impact"]
    if impact:
        print("\nИз них на работы, обусловленные архитектурой, "
              f"{values(impact['hours'], ' / ')} ч (мин. / база / макс.).")
    print("\nГраницы отражают сценарии одного объёма. Срок и внешние ожидания считаются отдельно.")
    for r in report["items"]:
        if r["reason"] or r.get("architecture_reason"):
            label = f"{r['code']} {cell(r['unit'])}".strip()
            if r["reason"]:
                print(f"\n{label} — {cell(r['reason'])}")
            if r.get("architecture_reason"):
                print(f"\n{label} (архитектура) — {cell(r['architecture_reason'])}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("codes", nargs="*", help="API1=2 DB1 QA1")
    parser.add_argument("--input", help="JSON-файл со списком работ или - для stdin")
    parser.add_argument("--day", default="8", help="Часов в человеко-дне")
    parser.add_argument("--grade", type=str.lower, choices=(*GRADES, "all"), default="middle",
                        help="Грейд по умолчанию. all сравнивает три варианта с итогом Middle")
    parser.add_argument("--compare-grades", action="store_true",
                        help="Сравнить три грейда с сохранением выбранного основного итога")
    parser.add_argument("--grade-factors", type=Path, default=GRADE_FILE,
                        help="JSON-файл коэффициентов Junior, Middle и Senior")
    parser.add_argument("--json", action="store_true", help="Вывести JSON вместо Markdown")
    args = parser.parse_args()
    if args.input is not None and args.codes:
        parser.error("Выберите один источник работ")
    try:
        items = args.codes
        if args.input is not None:
            text = sys.stdin.read() if args.input == "-" else Path(args.input).read_text(encoding="utf-8")
            items = json.loads(text, parse_float=Decimal)
        report = calculate(items, Decimal(args.day), args.grade, args.compare_grades, args.grade_factors)
    except InvalidOperation:
        parser.error("Некорректное числовое значение часов")
    except (ValueError, OSError) as error:
        parser.error(str(error))
    if args.json:
        print(json.dumps(report, ensure_ascii=False, default=float, allow_nan=False, indent=2))
    else:
        markdown(report)


if __name__ == "__main__":
    main()

from datetime import date

import openpyxl
import pytest

from safetyplan.domain import Content, Plan, Rule, Template, expand
from safetyplan.importer import read_v1
from safetyplan.store import Store


def test_template_and_month_round_trip(tmp_path):
    store = Store(tmp_path / "a.db")
    saved = store.save_template(Template(Content("정기 교육", place="교육장"), Rule(frozenset({1}), frozenset({2}))))
    store.replace_month(2022, 8, expand(saved, 2022, 8))
    store.close()
    store = Store(tmp_path / "a.db")
    assert store.templates() == [saved]
    [plan] = store.plans(2022, 8)
    assert (plan.day, plan.content, plan.template_id) == (date(2022, 8, 9), saved.content, saved.id)
    assert store.plans(2022, 9) == []


def test_archived_template_keeps_plans_and_suggestions():
    store = Store(":memory:")
    saved = store.save_template(Template(Content("정기 교육", place="교육장")))
    store.replace_month(2022, 8, expand(saved, 2022, 8))
    store.archive_template(saved.id)
    assert store.templates() == []
    assert len(store.plans(2022, 8)) == 26
    assert store.used_values("place") == ["교육장"]


def v1_book(path, day):
    book = openpyxl.Workbook()
    sheet = book.active
    for row, value in enumerate(["예시"] * 10 + ["MSDS 교육", "교육", "보건관리자", day, day, "08:00", "교육장",
                                                 "신규근로자", "보호구 착용법", "이행"], 1):
        sheet[f"B{row}"] = value
    sheet["C16"] = "10:00"
    book.save(path)


def test_reads_v1_excel(tmp_path):
    v1_book(tmp_path / "a.xlsx", "2022/08/01")
    assert read_v1(tmp_path / "a.xlsx") == [Plan(date(2022, 8, 1), Content(
        "MSDS 교육", "교육", "보건관리자", "08:00", "10:00", "교육장", "신규근로자", "보호구 착용법", "이행"))]


def test_v1_excel_reports_bad_date(tmp_path):
    v1_book(tmp_path / "a.xlsx", "2022.08.01")
    with pytest.raises(ValueError, match="14행"):
        read_v1(tmp_path / "a.xlsx")

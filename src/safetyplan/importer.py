"""v1 엑셀 양식을 읽는다."""

from __future__ import annotations

from datetime import date, datetime
from pathlib import Path

import openpyxl

from .domain import Content, Plan

ROWS_PER_PLAN = 10
FIRST_ROW = 11  # 1~10행은 예시다


def _text(value: object) -> str:
    if value is None:
        return ""
    if hasattr(value, "strftime") and not isinstance(value, (date, datetime)):
        return value.strftime("%H:%M")
    return str(value).strip()


def _day(value: object, row: int) -> date:
    if isinstance(value, datetime):
        return value.date()
    try:
        year, month, number = (int(part) for part in _text(value).split("/"))
        return date(year, month, number)
    except ValueError:
        raise ValueError(f"엑셀 {row}행의 날짜를 읽을 수 없습니다: {_text(value) or '빈 칸'}") from None


def read_v1(path: Path | str) -> list[Plan]:
    sheet = openpyxl.load_workbook(path, data_only=True).active
    plans = []
    row = FIRST_ROW
    while (title := _text(sheet[f"B{row}"].value)):
        cell = lambda offset, column="B": _text(sheet[f"{column}{row + offset}"].value)  # noqa: B023, E731
        plans.append(Plan(_day(sheet[f"B{row + 3}"].value, row + 3), Content(
            title=title, kind=cell(1), trainer=cell(2), start_time=cell(5), end_time=cell(5, "C"),
            place=cell(6), trainee=cell(7), detail=cell(8), executed=cell(9) or "선택",
        )))
        row += ROWS_PER_PLAN
    return plans

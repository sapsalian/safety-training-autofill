"""교육 목록, 달력, 실행 기록을 담는 SQLite 저장소."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict, replace
from datetime import date, datetime
from pathlib import Path

from .domain import Content, Plan, Rule, SiteRecord, Template

SCHEMA = """
CREATE TABLE IF NOT EXISTS templates (
    id INTEGER PRIMARY KEY, content TEXT NOT NULL, rule TEXT NOT NULL,
    archived INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS plans (
    id INTEGER PRIMARY KEY, day TEXT NOT NULL, content TEXT NOT NULL,
    template_id INTEGER REFERENCES templates(id)
);
CREATE INDEX IF NOT EXISTS plans_day ON plans(day);
CREATE TABLE IF NOT EXISTS runs (
    id INTEGER PRIMARY KEY, finished_at TEXT NOT NULL, month TEXT NOT NULL,
    created INTEGER NOT NULL, already INTEGER NOT NULL, failed INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS snapshots (
    month TEXT PRIMARY KEY, read_at TEXT NOT NULL, records TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS settings (name TEXT PRIMARY KEY, value TEXT NOT NULL);
"""


def _dump(value: object) -> str:
    return json.dumps(value, ensure_ascii=False)


def _rule_to_json(rule: Rule) -> str:
    return _dump({
        "weekdays": sorted(rule.weekdays), "weeks": sorted(rule.weeks), "skip_holidays": rule.skip_holidays,
    })


def _rule_from_json(text: str) -> Rule:
    data = json.loads(text)
    return Rule(frozenset(data["weekdays"]), frozenset(data["weeks"]), data["skip_holidays"])


class Store:
    def __init__(self, path: Path | str) -> None:
        if path != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.executescript(SCHEMA)

    def close(self) -> None:
        self.db.close()

    # 교육 목록
    def templates(self, also: set[int] = frozenset()) -> list[Template]:
        """목록에 있는 교육. also에 든 것은 목록에서 지웠어도 함께 돌려준다."""
        rows = self.db.execute("SELECT id, content, rule, archived FROM templates ORDER BY id")
        return [
            Template(Content(**json.loads(c)), _rule_from_json(r), i) for i, c, r, archived in rows
            if not archived or i in also
        ]

    def save_template(self, template: Template) -> Template:
        values = (_dump(asdict(template.content)), _rule_to_json(template.rule))
        with self.db:
            if template.id is None:
                cursor = self.db.execute("INSERT INTO templates (content, rule) VALUES (?, ?)", values)
                return replace(template, id=cursor.lastrowid)
            self.db.execute("UPDATE templates SET content = ?, rule = ? WHERE id = ?", (*values, template.id))
        return template

    def archive_template(self, template_id: int, archived: bool = True) -> None:
        """목록에서만 감춘다. 지난 달력은 그대로 남고, 되돌릴 수 있다."""
        with self.db:
            self.db.execute("UPDATE templates SET archived = ? WHERE id = ?", (int(archived), template_id))

    # 달력
    def plans(self, year: int, month: int) -> list[Plan]:
        rows = self.db.execute(
            "SELECT id, day, content, template_id FROM plans WHERE day LIKE ? ORDER BY day, id",
            (f"{year:04}-{month:02}-%",),
        )
        return [Plan(date.fromisoformat(d), Content(**json.loads(c)), t, i) for i, d, c, t in rows]

    def replace_month(self, year: int, month: int, plans: list[Plan]) -> None:
        with self.db:
            self.db.execute("DELETE FROM plans WHERE day LIKE ?", (f"{year:04}-{month:02}-%",))
            self.db.executemany(
                "INSERT INTO plans (day, content, template_id) VALUES (?, ?, ?)",
                [(p.day.isoformat(), _dump(asdict(p.content)), p.template_id) for p in plans],
            )

    def used_values(self, name: str) -> list[str]:
        """입력 추천에 쓸 예전 값. 목록에서 지운 교육의 값도 포함한다."""
        if name not in Content.__dataclass_fields__:
            raise ValueError(name)
        rows = self.db.execute(
            "SELECT value, COUNT(*) FROM ("
            " SELECT json_extract(content, '$.' || ?) AS value FROM templates"
            " UNION ALL SELECT json_extract(content, '$.' || ?) FROM plans"
            ") WHERE value <> '' GROUP BY value ORDER BY COUNT(*) DESC, value",
            (name, name),
        )
        return [value for value, _ in rows]

    # 마지막으로 읽은 사이트 목록. 다시 접속하지 않아도 무엇이 등록됐는지 보여준다.
    def save_snapshot(self, year: int, month: int, records: list[SiteRecord]) -> None:
        rows = [{**asdict(r), "day": r.day.isoformat()} for r in records]
        with self.db:
            self.db.execute(
                "INSERT OR REPLACE INTO snapshots VALUES (?, ?, ?)",
                (f"{year:04}-{month:02}", datetime.now().isoformat(timespec="seconds"), _dump(rows)),
            )

    def snapshot(self, year: int, month: int) -> tuple[datetime, list[SiteRecord]] | None:
        row = self.db.execute(
            "SELECT read_at, records FROM snapshots WHERE month = ?", (f"{year:04}-{month:02}",)
        ).fetchone()
        if row is None:
            return None
        records = [SiteRecord(**{**r, "day": date.fromisoformat(r["day"])}) for r in json.loads(row[1])]
        return datetime.fromisoformat(row[0]), records

    # 실행 기록과 설정
    def add_run(self, year: int, month: int, created: int, already: int, failed: int) -> None:
        with self.db:
            self.db.execute(
                "INSERT INTO runs (finished_at, month, created, already, failed) VALUES (?, ?, ?, ?, ?)",
                (datetime.now().isoformat(timespec="seconds"), f"{year:04}-{month:02}", created, already, failed),
            )

    def setting(self, name: str, default: str = "") -> str:
        row = self.db.execute("SELECT value FROM settings WHERE name = ?", (name,)).fetchone()
        return row[0] if row else default

    def set_setting(self, name: str, value: str) -> None:
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO settings VALUES (?, ?)", (name, value))

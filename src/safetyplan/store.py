"""보관함, 달력, 실행 기록을 담는 SQLite 저장소."""

from __future__ import annotations

import json
import sqlite3
from dataclasses import asdict, replace
from datetime import date, datetime
from pathlib import Path

from .domain import Content, Plan, Rule, Template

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

    # 보관함
    def templates(self) -> list[Template]:
        rows = self.db.execute("SELECT id, content, rule FROM templates WHERE archived = 0 ORDER BY id")
        return [Template(Content(**json.loads(c)), _rule_from_json(r), i) for i, c, r in rows]

    def save_template(self, template: Template) -> Template:
        values = (_dump(asdict(template.content)), _rule_to_json(template.rule))
        with self.db:
            if template.id is None:
                cursor = self.db.execute("INSERT INTO templates (content, rule) VALUES (?, ?)", values)
                return replace(template, id=cursor.lastrowid)
            self.db.execute("UPDATE templates SET content = ?, rule = ? WHERE id = ?", (*values, template.id))
        return template

    def archive_template(self, template_id: int) -> None:
        """보관함에서만 감춘다. 지난 달력은 그대로 남는다."""
        with self.db:
            self.db.execute("UPDATE templates SET archived = 1 WHERE id = ?", (template_id,))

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
        """입력 추천에 쓸 예전 값. 보관함에서 지운 교육의 값도 포함한다."""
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

    # 실행 기록과 설정
    def add_run(self, year: int, month: int, created: int, already: int, failed: int) -> None:
        with self.db:
            self.db.execute(
                "INSERT INTO runs (finished_at, month, created, already, failed) VALUES (?, ?, ?, ?, ?)",
                (datetime.now().isoformat(timespec="seconds"), f"{year:04}-{month:02}", created, already, failed),
            )

    def last_run(self, year: int, month: int) -> tuple[str, int, int, int] | None:
        return self.db.execute(
            "SELECT finished_at, created, already, failed FROM runs WHERE month = ? ORDER BY id DESC LIMIT 1",
            (f"{year:04}-{month:02}",),
        ).fetchone()

    def setting(self, name: str, default: str = "") -> str:
        row = self.db.execute("SELECT value FROM settings WHERE name = ?", (name,)).fetchone()
        return row[0] if row else default

    def set_setting(self, name: str, value: str) -> None:
        with self.db:
            self.db.execute("INSERT OR REPLACE INTO settings VALUES (?, ?)", (name, value))

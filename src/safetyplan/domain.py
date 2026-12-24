"""교육 계획의 규칙과 비교. 화면, 브라우저, 저장소를 모른다."""

from __future__ import annotations

import calendar
from collections import defaultdict
from dataclasses import dataclass, field, replace
from datetime import date
from enum import Enum

import holidays

WEEKDAYS = "월화수목금토일"


@dataclass(frozen=True)
class Content:
    """사이트 입력 칸 가운데 날짜를 뺀 나머지."""

    title: str
    kind: str = "교육"
    trainer: str = ""
    start_time: str = "08:00"
    end_time: str = "09:00"
    place: str = ""
    trainee: str = ""
    detail: str = ""
    executed: str = "선택"


@dataclass(frozen=True)
class Rule:
    """반복 규칙. weeks가 비어 있으면 매주다."""

    weekdays: frozenset[int] = frozenset(range(6))
    weeks: frozenset[int] = frozenset()
    skip_holidays: bool = True

    def dates(self, year: int, month: int) -> list[date]:
        off = holidays_in(year, month) if self.skip_holidays else {}
        result = []
        for number in range(1, calendar.monthrange(year, month)[1] + 1):
            day = date(year, month, number)
            nth = (number - 1) // 7 + 1  # 그 요일이 이 달에 몇 번째인지
            if day.weekday() in self.weekdays and (not self.weeks or nth in self.weeks) and day not in off:
                result.append(day)
        return result

    def describe(self) -> str:
        if not self.weekdays:
            return "반복 없음"
        days = sorted(self.weekdays)
        if days == list(range(7)):
            text = "매일"
        elif days == list(range(6)):
            text = "월~토"
        elif days == list(range(5)):
            text = "월~금"
        else:
            text = "·".join(WEEKDAYS[d] for d in days)
        if self.weeks:
            text = "·".join(str(w) for w in sorted(self.weeks)) + "번째 " + text
        return text + (", 공휴일 제외" if self.skip_holidays else "")


@dataclass(frozen=True)
class Template:
    """보관함에 남는 교육 하나."""

    content: Content
    rule: Rule = field(default_factory=Rule)
    id: int | None = None


@dataclass(frozen=True)
class Plan:
    """특정 날짜에 놓인 계획 한 건."""

    day: date
    content: Content
    template_id: int | None = None
    id: int | None = None

    @property
    def key(self) -> tuple[date, str, str]:
        return self.day, self.content.start_time, self.content.title


@dataclass(frozen=True)
class SiteRecord:
    """사이트 목록에서 읽은 한 줄. 목록에 안 나오는 칸은 비교하지 않는다."""

    day: date
    title: str
    kind: str
    trainer: str
    start_time: str
    end_time: str
    place: str
    trainee: str

    @property
    def key(self) -> tuple[date, str, str]:
        return self.day, self.start_time, self.title


class State(Enum):
    NEW = "새로 등록"
    SAME = "등록됨"
    DIFFERENT = "내용 다름"
    DUPLICATED = "중복"


COMPARED = {
    "kind": "구분", "trainer": "강사", "end_time": "종료 시간", "place": "장소", "trainee": "대상자",
}


@dataclass(frozen=True)
class Compared:
    plan: Plan
    state: State
    differences: tuple[str, ...] = ()


@dataclass(frozen=True)
class Diff:
    items: tuple[Compared, ...]
    only_on_site: tuple[SiteRecord, ...]

    def with_state(self, state: State) -> list[Compared]:
        return [item for item in self.items if item.state is state]

    @property
    def missing(self) -> list[Plan]:
        return [item.plan for item in self.with_state(State.NEW)]


def holidays_in(year: int, month: int) -> dict[date, str]:
    names = holidays.country_holidays("KR", years=year, language="ko")
    return {day: name for day, name in names.items() if day.month == month}


def expand(template: Template, year: int, month: int) -> list[Plan]:
    return [Plan(day, template.content, template.id) for day in template.rule.dates(year, month)]


def merge(current: list[Plan], added: list[Plan]) -> list[Plan]:
    """이미 달력에 있는 계획은 건드리지 않고 새 계획만 더한다."""
    keys = {plan.key for plan in current}
    result = list(current)
    for plan in added:
        if plan.key not in keys:
            keys.add(plan.key)
            result.append(plan)
    return result


def same_text(left: str, right: str) -> bool:
    """사이트가 공백과 줄바꿈을 다르게 보여줘도 같은 내용으로 본다."""
    return " ".join(left.split()) == " ".join(right.split())


def _site_key(day: date, start_time: str, title: str) -> tuple[date, str, str]:
    return day, start_time.strip(), " ".join(title.split())


def compare(plans: list[Plan], records: list[SiteRecord]) -> Diff:
    """달력의 계획과 사이트의 목록을 맞춰 본다."""
    on_site: dict[tuple, list[SiteRecord]] = defaultdict(list)
    for record in records:
        on_site[_site_key(*record.key)].append(record)

    items = []
    for plan in sorted(plans, key=lambda p: p.key):
        found = on_site.pop(_site_key(*plan.key), [])
        if not found:
            items.append(Compared(plan, State.NEW))
            continue
        wrong = tuple(
            label for name, label in COMPARED.items()
            if not same_text(getattr(plan.content, name), getattr(found[0], name))
        )
        if len(found) > 1:
            items.append(Compared(plan, State.DUPLICATED, wrong))
        else:
            items.append(Compared(plan, State.DIFFERENT if wrong else State.SAME, wrong))
    rest = [record for group in on_site.values() for record in group]
    return Diff(tuple(items), tuple(sorted(rest, key=lambda r: r.key)))


def templates_from_site(records: list[SiteRecord], known: list[Template]) -> list[Template]:
    """사이트에 있는 계획을 내용별로 묶어 보관함에 넣을 교육으로 바꾼다.

    실행사항은 목록에 나오지 않으므로 비워 둔다.
    """
    groups: dict[Content, set[date]] = defaultdict(set)
    for r in records:
        groups[Content(r.title, r.kind, r.trainer, r.start_time, r.end_time, r.place, r.trainee)].add(r.day)
    have = {replace(t.content, detail="", executed="선택") for t in known}
    return [
        Template(content, Rule(frozenset(day.weekday() for day in days)))
        for content, days in groups.items() if content not in have
    ]

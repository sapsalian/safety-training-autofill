"""달력과 사이트를 맞추는 순서. 사이트는 세 동작으로만 안다."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Protocol

from .domain import Diff, Plan, SiteRecord, compare


class SiteError(Exception):
    """사용자에게 그대로 보여줄 수 있는 문제."""


class LoginFailed(SiteError):
    pass


class SaveRejected(SiteError):
    """사이트가 저장하지 않았다고 분명히 답했다. 바로 다시 시도해도 된다."""


class SaveUnknown(SiteError):
    """저장됐는지 알 수 없다. 목록을 먼저 확인해야 한다."""


class Site(Protocol):
    def login(self, user: str, password: str) -> None: ...
    def fetch(self, year: int, month: int) -> list[SiteRecord]: ...
    def create(self, plan: Plan) -> None: ...
    def close(self) -> None: ...


@dataclass
class Report:
    created: int = 0
    already: int = 0
    stopped: bool = False
    failures: dict[tuple, str] = field(default_factory=dict)
    diff: Diff | None = None
    records: list[SiteRecord] = field(default_factory=list)  # 등록을 마친 뒤 사이트에 있는 것

    @property
    def missing(self) -> list[Plan]:
        return self.diff.missing if self.diff else []


Progress = Callable[[int, int, Plan, str], None]


def sync(
    site: Site, plans: list[Plan], year: int, month: int, *,
    progress: Progress = lambda *_: None,
    should_stop: Callable[[], bool] = lambda: False,
    attempts: int = 3,
) -> Report:
    """빠진 계획만 등록하고, 사이트를 다시 읽어 결과를 확정한다."""
    before = compare(plans, site.fetch(year, month))
    todo = before.missing
    report = Report(already=len(before.items) - len(todo))

    for index, plan in enumerate(todo, 1):
        if should_stop():
            report.stopped = True
            break
        error = _create(site, plan, year, month, attempts)
        if error:
            report.failures[plan.key] = error
        progress(index, len(todo), plan, error)

    # 화면의 성공 문구가 아니라 목록에 실제로 있는지로 센다.
    report.records = site.fetch(year, month)
    report.diff = compare(plans, report.records)
    left = {plan.key for plan in report.missing}
    report.created = len(todo) - len(left)
    report.failures = {key: text for key, text in report.failures.items() if key in left}
    if not report.stopped:
        for key in left - report.failures.keys():
            report.failures[key] = "저장했다고 나왔지만 사이트 목록에 없습니다."
    return report


def _create(site: Site, plan: Plan, year: int, month: int, attempts: int) -> str:
    """성공하면 빈 문자열, 끝내 실패하면 이유를 돌려준다."""
    reason = ""
    for _ in range(attempts):
        try:
            site.create(plan)
            return ""
        except SaveRejected as exc:
            reason = str(exc)
        except SaveUnknown as exc:
            reason = str(exc)
            if not compare([plan], site.fetch(year, month)).missing:
                return ""
    return reason

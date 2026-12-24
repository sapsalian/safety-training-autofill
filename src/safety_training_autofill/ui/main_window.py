"""교육을 체크하면 달력에 들어가고, 버튼 하나로 사이트에 등록한다."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import replace
from datetime import date, datetime

from PyQt6.QtCore import QRect, Qt
from PyQt6.QtGui import QKeySequence, QShortcut
from PyQt6.QtWidgets import (
    QFrame, QHBoxLayout, QLabel, QMainWindow, QProgressBar, QPushButton, QScrollArea, QVBoxLayout, QWidget,
)

from ..domain import (
    Content, Diff, Plan, SiteRecord, State, Template, compare, fill, holidays_in, merge, record_of,
)
from ..engine import LoginFailed, Report
from ..store import Store
from . import theme
from .calendar_view import CalendarView
from .day_popover import DayPopover
from .dialogs import ConfirmDialog, ContentDialog, LoginDialog, edit_template
from .rows import RowData, Rows
from .worker import Account, SiteWorker

ON, OFF, SOME = Qt.CheckState.Checked, Qt.CheckState.Unchecked, Qt.CheckState.PartiallyChecked


def button(text: str, action: Callable[[], None], name: str = "") -> QPushButton:
    result = QPushButton(text)
    result.clicked.connect(lambda _checked=False: action())
    if name:
        result.setObjectName(name)
    return result


def label(text: str, name: str) -> QLabel:
    result = QLabel(text)
    result.setObjectName(name)
    return result


class MainWindow(QMainWindow):
    def __init__(self, store: Store, year: int, month: int) -> None:
        super().__init__()
        self.store = store
        self.year, self.month = year, month
        self.plans: list[Plan] = []
        self.records: list[SiteRecord] | None = None  # 마지막으로 읽은 사이트. 아직 안 읽었으면 None
        self.read_at: datetime | None = None
        self.diff: Diff | None = None
        self.failures: dict[tuple, str] = {}
        self.account: Account | None = None
        self.worker: SiteWorker | None = None
        self.undo_steps: list[tuple[str, Callable[[], None]]] = []
        self.setWindowTitle("안전교육 계획")
        self.resize(1280, 820)
        self._build()
        self.open_month(year, month)

    # 화면 구성
    def _build(self) -> None:
        self.previous = button("‹", lambda: self.move_month(-1), "step")
        self.following = button("›", lambda: self.move_month(1), "step")
        self.previous.setAccessibleName("이전 달")
        self.following.setAccessibleName("다음 달")
        self.month_label = label("", "month")
        self.legend = label("", "muted")
        self.legend.setTextFormat(Qt.TextFormat.RichText)
        top = QHBoxLayout()
        top.setSpacing(10)
        for widget in (self.previous, self.month_label, self.following):
            top.addWidget(widget)
        top.addStretch()
        top.addWidget(self.legend, 0, Qt.AlignmentFlag.AlignBottom)

        self.new_button = button("+ 새 교육", self.new_template)
        head = QHBoxLayout()
        head.setContentsMargins(16, 12, 12, 2)
        head.addWidget(label("교육 목록", "heading"))
        head.addStretch()
        head.addWidget(self.new_button)
        self.list_note = label("", "muted")
        self.list_note.setWordWrap(True)
        self.list_note.setContentsMargins(16, 0, 16, 8)
        self.library = Rows()
        self.library.toggled.connect(self.toggle_month)
        inner = QWidget()
        inner_layout = QVBoxLayout(inner)
        inner_layout.setContentsMargins(0, 0, 0, 0)
        inner_layout.addWidget(self.library)
        inner_layout.addStretch()
        scroll = QScrollArea()
        scroll.setWidget(inner)
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        scroll.viewport().setStyleSheet("background: transparent;")
        inner.setStyleSheet("background: transparent;")
        side = QFrame()
        side.setObjectName("panel")
        side.setFixedWidth(316)
        side_layout = QVBoxLayout(side)
        side_layout.setContentsMargins(1, 1, 1, 1)
        side_layout.setSpacing(4)
        side_layout.addLayout(head)
        side_layout.addWidget(self.list_note)
        side_layout.addWidget(scroll, 1)

        self.calendar = CalendarView()
        self.calendar.day_opened.connect(self.open_day)
        self.library.hovered.connect(self.calendar.highlight)
        self.popover = DayPopover(self)
        self.popover.rows.toggled.connect(self.toggle_day)
        self.popover.closed.connect(lambda: self.calendar.select(None))
        middle = QHBoxLayout()
        middle.setSpacing(16)
        middle.addWidget(side)
        middle.addWidget(self.calendar, 1)

        self.summary = label("", "strong")
        self.summary.setTextFormat(Qt.TextFormat.RichText)
        self.message = label("", "muted")
        self.undo_button = button("되돌리기", self.undo, "link")
        self.undo_button.setToolTip("Ctrl+Z")
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.primary = button("", self.register, "primary")
        self.stop_button = button("멈추기", self.stop_worker)
        line = QHBoxLayout()
        line.setSpacing(4)
        line.addWidget(self.message)
        line.addWidget(self.undo_button)
        line.addStretch()
        words = QVBoxLayout()
        words.setSpacing(4)
        words.addStretch()
        words.addWidget(self.summary)
        words.addLayout(line)
        words.addWidget(self.bar)
        words.addStretch()
        footer = QFrame()
        footer.setObjectName("footer")
        footer.setFixedHeight(84)
        footer_layout = QHBoxLayout(footer)
        footer_layout.setContentsMargins(18, 10, 16, 10)
        footer_layout.setSpacing(16)
        footer_layout.addLayout(words, 1)
        footer_layout.addWidget(self.stop_button)
        footer_layout.addWidget(self.primary)

        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(20, 16, 20, 18)
        layout.setSpacing(14)
        layout.addLayout(top)
        layout.addLayout(middle, 1)
        layout.addWidget(footer)
        self.setCentralWidget(root)
        QShortcut(QKeySequence.StandardKey.Undo, self, self.undo)
        self._show_busy(False)
        self.calendar.setFocus()

    # 달과 상태
    def open_month(self, year: int, month: int) -> None:
        self.year, self.month = year, month
        self.month_label.setText(f"{year}년 {month}월")
        self.calendar.set_month(year, month)
        self.plans = self.store.plans(year, month)
        saved = self.store.snapshot(year, month)
        self.read_at, self.records = saved if saved else (None, None)
        self.failures = {}
        self.undo_steps.clear()
        self.say("")
        self.refresh()

    def move_month(self, step: int) -> None:
        index = self.year * 12 + self.month - 1 + step
        self.open_month(index // 12, index % 12 + 1)

    def say(self, text: str, error: bool = False) -> None:
        self.message.setText(text)
        self.message.setVisible(bool(text))
        self.message.setStyleSheet(f"color: {theme.FAILED};" if error else "")
        self.undo_button.setVisible(False)

    def set_plans(self, plans: list[Plan], said: str = "", undo: Callable[[], None] | None = None) -> None:
        """달력을 바꾸고, 되돌릴 수 있게 바꾸기 전 모습을 남긴다."""
        before = self.plans

        def restore() -> None:
            if undo:
                undo()
            self._write(before)

        self._write(plans)
        self.offer_undo(said, restore)

    def _write(self, plans: list[Plan]) -> None:
        self.store.replace_month(self.year, self.month, plans)
        self.plans = self.store.plans(self.year, self.month)
        self.failures = {k: v for k, v in self.failures.items() if k in {p.key for p in self.plans}}
        self.refresh()

    def offer_undo(self, said: str, restore: Callable[[], None]) -> None:
        self.undo_steps.append((said, restore))
        self.say(said)
        self.undo_button.setVisible(True)

    def undo(self) -> None:
        if self.undo_steps and not self.worker:
            _, restore = self.undo_steps.pop()
            restore()
            self.say("되돌렸습니다.")
            self.undo_button.setVisible(bool(self.undo_steps))

    def templates(self) -> list[Template]:
        return self.store.templates(also={p.template_id for p in self.plans if p.template_id})

    def template(self, template_id: int) -> Template:
        return next(t for t in self.templates() if t.id == template_id)

    def placed(self, template: Template) -> list[Plan]:
        return [plan for plan in self.plans if plan.template_id == template.id]

    def check_state(self, template: Template) -> Qt.CheckState:
        days = {plan.day for plan in self.placed(template)}
        if not days:
            return OFF
        return ON if days.issuperset(template.rule.dates(self.year, self.month)) else SOME

    # 새로 그리기
    def refresh(self) -> None:
        self.diff = compare(self.plans, self.records) if self.records is not None else None
        states = {item.plan.key: item.state for item in self.diff.items} if self.diff else {}
        self._refresh_library()
        hint = "" if self.plans else (
            "왼쪽에서 교육을 체크하면\n반복 규칙에 맞춰 달력에 들어갑니다." if self.templates()
            else "먼저 '+ 새 교육'으로\n반복하는 교육을 만들어 주세요.")
        self.calendar.set_plans(self.plans, states, set(self.failures), self.diff.only_on_site if self.diff else (), hint)
        self._refresh_footer()
        if self.popover.isVisible():
            self._fill_popover(self.popover.day)

    def _refresh_library(self) -> None:
        busy = self.worker is not None
        items = []
        for template in self.templates():
            c, count = template.content, len(self.placed(template))
            total = len(template.rule.dates(self.year, self.month))
            state = self.check_state(template)
            days = f"{total}일 중 {count}일" if state == SOME else f"{count or total}일"
            if not total and not count:
                days = f"{self.month}월에는 없음"
            items.append(RowData(
                template.id, c.title, (
                    (f"{template.rule.describe()} · {days}", theme.INK),
                    (" · ".join(x for x in (f"{c.start_time}~{c.end_time}", c.place) if x), theme.MUTED),
                ), theme.band(template.id), state, (
                    ("편집", lambda t=template: self.edit_library(t)),
                    ("복사해서 새로 만들기", lambda t=template: self.new_template(t.content, t)),
                    ("목록에서 삭제", lambda t=template: self.delete_template(t)),
                ), enabled=not busy and bool(total or count),
            ))
        self.library.show_rows(items)
        self.list_note.setText("" if not items else "등록하는 동안에는 바꿀 수 없습니다." if busy else
                               f"체크하면 {self.month}월 달력에 들어갑니다.")

    def _refresh_footer(self) -> None:
        total = len(self.plans)
        parts = [f"{self.month}월 계획 {total}건"]
        marks = []

        def add(text: str, count: int, color: str, mark: str = "") -> None:
            if count:
                parts.append(f'<span style="color:{color}">{text} {count}</span>')
                if mark:
                    marks.append(f'<span style="color:{color}"><b>{mark}</b> {text}</span>')

        failed = len(self.failures)
        missing = len(self.diff.missing) if self.diff else total
        if self.diff:
            add("등록됨", len(self.diff.with_state(State.SAME)), theme.DONE, "✓")
            add("등록 전", missing - failed, theme.INK)
            add("확인 필요", len(self.diff.with_state(State.DIFFERENT)) + len(self.diff.with_state(State.DUPLICATED)), theme.CHECK, "!")
            add("실패", failed, theme.FAILED, "×")
            add("사이트에만 있음", len(self.diff.only_on_site), theme.MUTED, "┄")
        self.summary.setText(" &nbsp;·&nbsp; ".join(parts))
        read = f"{self.read_at.month}월 {self.read_at.day}일 {self.read_at:%H:%M}에 확인한 사이트 기준" if self.read_at else ""
        self.legend.setText(" &nbsp;&nbsp; ".join([*marks, f'<span style="color:{theme.MUTED}">{read}</span>'] if marks else []))
        self.primary.setText(f"{missing}건 사이트에 등록" if missing else "사이트 다시 확인" if total else "사이트에 등록")
        self.primary.setEnabled(total > 0)

    # 교육 목록: 한 달 단위
    def toggle_month(self, template_id: int) -> None:
        template = self.template(template_id)
        if self.check_state(template) == ON:
            count = len(self.placed(template))
            self.set_plans([p for p in self.plans if p.template_id != template_id],
                           f"'{template.content.title}' {count}건을 달력에서 뺐습니다.")
            return
        filled = fill(self.plans, template, self.year, self.month)
        self.set_plans(filled, f"'{template.content.title}' {len(filled) - len(self.plans)}건을 달력에 넣었습니다.")

    def new_template(self, content: Content = Content(""), source: Template | None = None) -> None:
        draft = Template(content, source.rule) if source else Template(content)
        if made := edit_template(self, draft, (self.year, self.month), self.store.used_values):
            self.add_template(made)

    def add_template(self, made: Template) -> None:
        """새로 만든 교육은 바로 쓰려는 것이므로 이 달에도 넣는다."""
        saved = self.store.save_template(made)
        filled = fill(self.plans, saved, self.year, self.month)
        self.set_plans(filled, f"교육을 만들고 {len(filled) - len(self.plans)}건을 달력에 넣었습니다.",
                       lambda: self.store.archive_template(saved.id))

    def edit_library(self, template: Template) -> None:
        if made := edit_template(self, template, (self.year, self.month), self.store.used_values):
            self.change_template(template, made)

    def change_template(self, old: Template, new: Template) -> None:
        """이 달 달력에도 반영한다. 하루만 따로 고친 계획은 건드리지 않는다."""
        state = self.check_state(old)
        self.store.save_template(new)
        plans = [replace(p, content=new.content) if p.template_id == old.id and p.content == old.content else p
                 for p in self.plans]
        if state == ON and old.rule != new.rule:
            days = set(new.rule.dates(self.year, self.month))
            plans = [p for p in plans if p.template_id != old.id or p.content != new.content or p.day in days]
            plans = fill(plans, new, self.year, self.month)
        said = f"교육을 고치고 {self.month}월 달력에도 반영했습니다." if state != OFF else "교육을 고쳤습니다."
        self.set_plans(plans, said, lambda: self.store.save_template(old))

    def delete_template(self, template: Template) -> None:
        self.store.archive_template(template.id)
        self.set_plans([p for p in self.plans if p.template_id != template.id],
                       f"목록과 {self.month}월 달력에서 지웠습니다: {template.content.title}",
                       lambda: self.store.archive_template(template.id, False))

    # 날짜 창: 하루 단위
    def open_day(self, day: date) -> None:
        self._fill_popover(day)
        cell = self.calendar.cell_rect(day)
        here = QRect(self.calendar.mapToGlobal(cell.topLeft()), cell.size())
        self.popover.place(here, QRect(self.mapToGlobal(self.rect().topLeft()), self.size()))
        self.popover.show()

    def _fill_popover(self, day: date) -> None:
        busy = self.worker is not None
        compared = {item.plan.key: item for item in self.diff.items} if self.diff else {}
        by_template: dict[int | None, list[Plan]] = {}
        for plan in self.plans:
            if plan.day == day:
                by_template.setdefault(plan.template_id, []).append(plan)
        items = []
        for template in self.templates():
            for plan in by_template.pop(template.id, []) or [None]:
                items.append(self._day_row(day, template, plan, compared, busy))
        for plan in (p for group in by_template.values() for p in group):
            items.append(self._day_row(day, None, plan, compared, busy))
        for index, record in enumerate(self.diff.only_on_site if self.diff else ()):
            if record.day == day:
                items.append(RowData(("site", index), record.title, (
                    (f"{record.start_time}~{record.end_time} · {record.place}", theme.INK),
                    ("사이트에만 있음", theme.MUTED)), theme.LINE, ON, checkable=False))
        self.popover.show_day(day, holidays_in(day.year, day.month).get(day, ""), items, busy)

    def _day_row(self, day: date, template: Template | None, plan: Plan | None, compared: dict, busy: bool) -> RowData:
        c = plan.content if plan else template.content
        lines = [(" · ".join(x for x in (f"{c.start_time}~{c.end_time}", c.place) if x), theme.INK)]
        actions = ()
        if plan:
            if template and plan.content != template.content:
                lines.append(("이 날만 따로 고침", theme.ACCENT))
            item = compared.get(plan.key)
            if plan.key in self.failures:
                lines.append((f"실패: {self.failures[plan.key]}", theme.FAILED))
            elif item and item.state is State.SAME:
                lines.append(("등록됨", theme.DONE))
            elif item and item.state is State.DIFFERENT:
                lines.append((f"사이트와 다름: {', '.join(item.differences)}", theme.CHECK))
            elif item and item.state is State.DUPLICATED:
                lines.append(("사이트에 두 건 이상 있음", theme.CHECK))
            actions = (("이 날만 편집", lambda: self.edit_plan(plan)),)
        key = ("plan", plan.template_id, plan.key) if plan else ("template", template.id, day)
        return RowData(key, c.title, tuple(lines), theme.band(plan.template_id if plan else template.id),
                       ON if plan else OFF, actions, enabled=not busy)

    def toggle_day(self, key: tuple) -> None:
        kind, template_id, rest = key
        if kind == "plan":
            self.set_plans([p for p in self.plans if (p.template_id, p.key) != (template_id, rest)],
                           f"{rest[0].month}월 {rest[0].day}일에서 뺐습니다: {rest[2]}")
            return
        template = self.template(template_id)
        merged = merge(self.plans, [Plan(rest, template.content, template_id)])
        if len(merged) == len(self.plans):
            self.say("같은 시간에 제목이 같은 계획이 이미 있습니다.", error=True)
            return
        self.set_plans(merged, f"{rest.month}월 {rest.day}일에 넣었습니다: {template.content.title}")

    def edit_plan(self, plan: Plan) -> None:
        self.popover.hide()
        day = f"{plan.day.month}월 {plan.day.day}일"
        dialog = ContentDialog(self, f"{day}만 편집", "다른 날의 계획과 교육 목록은 바뀌지 않습니다.", plan.content, None,
                               (self.year, self.month), self.store.used_values)
        if dialog.exec():
            self.change_plan(plan, dialog.content())

    def change_plan(self, plan: Plan, content: Content) -> None:
        changed = replace(plan, content=content)
        others = [p for p in self.plans if p.id != plan.id]
        if changed.key in {p.key for p in others}:
            self.say("같은 날 같은 시간에 제목이 같은 계획이 이미 있어 바꾸지 않았습니다.", error=True)
            return
        self.set_plans([*others, changed], f"{plan.day.month}월 {plan.day.day}일 계획을 고쳤습니다.")

    # 사이트에 등록
    def ask_account(self) -> bool:
        dialog = LoginDialog(self, self.store.setting("url", "http://127.0.0.1:5050"), self.store.setting("user"),
                             self.store.setting("show_browser") == "1")
        if not dialog.exec():
            return False
        self.account = Account(dialog.url.text().strip(), dialog.user.text().strip(), dialog.password.text(),
                               dialog.show_browser.isChecked())
        self.store.set_setting("url", self.account.url)
        self.store.set_setting("user", self.account.user)
        self.store.set_setting("show_browser", "1" if self.account.show_browser else "0")
        return True

    def confirm(self, diff: Diff) -> bool:
        return bool(ConfirmDialog(self, self.month, diff).exec())

    def register(self) -> None:
        if self.worker or (self.account is None and not self.ask_account()):
            return
        self.failures = {}
        self.undo_steps.clear()
        self.worker = SiteWorker(self.account, self.plans, self.year, self.month)
        self.worker.checked.connect(self.on_checked)
        self.worker.progress.connect(self.on_progress)
        self.worker.synced.connect(self.on_synced)
        self.worker.failed.connect(self.on_failed)
        self.worker.finished.connect(self.on_finished)
        self.say("사이트에 무엇이 등록되어 있는지 확인하는 중입니다.")
        self._show_busy(True)
        self.refresh()
        self.worker.start()

    def _show_busy(self, busy: bool) -> None:
        self.bar.setRange(0, 0)
        self.bar.setVisible(busy)
        self.stop_button.setVisible(busy)
        self.stop_button.setEnabled(busy)
        self.primary.setVisible(not busy)
        for widget in (self.previous, self.following, self.new_button):
            widget.setEnabled(not busy)

    def stop_worker(self) -> None:
        if self.worker:
            self.worker.stop()
            self.stop_button.setEnabled(False)
            self.say("멈추는 중입니다. 지금 넣고 있는 계획이 있으면 그것까지만 등록합니다.")

    def _remember_site(self, records: list[SiteRecord]) -> None:
        self.records, self.read_at = records, datetime.now()
        self.store.save_snapshot(self.year, self.month, records)

    def on_checked(self, records: list[SiteRecord]) -> None:
        self._remember_site(records)
        self.refresh()
        if self.worker is None or self.worker.isInterruptionRequested():
            self.say("등록하지 않았습니다.")
            return
        if not self.diff.missing:
            wrong = any(i.state is not State.SAME for i in self.diff.items)
            self.say("모두 등록되어 있습니다. ! 표시된 날짜를 눌러 다른 점을 확인하세요." if wrong
                     else "모든 계획이 사이트에 등록되어 있습니다.")
            return
        approved = self.confirm(self.diff)
        self.say("등록하는 중입니다." if approved else "등록하지 않았습니다.")
        if self.worker:
            self.worker.answer(approved)

    def on_progress(self, index: int, total: int, plan: Plan, error: str) -> None:
        self.bar.setRange(0, total)
        self.bar.setValue(index)
        if self.stop_button.isEnabled():
            self.say(f"{total}건 중 {index}건째 · {plan.day.month}월 {plan.day.day}일 {plan.content.title}")
        if error:
            self.failures[plan.key] = error
        else:
            self.records = [*self.records, record_of(plan)]
        self.refresh()

    def on_synced(self, report: Report) -> None:
        self.failures = dict(report.failures)
        self._remember_site(report.records)
        self.store.add_run(self.year, self.month, report.created, report.already, len(report.failures))
        text = f"{report.created}건을 등록했고, 사이트에 들어간 것까지 확인했습니다."
        if report.stopped:
            text = f"{report.created}건을 등록하고 멈췄습니다. 다시 누르면 남은 {len(report.missing)}건을 이어서 등록합니다."
        elif report.failures:
            text = f"{report.created}건을 등록했고 {len(report.failures)}건은 실패했습니다. 다시 누르면 실패한 것만 등록합니다."
        self.say(text, error=bool(report.failures))
        self.refresh()

    def on_failed(self, error: Exception) -> None:
        if isinstance(error, LoginFailed):
            self.account = None  # 다음에 다시 묻는다
        self.say(str(error), error=True)

    def on_finished(self) -> None:
        self.worker = None
        self._show_busy(False)
        self.refresh()

    def closeEvent(self, event) -> None:
        if self.worker:
            self.stop_worker()
            self.worker.wait(30_000)
        self.store.close()
        super().closeEvent(event)

"""달력, 보관함, 하루 계획을 한 화면에 둔다."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import openpyxl
from PyQt6.QtCore import QMimeData, QSize, Qt
from PyQt6.QtGui import QColor, QDrag, QPainter
from PyQt6.QtWidgets import (
    QFileDialog, QHBoxLayout, QLabel, QListWidget, QListWidgetItem, QMainWindow, QMenu, QMessageBox, QProgressBar,
    QPushButton, QStyledItemDelegate, QToolButton, QVBoxLayout, QWidget,
)

from ..domain import Content, Diff, Plan, State, Template, expand, merge, templates_from_site
from ..engine import LoginFailed, Report
from ..importer import read_v1
from ..store import Store
from . import theme
from .calendar_view import TEMPLATE_MIME, CalendarView
from .dialogs import ContentDialog, LoginDialog, edit_template
from .worker import Account, SiteWorker

ROLE = Qt.ItemDataRole.UserRole


class RowDelegate(QStyledItemDelegate):
    """왼쪽 띠, 제목, 설명 두 줄로 된 목록 한 칸."""

    def paint(self, painter: QPainter, option, index) -> None:
        super().paint(painter, option, index)
        band, title, lines = index.data(ROLE + 1)
        box = option.rect
        painter.save()
        painter.fillRect(box.left(), box.top() + 6, 4, box.height() - 12, QColor(band))
        font = option.font
        metrics = option.fontMetrics
        width = box.width() - 24
        y = box.top() + 8
        font.setBold(True)
        painter.setFont(font)
        painter.setPen(QColor(theme.INK))
        painter.drawText(box.left() + 14, y + metrics.ascent(),
                         metrics.elidedText(title, Qt.TextElideMode.ElideRight, width - 10))
        font.setBold(False)
        painter.setFont(font)
        for text, color in lines:
            y += metrics.height() + 2
            painter.setPen(QColor(color))
            painter.drawText(box.left() + 14, y + metrics.ascent(),
                             metrics.elidedText(text, Qt.TextElideMode.ElideRight, width))
        painter.restore()

    def sizeHint(self, option, index) -> QSize:
        return QSize(100, (option.fontMetrics.height() + 2) * (1 + len(index.data(ROLE + 1)[2])) + 16)


class RowList(QListWidget):
    def __init__(self, draggable: bool = False) -> None:
        super().__init__()
        self.setItemDelegate(RowDelegate())
        self.setDragEnabled(draggable)
        self.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)

    def add(self, value: object, band: str, title: str, lines: list[tuple[str, str]]) -> None:
        item = QListWidgetItem()
        item.setData(ROLE, value)
        item.setData(ROLE + 1, (band, title, lines))
        item.setData(Qt.ItemDataRole.AccessibleTextRole, ", ".join([title, *(text for text, _ in lines)]))
        item.setToolTip("\n".join([title, *(text for text, _ in lines)]))
        self.addItem(item)

    def value(self):
        item = self.currentItem()
        return item.data(ROLE) if item else None

    def startDrag(self, _actions) -> None:
        data = QMimeData()
        data.setData(TEMPLATE_MIME, str(self.value().id).encode())
        drag = QDrag(self)
        drag.setMimeData(data)
        drag.exec(Qt.DropAction.CopyAction)


def button(text: str, action, name: str = "") -> QPushButton:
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
        self.diff: Diff | None = None
        self.records: list = []
        self.failures: dict[tuple, str] = {}
        self.account: Account | None = None
        self.worker: SiteWorker | None = None
        self.import_after_compare = False
        self.setWindowTitle("안전교육 계획")
        self.resize(1320, 800)
        self._build()
        self.refresh_library()
        self.open_month(year, month)

    # 화면 구성
    def _build(self) -> None:
        self.month_label = label("", "month")
        self.previous = button("‹", lambda: self.move_month(-1))
        self.following = button("›", lambda: self.move_month(1))
        self.previous.setAccessibleName("이전 달")
        self.following.setAccessibleName("다음 달")
        self.copy_button = button("지난달과 같게", self.copy_last_month)
        self.more = QToolButton()
        self.more.setText("가져오기 · 내보내기")
        self.more.setPopupMode(QToolButton.ToolButtonPopupMode.InstantPopup)
        menu = QMenu(self.more)
        menu.addAction("사이트에서 보관함으로 가져오기", self.import_site)
        menu.addAction("예전 엑셀 양식 가져오기", self.import_excel)
        menu.addSeparator()
        self.export_action = menu.addAction("비교 결과를 엑셀로 저장", self.export_result)
        self.more.setMenu(menu)
        self.primary = button("사이트와 비교", self.run_primary, "primary")
        self.stop = button("멈추기", self.stop_worker)
        self.stop.hide()

        top = QHBoxLayout()
        for widget in (self.previous, self.month_label, self.following):
            top.addWidget(widget)
        top.addSpacing(16)
        top.addWidget(self.copy_button)
        top.addWidget(self.more)
        top.addStretch()
        top.addWidget(self.stop)
        top.addWidget(self.primary)

        self.library = RowList(draggable=True)
        self.library.itemDoubleClicked.connect(lambda _: self.edit_library())
        self.library.currentItemChanged.connect(lambda *_: self.refresh_buttons())
        self.place_button = button("이 달에 넣기", self.place_template)
        self.edit_button = button("편집", self.edit_library)
        self.drop_button = button("빼기", self.archive_library)
        library_buttons = QHBoxLayout()
        for widget in (self.place_button, self.edit_button, self.drop_button):
            library_buttons.addWidget(widget)
        left = QVBoxLayout()
        head = QHBoxLayout()
        head.addWidget(label("보관함", "section"))
        head.addStretch()
        head.addWidget(button("새 교육", self.new_template))
        left.addLayout(head)
        left.addWidget(self.library)
        left.addLayout(library_buttons)
        hint = label("날짜로 끌어다 놓으면 그날에만 들어갑니다.", "muted")
        hint.setWordWrap(True)
        left.addWidget(hint)

        self.calendar = CalendarView()
        self.calendar.day_selected.connect(lambda _: self.refresh_day())
        self.calendar.template_dropped.connect(self.add_to_day)

        self.day_label = label("", "section")
        self.day_list = RowList()
        self.day_list.itemDoubleClicked.connect(lambda _: self.edit_plan())
        self.day_list.currentItemChanged.connect(lambda *_: self.refresh_buttons())
        self.day_edit = button("이 날만 편집", self.edit_plan)
        self.day_remove = button("이 날에서 빼기", self.remove_plan)
        day_buttons = QHBoxLayout()
        day_buttons.addWidget(self.day_edit)
        day_buttons.addWidget(self.day_remove)
        right = QVBoxLayout()
        right.addWidget(self.day_label)
        right.addWidget(self.day_list)
        right.addLayout(day_buttons)

        middle = QHBoxLayout()
        middle.setSpacing(16)
        for layout, width in ((left, 270), (None, 0), (right, 270)):
            if layout is None:
                middle.addWidget(self.calendar, 1)
                continue
            holder = QWidget()
            holder.setFixedWidth(width)
            layout.setContentsMargins(0, 0, 0, 0)
            holder.setLayout(layout)
            middle.addWidget(holder)

        self.summary = QLabel()
        self.status = label("", "muted")
        self.bar = QProgressBar()
        self.bar.setTextVisible(False)
        self.bar.hide()
        bottom = QHBoxLayout()
        bottom.addWidget(self.summary)
        bottom.addStretch()
        bottom.addWidget(self.status)

        root = QWidget()
        layout = QVBoxLayout(root)
        layout.setContentsMargins(20, 16, 20, 14)
        layout.setSpacing(12)
        layout.addLayout(top)
        layout.addLayout(middle, 1)
        layout.addWidget(self.bar)
        layout.addLayout(bottom)
        self.setCentralWidget(root)

    # 새로 그리기
    def open_month(self, year: int, month: int) -> None:
        self.year, self.month = year, month
        self.month_label.setText(f"{year}년 {month}월")
        self.plans = self.store.plans(year, month)
        self.calendar.set_month(year, month)
        self.forget_comparison()
        last = self.store.last_run(year, month)
        self.status.setText(f"마지막 등록 {last[0].replace('T', ' ')[:16]}" if last else "")
        self.refresh()

    def move_month(self, step: int) -> None:
        index = self.year * 12 + self.month - 1 + step
        self.open_month(index // 12, index % 12 + 1)

    def forget_comparison(self) -> None:
        self.diff, self.records, self.failures = None, [], {}

    def change_plans(self, plans: list[Plan]) -> None:
        """달력을 바꾸면 비교 결과가 더는 맞지 않으므로 지운다."""
        self.store.replace_month(self.year, self.month, plans)
        self.plans = self.store.plans(self.year, self.month)
        self.forget_comparison()
        self.refresh()

    def refresh(self) -> None:
        states = {item.plan.key: item.state for item in self.diff.items} if self.diff else {}
        self.calendar.set_plans(self.plans, states, set(self.failures))
        self.refresh_summary()
        self.refresh_day()

    def refresh_summary(self) -> None:
        text = f"계획 {len(self.plans)}건"
        if self.diff:
            for state in State:
                if count := len(self.diff.with_state(state)):
                    text += f"  ·  {state.value} {count}"
            if self.failures:
                text += f"  ·  실패 {len(self.failures)}"
            if self.diff.only_on_site:
                text += f"  ·  사이트에만 있음 {len(self.diff.only_on_site)}"
        self.summary.setText(text)
        self.refresh_buttons()

    def refresh_buttons(self) -> None:
        busy = self.worker is not None
        missing = len(self.diff.missing) if self.diff else 0
        self.primary.setText(f"빠진 {missing}건 등록" if missing else "사이트와 비교")
        self.primary.setEnabled(not busy and bool(self.plans))
        for widget in (self.previous, self.following, self.copy_button, self.more, self.library):
            widget.setEnabled(not busy)
        chosen = not busy and self.library.value() is not None
        for widget in (self.place_button, self.edit_button, self.drop_button):
            widget.setEnabled(chosen)
        chosen = not busy and self.day_list.value() is not None
        self.day_edit.setEnabled(chosen)
        self.day_remove.setEnabled(chosen)
        self.export_action.setEnabled(self.diff is not None)
        self.calendar.setAcceptDrops(not busy)

    def refresh_library(self) -> None:
        self.library.clear()
        for template in self.store.templates():
            c = template.content
            self.library.add(template, theme.band(template.id), c.title, [
                (f"{c.start_time}~{c.end_time}  {c.place}", theme.INK), (template.rule.describe(), theme.MUTED),
            ])
        self.refresh_buttons()

    def refresh_day(self) -> None:
        day = self.calendar.selected
        self.day_list.clear()
        if day is None:
            self.day_label.setText("날짜를 고르세요")
            self.refresh_buttons()
            return
        self.day_label.setText(f"{day.month}월 {day.day}일")
        compared = {item.plan.key: item for item in self.diff.items} if self.diff else {}
        for plan in sorted((p for p in self.plans if p.day == day), key=lambda p: p.key):
            c = plan.content
            lines = [(f"{c.start_time}~{c.end_time}  {c.place}", theme.INK)]
            if plan.key in self.failures:
                lines.append((self.failures[plan.key], theme.FAILED))
            elif item := compared.get(plan.key):
                detail = f": {', '.join(item.differences)}" if item.differences else ""
                lines.append((item.state.value + detail, theme.STATE_COLORS[item.state]))
            self.day_list.add(plan, theme.band(plan.template_id), c.title, lines)
        for record in self.diff.only_on_site if self.diff else ():
            if record.day == day:
                self.day_list.add(None, theme.LINE, record.title, [
                    (f"{record.start_time}~{record.end_time}  {record.place}", theme.INK),
                    ("사이트에만 있음", theme.MUTED),
                ])
        self.refresh_buttons()

    # 보관함
    def new_template(self) -> None:
        made = edit_template(self, Template(Content("")), (self.year, self.month), self.store.used_values, "새 교육")
        if made:
            self.store.save_template(made)
            self.refresh_library()
            self.library.setCurrentRow(self.library.count() - 1)

    def edit_library(self) -> None:
        template = self.library.value()
        made = template and edit_template(self, template, (self.year, self.month), self.store.used_values, "교육 편집")
        if made:
            self.store.save_template(made)
            self.refresh_library()
            self.status.setText("보관함을 고쳤습니다. 이미 달력에 있는 계획은 그대로입니다.")

    def archive_library(self) -> None:
        if template := self.library.value():
            self.store.archive_template(template.id)
            self.refresh_library()
            self.status.setText(f"'{template.content.title}'을(를) 보관함에서 뺐습니다. 달력은 그대로입니다.")

    def place_template(self) -> None:
        if template := self.library.value():
            self._add(expand(template, self.year, self.month))

    def add_to_day(self, day: date, template_id: int) -> None:
        for template in self.store.templates():
            if template.id == template_id:
                self._add([Plan(day, template.content, template.id)])
                self.calendar.select(day)

    def _add(self, added: list[Plan]) -> None:
        merged = merge(self.plans, added)
        count = len(merged) - len(self.plans)
        if count:
            self.change_plans(merged)
        self.status.setText(f"{count}건을 달력에 넣었습니다." if count else "이미 달력에 모두 있습니다.")

    def copy_last_month(self) -> None:
        index = self.year * 12 + self.month - 2
        used = {plan.template_id for plan in self.store.plans(index // 12, index % 12 + 1)}
        templates = [t for t in self.store.templates() if t.id in used]
        if not templates:
            self.status.setText("지난달 달력에 보관함의 교육으로 만든 계획이 없습니다.")
            return
        self._add([plan for t in templates for plan in expand(t, self.year, self.month)])

    # 하루 계획
    def edit_plan(self) -> None:
        plan = self.day_list.value()
        if plan is None or self.worker:
            return
        dialog = ContentDialog(self, f"{plan.day.month}월 {plan.day.day}일 계획 편집", plan.content, None,
                               (self.year, self.month), self.store.used_values)
        if not dialog.exec():
            return
        changed = replace(plan, content=dialog.content())
        others = [p for p in self.plans if p.id != plan.id]
        if changed.key in {p.key for p in others}:
            self.status.setText("같은 날 같은 시간에 제목이 같은 계획이 이미 있습니다.")
            return
        self.change_plans([*others, changed])

    def remove_plan(self) -> None:
        if plan := self.day_list.value():
            self.change_plans([p for p in self.plans if p.id != plan.id])

    # 가져오기와 내보내기
    def import_excel(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, "예전 엑셀 양식 고르기", "", "엑셀 (*.xlsx)")
        if path:
            self.load_excel(path)

    def load_excel(self, path: str) -> None:
        try:
            plans = read_v1(path)
        except (ValueError, OSError, KeyError) as exc:
            QMessageBox.warning(self, "가져오지 못했습니다", str(exc))
            return
        here = [p for p in plans if (p.day.year, p.day.month) == (self.year, self.month)]
        if not here:
            self.status.setText(f"엑셀에 {self.month}월 계획이 없습니다. 전체 {len(plans)}건을 확인했습니다.")
            return
        self._add(here)

    def import_site(self) -> None:
        self.import_after_compare = True
        self.start_worker(register=False)

    def export_result(self) -> None:
        name = f"교육계획_{self.year}-{self.month:02}.xlsx"
        path, _ = QFileDialog.getSaveFileName(self, "비교 결과 저장", name, "엑셀 (*.xlsx)")
        if path:
            self.write_result(path)

    def write_result(self, path: str) -> None:
        book = openpyxl.Workbook()
        sheet = book.active
        sheet.append(["교육일", "시작", "종료", "제목", "강사", "장소", "상태", "비고"])
        for item in self.diff.items:
            c = item.plan.content
            failed = self.failures.get(item.plan.key)
            sheet.append([item.plan.day.isoformat(), c.start_time, c.end_time, c.title, c.trainer, c.place,
                          "실패" if failed else item.state.value, failed or ", ".join(item.differences)])
        for r in self.diff.only_on_site:
            sheet.append([r.day.isoformat(), r.start_time, r.end_time, r.title, r.trainer, r.place, "사이트에만 있음", ""])
        for column, width in zip("ABCDEFGH", (12, 8, 8, 28, 24, 22, 14, 30)):
            sheet.column_dimensions[column].width = width
        try:
            book.save(path)
        except OSError:
            QMessageBox.warning(self, "저장하지 못했습니다", "같은 이름의 엑셀 파일이 열려 있으면 닫고 다시 저장하세요.")

    # 사이트 작업
    def run_primary(self) -> None:
        self.import_after_compare = False
        self.start_worker(register=bool(self.diff and self.diff.missing))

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

    def start_worker(self, register: bool) -> None:
        if self.worker or (self.account is None and not self.ask_account()):
            return
        self.worker = SiteWorker(self.account, self.plans, self.year, self.month, register)
        self.worker.progress.connect(self.on_progress)
        self.worker.compared.connect(self.on_compared)
        self.worker.synced.connect(self.on_synced)
        self.worker.failed.connect(self.on_failed)
        self.worker.finished.connect(self.on_finished)
        self.status.setText("사이트에 로그인하는 중" if register else "사이트 목록을 읽는 중")
        self.bar.setRange(0, 0)
        self.bar.show()
        self.stop.setVisible(register)
        self.stop.setEnabled(True)
        self.refresh_buttons()
        self.worker.start()

    def stop_worker(self) -> None:
        if self.worker:
            self.worker.requestInterruption()
            self.stop.setEnabled(False)
            self.status.setText("지금 넣는 계획까지만 등록하고 멈춥니다.")

    def on_progress(self, index: int, total: int, plan: Plan, error: str) -> None:
        self.bar.setRange(0, total)
        self.bar.setValue(index)
        if self.stop.isEnabled():
            self.status.setText(f"{total}건 중 {index}건째, {plan.day.month}월 {plan.day.day}일 {plan.content.title}")
        if error:
            self.failures[plan.key] = error
        else:
            self.failures.pop(plan.key, None)
            items = tuple(replace(i, state=State.SAME) if i.plan.key == plan.key else i for i in self.diff.items)
            self.diff = Diff(items, self.diff.only_on_site)
        self.refresh()

    def on_compared(self, diff: Diff, records: list) -> None:
        self.diff, self.records, self.failures = diff, records, {}
        if self.import_after_compare:
            found = templates_from_site(records, self.store.templates())
            for template in found:
                self.store.save_template(template)
            self.refresh_library()
            self.status.setText(f"교육 {len(found)}개를 보관함에 넣었습니다. 실행사항은 목록에 없어 비어 있습니다."
                                if found else "보관함에 새로 넣을 교육이 없습니다.")
        else:
            self.status.setText("달력에 있는 계획이 사이트에 모두 있습니다." if not diff.missing
                                else "＋ 표시된 계획이 사이트에 없습니다.")
        self.refresh()

    def on_synced(self, report: Report) -> None:
        self.diff, self.failures = report.diff, dict(report.failures)
        self.store.add_run(self.year, self.month, report.created, report.already, len(report.failures))
        text = f"{report.created}건을 등록하고 사이트에서 확인했습니다."
        if report.stopped:
            text += f" 남은 {len(report.missing)}건은 이어서 등록할 수 있습니다."
        elif report.failures:
            text += f" {len(report.failures)}건은 실패했습니다."
        self.status.setText(text)
        self.refresh()

    def on_failed(self, error: Exception) -> None:
        if isinstance(error, LoginFailed):
            self.account = None  # 다음에 다시 묻는다
        self.forget_comparison()
        self.status.setText(str(error))
        self.refresh()

    def on_finished(self) -> None:
        self.worker = None
        self.bar.hide()
        self.stop.hide()
        self.refresh_buttons()

    def closeEvent(self, event) -> None:
        if self.worker:
            self.stop_worker()
            self.worker.wait(30_000)
        self.store.close()
        super().closeEvent(event)

"""한 달 계획을 그리는 달력. 보관함의 교육을 끌어다 놓을 수 있다."""

from __future__ import annotations

import calendar
from datetime import date

from PyQt6.QtCore import QPointF, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import QSizePolicy, QWidget

from ..domain import WEEKDAYS, Plan, State, holidays_in
from . import theme

TEMPLATE_MIME = "application/x-safetyplan-template"
HEADER = 28
CHIP = 21
TALL_CHIP = 36  # 자리가 남으면 제목을 두 줄로 보여준다


class CalendarView(QWidget):
    day_selected = pyqtSignal(object)
    template_dropped = pyqtSignal(object, int)

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumSize(620, 460)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setAcceptDrops(True)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.selected: date | None = None
        self._drop: date | None = None
        self._plans: dict[date, list[Plan]] = {}
        self._states: dict[tuple, State] = {}
        self._failed: set[tuple] = set()
        self.set_month(date.today().year, date.today().month)

    def set_month(self, year: int, month: int) -> None:
        self.year, self.month = year, month
        self.weeks = calendar.Calendar(calendar.SUNDAY).monthdatescalendar(year, month)
        self.off = holidays_in(year, month)
        self.selected = None
        self.update()

    def set_plans(self, plans: list[Plan], states: dict[tuple, State], failed: set[tuple]) -> None:
        self._plans = {}
        for plan in sorted(plans, key=lambda p: p.key):
            self._plans.setdefault(plan.day, []).append(plan)
        self._states, self._failed = states, failed
        self.setAccessibleDescription(f"{self.year}년 {self.month}월, 계획 {len(plans)}건")
        self.update()

    def select(self, day: date) -> None:
        self.selected = day
        self.update()
        self.day_selected.emit(day)

    def _cell(self, row: int, column: int) -> QRectF:
        width = self.width() / 7
        height = (self.height() - HEADER) / len(self.weeks)
        return QRectF(column * width, HEADER + row * height, width, height)

    def _day_at(self, point: QPointF) -> date | None:
        if point.y() < HEADER:
            return None
        column = int(point.x() // (self.width() / 7))
        row = int((point.y() - HEADER) // ((self.height() - HEADER) / len(self.weeks)))
        if not (0 <= column < 7 and 0 <= row < len(self.weeks)):
            return None
        day = self.weeks[row][column]
        return day if day.month == self.month else None

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        painter.fillRect(self.rect(), QColor(theme.PAPER))
        width = self.width() / 7
        for column in range(7):
            name = WEEKDAYS[(column - 1) % 7]
            painter.setPen(QColor(theme.HOLIDAY if column == 0 else theme.MUTED))
            painter.drawText(QRectF(column * width, 0, width, HEADER), Qt.AlignmentFlag.AlignCenter, name)
        for row, week in enumerate(self.weeks):
            for column, day in enumerate(week):
                self._paint_day(painter, self._cell(row, column), day)

    def _paint_day(self, painter: QPainter, cell: QRectF, day: date) -> None:
        inside = day.month == self.month
        if not inside:
            painter.fillRect(cell, QColor(theme.GROUND))
        painter.setPen(QPen(QColor(theme.LINE), 1))
        painter.drawRect(cell)
        if not inside:
            return
        if day in (self.selected, self._drop):
            painter.setPen(QPen(QColor(theme.ACCENT), 2))
            painter.drawRect(cell.adjusted(1, 1, -1, -1))

        off = day in self.off or day.weekday() == 6
        font = QFont(self.font())
        font.setBold(day == date.today())
        painter.setFont(font)
        painter.setPen(QColor(theme.HOLIDAY if off else theme.INK))
        head = cell.adjusted(7, 4, -6, 0)
        painter.drawText(head, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft, str(day.day))
        painter.setFont(self.font())
        if day in self.off:
            name = painter.fontMetrics().elidedText(self.off[day], Qt.TextElideMode.ElideRight, int(cell.width() - 40))
            painter.drawText(head, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight, name)

        plans = self._plans.get(day, [])
        space = cell.height() - 28
        height = TALL_CHIP if len(plans) * TALL_CHIP <= space else CHIP
        room = max(1, int(space // height))
        shown = plans if len(plans) <= room else plans[: room - 1]
        y = cell.top() + 26
        for plan in shown:
            self._paint_chip(painter, QRectF(cell.left() + 4, y, cell.width() - 8, height - 3), plan)
            y += height
        if len(shown) < len(plans):
            painter.setPen(QColor(theme.MUTED))
            painter.drawText(QRectF(cell.left() + 8, y, cell.width() - 12, CHIP), Qt.AlignmentFlag.AlignVCenter,
                             f"외 {len(plans) - len(shown)}건")

    def _paint_chip(self, painter: QPainter, box: QRectF, plan: Plan) -> None:
        painter.fillRect(box, QColor("#f1f4f7"))
        painter.fillRect(QRectF(box.left(), box.top(), 3, box.height()), QColor(theme.band(plan.template_id)))
        mark, color = self._mark(plan)
        text_width = box.width() - (28 if mark else 12)
        painter.setPen(QColor(theme.INK))
        font = QFont(self.font())
        font.setPointSizeF(9)
        painter.setFont(font)
        lines = self._wrap(painter.fontMetrics(), plan.content.title, text_width, 2 if box.height() > CHIP else 1)
        painter.drawText(QRectF(box.left() + 8, box.top(), text_width + 4, box.height()),
                         Qt.AlignmentFlag.AlignVCenter, "\n".join(lines))
        painter.setFont(self.font())
        if mark:
            painter.setPen(QColor(color))
            painter.drawText(box.adjusted(0, 0, -5, 0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, mark)

    @staticmethod
    def _wrap(metrics, text: str, width: float, count: int) -> list[str]:
        lines = []
        while text and len(lines) < count - 1:
            end = len(text)
            while end > 1 and metrics.horizontalAdvance(text[:end].rstrip()) > width:
                end -= 1
            if end < len(text) and (space := text.rfind(" ", 0, end + 1)) > 0:
                end = space
            lines.append(text[:end].strip())
            text = text[end:].strip()
        if text:
            lines.append(metrics.elidedText(text, Qt.TextElideMode.ElideRight, int(width)))
        return lines

    def _mark(self, plan: Plan) -> tuple[str, str]:
        if plan.key in self._failed:
            return "×", theme.FAILED
        state = self._states.get(plan.key)
        if state is None:
            return "", ""
        return {State.NEW: "+", State.SAME: "✓", State.DIFFERENT: "≠", State.DUPLICATED: "2"}[state], theme.STATE_COLORS[state]

    # 입력
    def mousePressEvent(self, event) -> None:
        if day := self._day_at(event.position()):
            self.select(day)

    def keyPressEvent(self, event) -> None:
        step = {Qt.Key.Key_Left: -1, Qt.Key.Key_Right: 1, Qt.Key.Key_Up: -7, Qt.Key.Key_Down: 7}.get(event.key())
        if step is None:
            super().keyPressEvent(event)
            return
        last = calendar.monthrange(self.year, self.month)[1]
        number = self.selected.day + step if self.selected else 1
        if 1 <= number <= last:
            self.select(date(self.year, self.month, number))

    def dragEnterEvent(self, event) -> None:
        if event.mimeData().hasFormat(TEMPLATE_MIME):
            event.acceptProposedAction()

    def dragMoveEvent(self, event) -> None:
        self._drop = self._day_at(event.position())
        self.update()
        event.setAccepted(self._drop is not None)

    def dragLeaveEvent(self, _event) -> None:
        self._drop = None
        self.update()

    def dropEvent(self, event) -> None:
        day, self._drop = self._day_at(event.position()), None
        if day:
            self.template_dropped.emit(day, int(bytes(event.mimeData().data(TEMPLATE_MIME))))
            event.acceptProposedAction()

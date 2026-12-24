"""한 달 계획과 등록 상태를 그리는 달력."""

from __future__ import annotations

import calendar
from datetime import date

from PyQt6.QtCore import QPointF, QRect, QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QFont, QPainter, QPen
from PyQt6.QtWidgets import QSizePolicy, QWidget

from ..domain import WEEKDAYS, Plan, SiteRecord, State, holidays_in
from . import theme

HEADER = 30
CHIP = 22
TALL_CHIP = 37  # 자리가 남으면 제목을 두 줄로 보여준다

# 등록하지 않은 계획에는 아무 표시도 하지 않는다. 표시가 적을수록 눈에 띈다.
MARKS = {State.SAME: ("✓", theme.DONE), State.DIFFERENT: ("!", theme.CHECK), State.DUPLICATED: ("!", theme.CHECK)}


class CalendarView(QWidget):
    day_opened = pyqtSignal(object)

    def __init__(self) -> None:
        super().__init__()
        self.setMinimumSize(640, 460)
        self.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        self.setFocusPolicy(Qt.FocusPolicy.StrongFocus)
        self.setMouseTracking(True)
        self.selected: date | None = None
        self._over: date | None = None
        self._focus_template: int | None = None
        self._hint = ""
        self._chips: dict[date, list[Plan | SiteRecord]] = {}
        self._states: dict[tuple, State] = {}
        self._failed: set[tuple] = set()
        self.set_month(date.today().year, date.today().month)

    def set_month(self, year: int, month: int) -> None:
        self.year, self.month = year, month
        self.weeks = calendar.Calendar(calendar.SUNDAY).monthdatescalendar(year, month)
        self.off = holidays_in(year, month)
        self.selected = self._over = None
        self.update()

    def set_plans(self, plans: list[Plan], states: dict[tuple, State], failed: set[tuple],
                  only_on_site: tuple[SiteRecord, ...], hint: str) -> None:
        self._chips = {}
        for item in sorted([*plans, *only_on_site], key=lambda p: p.key):
            self._chips.setdefault(item.day, []).append(item)
        self._states, self._failed, self._hint = states, failed, hint
        self.setAccessibleDescription(f"{self.year}년 {self.month}월, 계획 {len(plans)}건")
        self.update()

    def highlight(self, template_id: int | None) -> None:
        """목록에서 가리킨 교육만 또렷하게 보여준다."""
        self._focus_template = template_id
        self.update()

    def select(self, day: date | None) -> None:
        self.selected = day
        self.update()

    def cell_rect(self, day: date) -> QRect:
        for row, week in enumerate(self.weeks):
            if day in week:
                return self._cell(row, week.index(day)).toRect()
        return QRect()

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
            painter.setPen(QColor(theme.HOLIDAY if column == 0 else theme.MUTED))
            painter.drawText(QRectF(column * width, 0, width, HEADER), Qt.AlignmentFlag.AlignCenter, WEEKDAYS[(column - 1) % 7])
        for row, week in enumerate(self.weeks):
            for column, day in enumerate(week):
                self._paint_day(painter, self._cell(row, column), day)
        if self.selected:
            cell = QRectF(self.cell_rect(self.selected))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor(theme.ACCENT), 2))
            painter.drawRect(cell.adjusted(1, 1, -1, -1))
        if self._hint:
            self._paint_hint(painter)

    def _paint_hint(self, painter: QPainter) -> None:
        font = QFont(self.font())
        font.setPointSizeF(12)
        painter.setFont(font)
        area = painter.fontMetrics().boundingRect(QRect(0, 0, 440, 200), Qt.AlignmentFlag.AlignCenter, self._hint)
        box = QRectF(0, 0, area.width() + 64, area.height() + 40)
        box.moveCenter(QPointF(self.width() / 2, self.height() / 2))
        painter.setPen(QPen(QColor(theme.LINE), 1))
        painter.setBrush(QColor(theme.PAPER))
        painter.drawRoundedRect(box, 6, 6)
        painter.setPen(QColor(theme.INK))
        painter.drawText(box, Qt.AlignmentFlag.AlignCenter, self._hint)

    def _paint_day(self, painter: QPainter, cell: QRectF, day: date) -> None:
        inside = day.month == self.month
        if not inside:
            painter.fillRect(cell, QColor(theme.GROUND))
        elif day == self._over:
            painter.fillRect(cell, QColor("#f6f9fc"))
        painter.setBrush(Qt.BrushStyle.NoBrush)
        painter.setPen(QPen(QColor(theme.LINE), 1))
        painter.drawRect(cell)
        if not inside:
            return
        off = day in self.off or day.weekday() == 6
        font = QFont(self.font())
        font.setBold(day == date.today())
        painter.setFont(font)
        painter.setPen(QColor(theme.HOLIDAY if off else theme.INK))
        head = cell.adjusted(8, 5, -7, 0)
        painter.drawText(head, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignLeft, str(day.day))
        painter.setFont(self.font())
        if day in self.off:
            name = painter.fontMetrics().elidedText(self.off[day], Qt.TextElideMode.ElideRight, int(cell.width() - 42))
            painter.drawText(head, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight, name)

        chips = self._chips.get(day, [])
        space = cell.height() - 31
        height = TALL_CHIP if len(chips) * TALL_CHIP <= space else CHIP
        room = max(1, int(space // height))
        shown = chips if len(chips) <= room else chips[: room - 1]
        y = cell.top() + 28
        for chip in shown:
            self._paint_chip(painter, QRectF(cell.left() + 5, y, cell.width() - 10, height - 3), chip)
            y += height
        if len(shown) < len(chips):
            painter.setPen(QColor(theme.MUTED))
            painter.drawText(QRectF(cell.left() + 9, y, cell.width() - 12, CHIP), Qt.AlignmentFlag.AlignVCenter,
                             f"외 {len(chips) - len(shown)}건")

    def _paint_chip(self, painter: QPainter, box: QRectF, item: Plan | SiteRecord) -> None:
        ours = isinstance(item, Plan)
        dim = self._focus_template is not None and not (ours and item.template_id == self._focus_template)
        painter.setOpacity(0.28 if dim else 1)
        mark, color = self._mark(item) if ours else ("", "")
        if ours:
            painter.fillRect(box, QColor("#f1f4f7"))
            painter.fillRect(QRectF(box.left(), box.top(), 4, box.height()), QColor(theme.band(item.template_id)))
        else:
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.setPen(QPen(QColor("#b7c0c9"), 1, Qt.PenStyle.DashLine))
            painter.drawRect(box.adjusted(0.5, 0.5, -0.5, -0.5))
        width = box.width() - (30 if mark else 14)
        font = QFont(self.font())
        font.setPointSizeF(9)
        painter.setFont(font)
        painter.setPen(QColor(theme.INK if ours else theme.MUTED))
        title = item.content.title if ours else item.title
        lines = self._wrap(painter.fontMetrics(), title, width, 2 if box.height() > CHIP else 1)
        painter.drawText(QRectF(box.left() + 9, box.top(), width + 4, box.height()), Qt.AlignmentFlag.AlignVCenter, "\n".join(lines))
        painter.setFont(self.font())
        if mark:
            font = QFont(self.font())
            font.setBold(True)
            painter.setFont(font)
            painter.setPen(QColor(color))
            painter.drawText(box.adjusted(0, 0, -6, 0), Qt.AlignmentFlag.AlignVCenter | Qt.AlignmentFlag.AlignRight, mark)
            painter.setFont(self.font())
        painter.setOpacity(1)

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
        return MARKS.get(self._states.get(plan.key), ("", ""))

    # 입력
    def mouseMoveEvent(self, event) -> None:
        over = self._day_at(event.position())
        if over != self._over:
            self._over = over
            self.setCursor(Qt.CursorShape.PointingHandCursor if over else Qt.CursorShape.ArrowCursor)
            self.update()

    def leaveEvent(self, _event) -> None:
        self._over = None
        self.update()

    def mouseReleaseEvent(self, event) -> None:
        if event.button() == Qt.MouseButton.LeftButton and (day := self._day_at(event.position())):
            self.select(day)
            self.day_opened.emit(day)

    def keyPressEvent(self, event) -> None:
        if event.key() in (Qt.Key.Key_Return, Qt.Key.Key_Enter, Qt.Key.Key_Space) and self.selected:
            self.day_opened.emit(self.selected)
            return
        step = {Qt.Key.Key_Left: -1, Qt.Key.Key_Right: 1, Qt.Key.Key_Up: -7, Qt.Key.Key_Down: 7}.get(event.key())
        if step is None:
            super().keyPressEvent(event)
            return
        number = self.selected.day + step if self.selected else 1
        if 1 <= number <= calendar.monthrange(self.year, self.month)[1]:
            self.select(date(self.year, self.month, number))

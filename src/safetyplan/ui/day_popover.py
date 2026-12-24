"""날짜를 누르면 그 자리에 뜨는 창. 그날에만 넣고 빼고 고친다."""

from __future__ import annotations

from datetime import date

from PyQt6.QtCore import QPoint, QRect, Qt, pyqtSignal
from PyQt6.QtWidgets import QFrame, QLabel, QVBoxLayout, QWidget

from ..domain import WEEKDAYS
from .rows import RowData, Rows

WIDTH = 330


class DayPopover(QFrame):
    closed = pyqtSignal()

    def __init__(self, parent: QWidget) -> None:
        super().__init__(parent, Qt.WindowType.Popup)
        self.setObjectName("popover")
        self.setFixedWidth(WIDTH)
        self.day: date | None = None
        self.title = QLabel()
        self.title.setObjectName("heading")
        self.note = QLabel()
        self.note.setObjectName("muted")
        self.note.setWordWrap(True)
        self.rows = Rows()
        head = QVBoxLayout()
        head.setContentsMargins(16, 14, 16, 8)
        head.setSpacing(2)
        head.addWidget(self.title)
        head.addWidget(self.note)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(1, 1, 1, 8)
        layout.setSpacing(0)
        layout.addLayout(head)
        layout.addWidget(self.rows)

    def show_day(self, day: date, holiday: str, items: list[RowData], busy: bool) -> None:
        self.day = day
        self.title.setText(f"{day.month}월 {day.day}일 {WEEKDAYS[day.weekday()]}요일" + (f", {holiday}" if holiday else ""))
        self.note.setText("등록하는 동안에는 바꿀 수 없습니다." if busy else
                          "체크한 교육이 이 날에만 들어갑니다." if items else "교육 목록이 비어 있습니다.")
        self.rows.show_rows(items)
        self.rows.layout_.activate()
        self.layout().activate()
        self.setFixedHeight(self.layout().totalHeightForWidth(WIDTH))

    def place(self, cell: QRect, area: QRect) -> None:
        """칸의 오른쪽에, 자리가 없으면 왼쪽에 둔다. 둘 다 화면 좌표다."""
        x = cell.right() + 4 if cell.right() + 4 + WIDTH <= area.right() else cell.left() - 4 - WIDTH
        y = max(area.top(), min(cell.top(), area.bottom() - self.height()))
        self.move(QPoint(x, y))

    def hideEvent(self, event) -> None:
        super().hideEvent(event)
        self.closed.emit()

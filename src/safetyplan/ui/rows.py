"""체크박스, 설명, 더보기 메뉴로 된 한 줄. 교육 목록과 날짜 창이 함께 쓴다."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from PyQt6.QtCore import QRectF, Qt, pyqtSignal
from PyQt6.QtGui import QColor, QIcon, QPainter
from PyQt6.QtWidgets import QCheckBox, QFrame, QHBoxLayout, QLabel, QMenu, QToolButton, QVBoxLayout, QWidget

from . import theme


@dataclass(frozen=True)
class RowData:
    key: object
    title: str
    lines: tuple[tuple[str, str], ...]  # (글, 색)
    band: str
    check: Qt.CheckState
    actions: tuple[tuple[str, Callable[[], None]], ...] = ()
    enabled: bool = True
    checkable: bool = True


class Row(QFrame):
    toggled = pyqtSignal(object)
    hovered = pyqtSignal(object)

    def __init__(self) -> None:
        super().__init__()
        self.data: RowData | None = None
        self._over = False
        self.box = QCheckBox()
        # 상태는 창이 정한다. 상자는 눌렸다는 사실만 알린다.
        self.box.clicked.connect(self._clicked)
        self.title = QLabel()
        self.title.setObjectName("strong")
        self.title.setWordWrap(True)
        self.lines: list[QLabel] = []
        self.text = QVBoxLayout()
        self.text.setSpacing(1)
        self.text.addWidget(self.title)
        self.more = QToolButton()
        self.more.setObjectName("dots")
        self.more.setIcon(QIcon(theme.DOTS))
        self.more.clicked.connect(self._open_menu)
        layout = QHBoxLayout(self)
        layout.setContentsMargins(16, 10, 8, 10)
        layout.setSpacing(10)
        layout.addWidget(self.box, 0, Qt.AlignmentFlag.AlignTop)
        layout.addLayout(self.text, 1)
        layout.addWidget(self.more, 0, Qt.AlignmentFlag.AlignTop)

    def show_data(self, data: RowData) -> None:
        if data == self.data:
            self.box.setCheckState(data.check)
            return
        self.data = data
        on = data.check != Qt.CheckState.Unchecked
        self.box.setTristate(data.check == Qt.CheckState.PartiallyChecked)
        self.box.setCheckState(data.check)
        self.box.setVisible(data.checkable)
        self.box.setEnabled(data.enabled)
        self.box.setAccessibleName(", ".join([data.title, *(text for text, _ in data.lines)]))
        self.title.setText(data.title)
        self.title.setStyleSheet("" if on else f"color: {theme.MUTED}; font-weight: 400;")
        while len(self.lines) < len(data.lines):
            label = QLabel()
            label.setWordWrap(True)
            self.lines.append(label)
            self.text.addWidget(label)
        for index, label in enumerate(self.lines):
            label.setVisible(index < len(data.lines))
            if index < len(data.lines):
                text, color = data.lines[index]
                label.setText(text)
                label.setStyleSheet(f"color: {color if on else theme.MUTED};")
        self.more.setVisible(bool(data.actions))
        self.more.setEnabled(data.enabled)
        self.more.setAccessibleName(f"{data.title} 더보기")
        self.setCursor(Qt.CursorShape.PointingHandCursor if data.enabled and data.checkable else Qt.CursorShape.ArrowCursor)
        self.update()

    def _clicked(self) -> None:
        key, check = self.data.key, self.data.check
        self.box.setCheckState(check)
        self.toggled.emit(key)

    def menu(self) -> QMenu:
        menu = QMenu(self)
        for text, action in self.data.actions:
            menu.addAction(text, action)
        return menu

    def _open_menu(self) -> None:
        self.menu().exec(self.more.mapToGlobal(self.more.rect().bottomLeft()))

    def contextMenuEvent(self, event) -> None:
        if self.data.actions and self.data.enabled:
            self.menu().exec(event.globalPos())

    def mouseReleaseEvent(self, event) -> None:
        inside = self.rect().contains(event.position().toPoint())
        if event.button() == Qt.MouseButton.LeftButton and inside and self.data.enabled and self.data.checkable:
            self.toggled.emit(self.data.key)

    def enterEvent(self, _event) -> None:
        self._over = True
        self.hovered.emit(self.data.key)
        self.update()

    def leaveEvent(self, _event) -> None:
        self._over = False
        self.hovered.emit(None)
        self.update()

    def paintEvent(self, _event) -> None:
        painter = QPainter(self)
        if self._over and self.data.enabled:
            painter.fillRect(self.rect(), QColor("#f3f7fb"))
        on = self.data.check != Qt.CheckState.Unchecked
        painter.fillRect(QRectF(0, 8, 4, self.height() - 16), QColor(self.data.band if on else theme.LINE))
        painter.fillRect(QRectF(16, self.height() - 1, self.width() - 32, 1), QColor("#edf0f3"))


class Rows(QWidget):
    """줄을 새로 만들지 않고 내용만 바꿔, 누른 자리의 초점이 사라지지 않게 한다."""

    toggled = pyqtSignal(object)
    hovered = pyqtSignal(object)

    def __init__(self) -> None:
        super().__init__()
        self.layout_ = QVBoxLayout(self)
        self.layout_.setContentsMargins(0, 0, 0, 0)
        self.layout_.setSpacing(0)
        self.rows: dict[object, Row] = {}

    def show_rows(self, items: list[RowData]) -> None:
        keys = [item.key for item in items]
        for key in [k for k in self.rows if k not in keys]:
            row = self.rows.pop(key)
            self.layout_.removeWidget(row)
            row.hide()
            row.deleteLater()
        for index, item in enumerate(items):
            row = self.rows.get(item.key)
            if row is None:
                row = self.rows[item.key] = Row()
                row.toggled.connect(self.toggled)
                row.hovered.connect(self.hovered)
            if self.layout_.indexOf(row) != index:
                self.layout_.insertWidget(index, row)
            row.show_data(item)
        self.rows = {key: self.rows[key] for key in keys}

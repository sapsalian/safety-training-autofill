"""교육 편집 창과 로그인 창."""

from __future__ import annotations

from collections.abc import Callable

from PyQt6.QtCore import Qt, QTime
from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QCompleter, QDialog, QDialogButtonBox, QFormLayout, QHBoxLayout, QLabel, QLineEdit,
    QPushButton, QTextEdit, QTimeEdit, QVBoxLayout, QWidget,
)

from ..domain import WEEKDAYS, Content, Rule, Template


def _buttons(dialog: QDialog, ok: str) -> QDialogButtonBox:
    box = QDialogButtonBox()
    accept = box.addButton(ok, QDialogButtonBox.ButtonRole.AcceptRole)
    accept.setObjectName("primary")
    box.addButton("취소", QDialogButtonBox.ButtonRole.RejectRole)
    box.accepted.connect(dialog.accept)
    box.rejected.connect(dialog.reject)
    return box


class ContentDialog(QDialog):
    """교육 내용을 고친다. rule을 주면 반복 규칙도 함께 고친다."""

    def __init__(self, parent: QWidget | None, heading: str, content: Content, rule: Rule | None,
                 month: tuple[int, int], suggest: Callable[[str], list[str]]) -> None:
        super().__init__(parent)
        self.setWindowTitle(heading)
        self.setMinimumWidth(520)
        self.month = month
        self.has_rule = rule is not None
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.setVerticalSpacing(10)

        self.lines: dict[str, QLineEdit] = {}
        for name in ("title", "trainer", "place", "trainee"):
            line = QLineEdit(getattr(content, name))
            completer = QCompleter(suggest(name), line)
            completer.setFilterMode(Qt.MatchFlag.MatchContains)
            completer.setCaseSensitivity(Qt.CaseSensitivity.CaseInsensitive)
            line.setCompleter(completer)
            self.lines[name] = line
        self.kind = QComboBox()
        self.kind.addItems(["교육", "회의"])
        self.kind.setCurrentText(content.kind)
        self.executed = QComboBox()
        self.executed.addItems(["선택", "이행", "미이행"])
        self.executed.setCurrentText(content.executed)
        self.start = QTimeEdit(QTime.fromString(content.start_time, "HH:mm"))
        self.end = QTimeEdit(QTime.fromString(content.end_time, "HH:mm"))
        for box in (self.start, self.end):
            box.setDisplayFormat("HH:mm")
            box.setButtonSymbols(QTimeEdit.ButtonSymbols.NoButtons)
            box.setFixedWidth(70)
        self.detail = QTextEdit()
        self.detail.setPlainText(content.detail)
        self.detail.setFixedHeight(84)
        self.detail.setTabChangesFocus(True)

        times = QHBoxLayout()
        times.addWidget(self.start)
        times.addWidget(QLabel("부터"))
        times.addWidget(self.end)
        times.addWidget(QLabel("까지"))
        times.addStretch()
        form.addRow("제목", self.lines["title"])
        form.addRow("교육구분", self.kind)
        form.addRow("시간", times)
        form.addRow("강사", self.lines["trainer"])
        form.addRow("장소", self.lines["place"])
        form.addRow("대상자", self.lines["trainee"])
        form.addRow("실행사항", self.detail)
        form.addRow("실행구분", self.executed)

        if rule is not None:
            self.weekdays = self._toggles(WEEKDAYS, rule.weekdays, 0)
            self.weeks = self._toggles(["1번째", "2번째", "3번째", "4번째", "5번째"], rule.weeks, 1)
            self.skip = QCheckBox("공휴일에는 넣지 않기")
            self.skip.setChecked(rule.skip_holidays)
            self.skip.toggled.connect(self._preview)
            self.preview = QLabel()
            self.preview.setObjectName("muted")
            form.addRow("요일", self._row(self.weekdays))
            form.addRow("매달 몇 번째", self._row(self.weeks))
            form.addRow("", self.skip)
            form.addRow("", self.preview)

        self.error = QLabel()
        self.error.setObjectName("error")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.addLayout(form)
        layout.addWidget(self.error)
        layout.addWidget(_buttons(self, "저장"))
        if rule is not None:
            self._preview()

    def _toggles(self, names, on: frozenset[int], first: int) -> list[QPushButton]:
        buttons = []
        for index, name in enumerate(names, first):
            button = QPushButton(name)
            button.setCheckable(True)
            button.setChecked(index in on)
            button.setProperty("index", index)
            button.setStyleSheet("padding: 5px 9px;")
            button.toggled.connect(self._preview)
            buttons.append(button)
        return buttons

    @staticmethod
    def _row(buttons: list[QPushButton]) -> QHBoxLayout:
        row = QHBoxLayout()
        row.setSpacing(4)
        for button in buttons:
            row.addWidget(button)
        row.addStretch()
        return row

    def _preview(self) -> None:
        if hasattr(self, "preview"):
            rule = self.rule()
            count = len(rule.dates(*self.month))
            self.preview.setText(f"{rule.describe()}. {self.month[1]}월에는 {count}일입니다.")

    def rule(self) -> Rule:
        def on(buttons):
            return frozenset(b.property("index") for b in buttons if b.isChecked())
        return Rule(on(self.weekdays), on(self.weeks), self.skip.isChecked())

    def content(self) -> Content:
        texts = {name: line.text().strip() for name, line in self.lines.items()}
        return Content(kind=self.kind.currentText(), start_time=self.start.time().toString("HH:mm"),
                       end_time=self.end.time().toString("HH:mm"), detail=self.detail.toPlainText().strip(),
                       executed=self.executed.currentText(), **texts)

    def accept(self) -> None:
        if not self.lines["title"].text().strip():
            self.error.setText("제목을 입력하세요.")
        elif self.start.time() >= self.end.time():
            self.error.setText("끝나는 시간이 시작 시간보다 늦어야 합니다.")
        else:
            super().accept()


class LoginDialog(QDialog):
    def __init__(self, parent: QWidget | None, url: str, user: str, show_browser: bool) -> None:
        super().__init__(parent)
        self.setWindowTitle("사이트 로그인")
        self.setMinimumWidth(400)
        self.url, self.user, self.password = QLineEdit(url), QLineEdit(user), QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.show_browser = QCheckBox("등록하는 동안 브라우저 창 보기")
        self.show_browser.setChecked(show_browser)
        form = QFormLayout()
        form.addRow("사이트 주소", self.url)
        form.addRow("아이디", self.user)
        form.addRow("비밀번호", self.password)
        form.addRow("", self.show_browser)
        note = QLabel("비밀번호는 저장하지 않습니다. 프로그램을 끄면 지워집니다.")
        note.setObjectName("muted")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(22, 20, 22, 18)
        layout.setSpacing(14)
        layout.addLayout(form)
        layout.addWidget(note)
        layout.addWidget(_buttons(self, "로그인"))
        (self.password if user else self.user).setFocus()

    def accept(self) -> None:
        if self.url.text().strip() and self.user.text().strip() and self.password.text():
            super().accept()


def edit_template(parent, template: Template, month, suggest, heading: str) -> Template | None:
    dialog = ContentDialog(parent, heading, template.content, template.rule, month, suggest)
    if dialog.exec():
        return Template(dialog.content(), dialog.rule(), template.id)
    return None

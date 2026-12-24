"""교육 편집, 로그인, 등록 확인 창."""

from __future__ import annotations

from collections import Counter
from collections.abc import Callable

from PyQt6.QtCore import Qt, QTime
from PyQt6.QtWidgets import (
    QCheckBox, QComboBox, QCompleter, QDialog, QDialogButtonBox, QFormLayout, QGridLayout, QHBoxLayout, QLabel,
    QLineEdit, QPushButton, QTextEdit, QTimeEdit, QVBoxLayout, QWidget,
)

from ..domain import WEEKDAYS, Content, Diff, Rule, State, Template
from . import theme


def _buttons(dialog: QDialog, ok: str) -> QDialogButtonBox:
    box = QDialogButtonBox()
    accept = box.addButton(ok, QDialogButtonBox.ButtonRole.AcceptRole)
    accept.setObjectName("primary")
    accept.setDefault(True)
    box.addButton("취소", QDialogButtonBox.ButtonRole.RejectRole)
    box.accepted.connect(dialog.accept)
    box.rejected.connect(dialog.reject)
    return box


def _label(text: str, name: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName(name)
    label.setWordWrap(True)
    return label


class ContentDialog(QDialog):
    """교육 내용을 고친다. rule을 주면 반복 규칙도 함께 고친다."""

    def __init__(self, parent: QWidget | None, heading: str, note: str, content: Content, rule: Rule | None,
                 month: tuple[int, int], suggest: Callable[[str], list[str]]) -> None:
        super().__init__(parent)
        self.setWindowTitle(heading)
        self.setMinimumWidth(540)
        self.month = month
        form = QFormLayout()
        form.setLabelAlignment(Qt.AlignmentFlag.AlignRight)
        form.setHorizontalSpacing(14)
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
        times.setSpacing(8)
        for widget in (self.start, QLabel("부터"), self.end, QLabel("까지")):
            times.addWidget(widget)
        times.addStretch()

        form.addRow("제목", self.lines["title"])
        if rule is not None:
            self.weekdays = self._toggles(WEEKDAYS, rule.weekdays, 0)
            self.weeks = self._toggles(["1번째", "2번째", "3번째", "4번째", "5번째"], rule.weeks, 1)
            self.every = QPushButton("매주")
            self.every.setCheckable(True)
            self.every.setStyleSheet("padding: 5px 10px;")
            self.every.setChecked(not rule.weeks)
            self.every.clicked.connect(self._every_week)
            for button in self.weeks:
                button.clicked.connect(lambda: self.every.setChecked(not self.rule().weeks))
            self.skip = QCheckBox("공휴일에는 넣지 않기")
            self.skip.setChecked(rule.skip_holidays)
            self.skip.toggled.connect(self._preview)
            self.preview = _label("", "muted")
            form.addRow("요일", self._row(self.weekdays))
            form.addRow("반복", self._row([self.every, *self.weeks]))
            form.addRow("", self.skip)
            form.addRow("", self.preview)
        form.addRow("시간", times)
        form.addRow("교육구분", self.kind)
        form.addRow("강사", self.lines["trainer"])
        form.addRow("장소", self.lines["place"])
        form.addRow("대상자", self.lines["trainee"])
        form.addRow("실행사항", self.detail)
        form.addRow("실행구분", self.executed)

        self.error = _label("", "error")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 22, 26, 20)
        layout.setSpacing(12)
        layout.addWidget(_label(heading, "heading"))
        if note:
            layout.addWidget(_label(note, "muted"))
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
            button.setStyleSheet("padding: 5px 10px;")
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

    def _every_week(self) -> None:
        for button in self.weeks:
            button.setChecked(False)
        self.every.setChecked(True)

    def _preview(self) -> None:
        if not hasattr(self, "preview"):
            return
        days = [str(day.day) for day in self.rule().dates(*self.month)]
        shown = ", ".join(days[:8]) + (" …" if len(days) > 8 else "")
        self.preview.setText(f"{self.month[1]}월에는 {len(days)}일: {shown}" if days else f"{self.month[1]}월에는 해당하는 날이 없습니다.")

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
        elif hasattr(self, "weekdays") and not self.rule().weekdays:
            self.error.setText("요일을 하나 이상 고르세요.")
        else:
            super().accept()


def edit_template(parent, template: Template, month, suggest) -> Template | None:
    new = template.id is None
    dialog = ContentDialog(parent, "새 교육" if new else "교육 편집", "", template.content, template.rule, month, suggest)
    return Template(dialog.content(), dialog.rule(), template.id) if dialog.exec() else None


class LoginDialog(QDialog):
    def __init__(self, parent: QWidget | None, url: str, user: str, show_browser: bool) -> None:
        super().__init__(parent)
        self.setWindowTitle("사이트 로그인")
        self.setMinimumWidth(420)
        self.url, self.user, self.password = QLineEdit(url), QLineEdit(user), QLineEdit()
        self.password.setEchoMode(QLineEdit.EchoMode.Password)
        self.show_browser = QCheckBox("등록하는 동안 브라우저 창 보기")
        self.show_browser.setChecked(show_browser)
        form = QFormLayout()
        form.setHorizontalSpacing(14)
        form.setVerticalSpacing(10)
        form.addRow("아이디", self.user)
        form.addRow("비밀번호", self.password)
        form.addRow("사이트 주소", self.url)
        form.addRow("", self.show_browser)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 22, 26, 20)
        layout.setSpacing(14)
        layout.addWidget(_label("사이트 로그인", "heading"))
        layout.addWidget(_label("먼저 사이트에 무엇이 있는지 확인합니다. 등록하기 전에 다시 여쭤봅니다.", "muted"))
        layout.addLayout(form)
        layout.addWidget(_label("비밀번호는 저장하지 않습니다. 프로그램을 끄면 지워집니다.", "muted"))
        layout.addWidget(_buttons(self, "로그인"))
        (self.password if user else self.user).setFocus()

    def accept(self) -> None:
        for line in (self.user, self.password, self.url):
            if not line.text().strip():
                line.setFocus()
                return
        super().accept()


class ConfirmDialog(QDialog):
    """사이트를 확인한 결과와 이제 할 일을 보여준다."""

    def __init__(self, parent: QWidget | None, month: int, diff: Diff) -> None:
        super().__init__(parent)
        self.setWindowTitle("사이트에 등록")
        self.setMinimumWidth(480)
        missing = diff.missing
        kinds = Counter(plan.content.title for plan in missing)
        different = len(diff.with_state(State.DIFFERENT))
        rows = [("새로 등록", len(missing), theme.ACCENT, "\n".join(f"{title} {count}건" for title, count in kinds.items()))]
        if same := len(diff.with_state(State.SAME)):
            rows.append(("이미 등록됨", same, theme.DONE, "건너뜁니다."))
        if different:
            rows.append(("내용 다름", different, theme.CHECK, "사이트의 내용을 그대로 둡니다. 달력의 ! 표시에서 확인하세요."))
        if doubled := len(diff.with_state(State.DUPLICATED)):
            rows.append(("사이트에 중복", doubled, theme.CHECK, "사이트에서 직접 지워야 합니다."))
        if diff.only_on_site:
            rows.append(("사이트에만 있음", len(diff.only_on_site), theme.MUTED, "달력에 없는 계획입니다. 그대로 둡니다."))
        grid = QGridLayout()
        grid.setHorizontalSpacing(18)
        grid.setVerticalSpacing(12)
        grid.setColumnStretch(2, 1)
        for index, (name, count, color, note) in enumerate(rows):
            grid.addWidget(_label(name, "strong"), index, 0, Qt.AlignmentFlag.AlignTop)
            number = QLabel(f"{count}건")
            number.setStyleSheet(f"color: {color}; font-weight: 700;")
            grid.addWidget(number, index, 1, Qt.AlignmentFlag.AlignTop | Qt.AlignmentFlag.AlignRight)
            grid.addWidget(_label(note, "muted"), index, 2, Qt.AlignmentFlag.AlignTop)
        layout = QVBoxLayout(self)
        layout.setContentsMargins(26, 22, 26, 20)
        layout.setSpacing(18)
        layout.addWidget(_label(f"{month}월 계획 {len(missing)}건을 등록할까요?", "heading"))
        layout.addLayout(grid)
        layout.addWidget(_buttons(self, f"{len(missing)}건 등록"))

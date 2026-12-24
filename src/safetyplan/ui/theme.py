"""색과 스타일. 상태 색은 상태에만 쓰고, 교육 구분은 왼쪽 띠 색으로 한다."""

from pathlib import Path

from ..domain import State

ARROW = (Path(__file__).parent / "arrow.svg").as_posix()

INK = "#1f2933"
MUTED = "#66727f"
LINE = "#d9dee4"
PAPER = "#ffffff"
GROUND = "#f3f5f7"
ACCENT = "#1f5fa8"
HOLIDAY = "#b4322b"

BANDS = ("#3b78b8", "#c27c1a", "#4c8a57", "#8a5aa3", "#2f8c8c", "#a8554e")

STATE_COLORS = {
    State.NEW: "#1f5fa8", State.SAME: "#2f7a45", State.DIFFERENT: "#a86412", State.DUPLICATED: "#a86412",
}
FAILED = "#b4322b"

STYLE = f"""
* {{ font-family: "Malgun Gothic"; font-size: 10pt; color: {INK}; }}
QMainWindow, QDialog {{ background: {GROUND}; }}
QLabel#month {{ font-size: 17pt; font-weight: 700; }}
QLabel#section {{ font-size: 11pt; font-weight: 700; }}
QLabel#muted {{ color: {MUTED}; }}
QLabel#error {{ color: {HOLIDAY}; }}
QPushButton, QToolButton {{ background: {PAPER}; border: 1px solid #c3cad2; border-radius: 4px; padding: 6px 12px; }}
QPushButton:hover, QToolButton:hover {{ border-color: {ACCENT}; }}
QPushButton:focus, QToolButton:focus {{ border: 1px solid {ACCENT}; }}
QPushButton:disabled, QToolButton:disabled {{ color: #9aa4af; background: #eceff2; }}
QPushButton:checked {{ background: #dbe8f6; border-color: {ACCENT}; font-weight: 700; }}
QPushButton#primary {{ background: {ACCENT}; border-color: {ACCENT}; color: white; font-weight: 700; padding: 8px 18px; }}
QPushButton#primary:hover {{ background: #194f8c; }}
QPushButton#primary:disabled {{ background: #a9bdd3; border-color: #a9bdd3; }}
QToolButton::menu-indicator {{ image: none; }}
QLineEdit, QTextEdit, QComboBox, QTimeEdit {{ background: {PAPER}; border: 1px solid #c3cad2; border-radius: 4px; padding: 5px 7px; }}
QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QTimeEdit:focus {{ border-color: {ACCENT}; }}
QComboBox::drop-down {{ border: 0; width: 24px; }}
QComboBox::down-arrow {{ image: url("{ARROW}"); width: 12px; height: 12px; }}
QListWidget {{ background: {PAPER}; border: 1px solid {LINE}; border-radius: 4px; outline: 0; }}
QListWidget::item {{ border-bottom: 1px solid #edf0f3; }}
QListWidget::item:selected {{ background: #e6eff9; }}
QProgressBar {{ border: 0; background: #dfe4e9; height: 6px; border-radius: 3px; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 3px; }}
"""


def band(template_id: int | None) -> str:
    return BANDS[(template_id or 0) % len(BANDS)]

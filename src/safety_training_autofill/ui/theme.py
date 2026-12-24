"""색과 스타일. 교육은 왼쪽 띠 색으로, 등록 상태는 기호와 상태 색으로 구분한다."""

from pathlib import Path

HERE = Path(__file__).parent.as_posix()
ARROW, TICK, DASH, DOTS = (f"{HERE}/{name}.svg" for name in ("arrow", "check", "dash", "dots"))

INK = "#1f2933"
MUTED = "#66727f"
FAINT = "#98a3ae"
LINE = "#d9dee4"
PAPER = "#ffffff"
GROUND = "#f3f5f7"
ACCENT = "#1f5fa8"
HOLIDAY = "#b4322b"

DONE = "#2f7a45"
CHECK = "#a86412"
FAILED = "#b4322b"

BANDS = ("#3b78b8", "#c27c1a", "#4c8a57", "#8a5aa3", "#2f8c8c", "#a8554e")

STYLE = f"""
* {{ font-family: "Malgun Gothic"; font-size: 10pt; color: {INK}; }}
QMainWindow, QDialog {{ background: {GROUND}; }}
QLabel {{ background: transparent; }}
QLabel#month {{ font-size: 18pt; font-weight: 700; }}
QLabel#heading {{ font-size: 13pt; font-weight: 700; }}
QLabel#strong {{ font-weight: 700; }}
QLabel#muted {{ color: {MUTED}; }}
QLabel#error {{ color: {FAILED}; }}
QPushButton, QToolButton {{ background: {PAPER}; border: 1px solid #c3cad2; border-radius: 5px; padding: 6px 13px; }}
QPushButton:hover, QToolButton:hover {{ border-color: {ACCENT}; }}
QPushButton:focus, QToolButton:focus {{ border-color: {ACCENT}; }}
QPushButton:disabled {{ color: {FAINT}; background: #eceff2; }}
QPushButton:checked {{ background: #dbe8f6; border-color: {ACCENT}; font-weight: 700; }}
QPushButton#primary {{ background: {ACCENT}; border-color: {ACCENT}; color: white; font-weight: 700; padding: 10px 24px; }}
QPushButton#primary:hover, QPushButton#primary:focus {{ background: #174a86; }}
QPushButton#primary:disabled {{ background: #b4c4d6; border-color: #b4c4d6; }}
QPushButton#link {{ background: transparent; border: 0; color: {ACCENT}; font-weight: 700; padding: 4px 6px; }}
QPushButton#link:hover, QPushButton#link:focus {{ text-decoration: underline; }}
QPushButton#step {{ font-size: 13pt; padding: 1px 0 4px 0; min-width: 34px; max-width: 34px; }}
QToolButton#dots {{ border: 1px solid transparent; background: transparent; padding: 0; font-weight: 700; color: {MUTED};
  min-width: 28px; max-width: 28px; min-height: 26px; }}
QToolButton#dots:hover, QToolButton#dots:focus {{ background: #e3e9ef; color: {INK}; border-color: #c3cad2; }}
QToolButton::menu-indicator {{ image: none; }}
QMenu {{ background: {PAPER}; border: 1px solid #c3cad2; padding: 4px; }}
QMenu::item {{ padding: 6px 26px 6px 14px; }}
QMenu::item:selected {{ background: #e6eff9; }}
QLineEdit, QTextEdit, QComboBox, QTimeEdit {{ background: {PAPER}; border: 1px solid #c3cad2; border-radius: 4px; padding: 5px 7px; }}
QLineEdit:focus, QTextEdit:focus, QComboBox:focus, QTimeEdit:focus {{ border-color: {ACCENT}; }}
QCheckBox {{ spacing: 8px; }}
QCheckBox::indicator {{ width: 18px; height: 18px; border: 1px solid #8794a1; border-radius: 4px; background: {PAPER}; }}
QCheckBox::indicator:hover, QCheckBox::indicator:focus {{ border: 2px solid {ACCENT}; width: 16px; height: 16px; }}
QCheckBox::indicator:checked {{ background: {ACCENT}; border-color: {ACCENT}; image: url("{TICK}"); }}
QCheckBox::indicator:indeterminate {{ background: {ACCENT}; border-color: {ACCENT}; image: url("{DASH}"); }}
QCheckBox::indicator:disabled {{ border-color: #c3cad2; }}
QCheckBox::indicator:checked:disabled, QCheckBox::indicator:indeterminate:disabled {{ background: #a9b9ca; border-color: #a9b9ca; }}
QComboBox::drop-down {{ border: 0; width: 24px; }}
QComboBox::down-arrow {{ image: url("{ARROW}"); width: 12px; height: 12px; }}
QScrollArea {{ border: 0; background: transparent; }}
QFrame#panel, QFrame#footer {{ background: {PAPER}; border: 1px solid {LINE}; border-radius: 6px; }}
QFrame#popover {{ background: {PAPER}; border: 1px solid #aeb8c2; }}
QProgressBar {{ border: 0; background: #dfe4e9; max-height: 6px; border-radius: 3px; }}
QProgressBar::chunk {{ background: {ACCENT}; border-radius: 3px; }}
"""


def band(template_id: int | None) -> str:
    return BANDS[(template_id or 0) % len(BANDS)]

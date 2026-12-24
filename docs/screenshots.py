"""README에 넣을 화면을 만든다. 창을 띄우지 않고 그림으로 저장한다."""

import sys
from dataclasses import replace
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "bench")]

from after import TEMPLATES  # noqa: E402
from PyQt6.QtGui import QPainter  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from safety_training_autofill.domain import Content, Rule, Template, record_of  # noqa: E402
from safety_training_autofill.store import Store  # noqa: E402
from safety_training_autofill.ui import theme  # noqa: E402
from safety_training_autofill.ui.main_window import MainWindow  # noqa: E402

OUT = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "docs/images"
app = QApplication([])
app.setStyleSheet(theme.STYLE)
store = Store(":memory:")
for template in [*TEMPLATES, Template(
    Content("정기 안전보건교육", "교육", "안전관리자", "13:00", "15:00", "안전교육장", "전 근로자", "이달의 재해 사례"),
    Rule(frozenset({2}), frozenset({1, 3})),
)]:
    store.save_template(template)
window = MainWindow(store, 2022, 8)
for row in (1, 2, 3):
    window.toggle_month(row)
window.toggle_day(("plan", 1, next(p.key for p in window.plans if p.template_id == 1 and p.day.day == 26)))

records = []
for plan in window.plans:
    if plan.day <= date(2022, 8, 17):
        record = record_of(plan)
        if plan.day == date(2022, 8, 17) and plan.template_id == 3:
            record = replace(record, place="현장 사무실")
        records.append(record)
records.append(replace(records[0], day=date(2022, 8, 17), title="신규 채용자 교육", start_time="10:00", end_time="11:00"))
window._remember_site(records)
window.refresh()
window.say("")
window.show()
app.processEvents()


def with_popup(day: date, name: str) -> None:
    """날짜 창은 별도 창이라 본 화면 위에 겹쳐 그린다."""
    window.open_day(day)
    app.processEvents()
    image = window.grab()
    painter = QPainter(image)
    painter.drawPixmap(window.mapFromGlobal(window.popover.pos()), window.popover.grab())
    painter.end()
    image.save(str(OUT / f"{name}.png"))
    window.popover.hide()


with_popup(date(2022, 8, 17), "calendar")

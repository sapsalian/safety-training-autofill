"""README에 넣을 화면을 만든다. 창을 띄우지 않고 그림으로 저장한다."""

import sys
from dataclasses import replace
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path[:0] = [str(ROOT / "src"), str(ROOT / "bench")]

from after import TEMPLATES  # noqa: E402
from PyQt6.QtWidgets import QApplication  # noqa: E402

from safetyplan.domain import Content, Rule, SiteRecord, Template, compare  # noqa: E402
from safetyplan.store import Store  # noqa: E402
from safetyplan.ui import theme  # noqa: E402
from safetyplan.ui.dialogs import ContentDialog  # noqa: E402
from safetyplan.ui.main_window import MainWindow  # noqa: E402

app = QApplication([])
app.setStyleSheet(theme.STYLE)
store = Store(":memory:")
for template in [*TEMPLATES, Template(
    Content("정기 안전보건교육", "교육", "안전관리자", "13:00", "15:00", "안전교육장", "전 근로자", "이달의 재해 사례"),
    Rule(frozenset({2}), frozenset({1, 3})),
)]:
    store.save_template(template)
window = MainWindow(store, 2022, 8)
for row in range(3):
    window.library.setCurrentRow(row)
    window.place_template()

records = []
for plan in window.plans:
    c = plan.content
    if plan.day <= date(2022, 8, 17):
        place = "현장 사무실" if plan.day == date(2022, 8, 17) and c.start_time == "13:00" else c.place
        records.append(SiteRecord(plan.day, c.title, c.kind, c.trainer, c.start_time, c.end_time, place, c.trainee))
records.append(replace(records[0], day=date(2022, 8, 17), title="신규 채용자 교육", start_time="10:00", end_time="11:00"))
window.on_compared(compare(window.plans, records), records)
window.calendar.select(date(2022, 8, 17))
window.library.setCurrentRow(2)
window.ensurePolished()
window.grab()
window.grab().save(str(ROOT / "docs/images/calendar.png"))

template = store.templates()[2]
dialog = ContentDialog(window, "교육 편집", template.content, template.rule, (2022, 8), store.used_values)
dialog.grab().save(str(ROOT / "docs/images/template.png"))

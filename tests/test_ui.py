"""화면을 띄우지 않고 실제 창으로 계획 짜기부터 등록까지 확인한다."""

import os
import threading
from dataclasses import replace

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import pytest
from app import create_app
from PyQt6.QtCore import QEventLoop, Qt, QTimer
from PyQt6.QtTest import QTest
from PyQt6.QtWidgets import QApplication
from werkzeug.serving import make_server

from safety_training_autofill.domain import Content, Rule, State, Template, record_of
from safety_training_autofill.store import Store
from safety_training_autofill.ui.main_window import OFF, ON, SOME, MainWindow
from safety_training_autofill.ui.worker import Account

MONDAYS = Template(Content("MSDS 교육", trainer="보건관리자", place="교육장"), Rule(frozenset({0})))
FRIDAYS = Template(Content("안전 회의", "회의", start_time="15:00", end_time="16:00"), Rule(frozenset({4})))


@pytest.fixture
def window():
    app = QApplication.instance() or QApplication([])
    store = Store(":memory:")
    for template in (MONDAYS, FRIDAYS):
        store.save_template(template)
    window = MainWindow(store, 2022, 8)
    window.app = app
    window.show()
    yield window
    window.close()


def days(window, template_id=1):
    return [p.day.day for p in window.plans if p.template_id == template_id]


def click(widget):
    QTest.mouseClick(widget, Qt.MouseButton.LeftButton)


def finish(window):
    loop = QEventLoop()
    window.worker.finished.connect(loop.quit)
    QTimer.singleShot(60_000, loop.quit)
    loop.exec()
    window.app.processEvents()
    assert window.worker is None


def test_checkbox_and_row_both_toggle_month(window):
    row = window.library.rows[1]
    click(row.box)
    assert days(window) == [1, 8, 22, 29]
    assert row.box.checkState() == ON
    click(row)
    assert days(window) == []
    assert row.box.checkState() == OFF


def test_trainings_are_independent(window):
    window.toggle_month(1)
    window.toggle_month(2)
    window.toggle_month(1)
    assert days(window, 1) == []
    assert days(window, 2) == [5, 12, 19, 26]


def test_one_day_makes_partial_check_then_fills(window):
    window.toggle_month(1)
    window.open_day(window.plans[0].day)
    [plan_row] = [r for k, r in window.popover.rows.rows.items() if k[0] == "plan"]
    click(plan_row.box)
    assert days(window) == [8, 22, 29]
    assert window.library.rows[1].box.checkState() == SOME
    assert "4일 중 3일" in window.library.rows[1].lines[0].text()
    window.toggle_month(1)
    assert sorted(days(window)) == [1, 8, 22, 29]


def test_undo_restores_each_step(window):
    window.toggle_month(1)
    window.toggle_month(2)
    window.undo()
    assert (days(window, 1), days(window, 2)) == ([1, 8, 22, 29], [])
    window.undo()
    assert window.plans == []


def test_edit_updates_month_but_not_hand_edited_day(window):
    window.toggle_month(1)
    first = window.plans[0]
    window.change_plan(first, replace(first.content, place="현장 사무실"))
    old = window.template(1)
    window.change_template(old, Template(replace(old.content, place="새 교육장"), Rule(frozenset({1})), 1))
    assert {(p.day.day, p.content.place) for p in window.plans} == {
        (1, "현장 사무실"), (2, "새 교육장"), (9, "새 교육장"), (16, "새 교육장"), (23, "새 교육장"), (30, "새 교육장")}
    window.undo()
    assert window.template(1) == old
    assert sorted(days(window)) == [1, 8, 22, 29]


def test_delete_can_be_undone(window):
    window.toggle_month(1)
    window.delete_template(window.template(1))
    assert list(window.library.rows) == [2]
    assert window.plans == []
    window.undo()
    layout = window.library.layout_
    assert [layout.itemAt(i).widget().data.key for i in range(layout.count())] == [1, 2]
    assert days(window) == [1, 8, 22, 29]


def test_known_site_state_survives_changes_and_reopening(window):
    window.toggle_month(1)
    window._remember_site([record_of(p) for p in window.plans[:3]])
    window.refresh()
    assert window.primary.text() == "1건 사이트에 등록"
    window.toggle_month(2)
    assert window.primary.text() == "5건 사이트에 등록"
    window.move_month(1)
    assert window.primary.text() == "사이트에 등록"
    window.move_month(-1)
    assert len(window.diff.with_state(State.SAME)) == 3


@pytest.mark.browser
def test_register_asks_first_then_registers(window):
    app = create_app(latency=0, fail_every=3)
    server = make_server("127.0.0.1", 0, app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    saved = lambda: len(app.test_client().get("/_test/state").json["plans"])  # noqa: E731
    asked = []
    try:
        window.account = Account(f"http://127.0.0.1:{server.port}", "demo", "demo1234", False)
        window.toggle_month(1)
        window.confirm = lambda diff: asked.append(len(diff.missing)) or False
        window.register()
        finish(window)
        assert (asked, saved()) == ([4], 0)

        window.confirm = lambda diff: True
        window.register()
        finish(window)
        assert saved() == 4
        assert len(window.diff.with_state(State.SAME)) == 4
        assert window.primary.text() == "사이트 다시 확인"

        window.confirm = lambda diff: pytest.fail("등록할 것이 없으면 묻지 않는다")
        window.register()
        finish(window)
        assert "모든 계획이" in window.message.text()
    finally:
        server.shutdown()

"""화면을 띄우지 않고 실제 창으로 계획 짜기부터 등록까지 확인한다."""

import os
import threading

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import openpyxl
import pytest
from app import create_app
from PyQt6.QtCore import QEventLoop, QTimer
from PyQt6.QtWidgets import QApplication
from werkzeug.serving import make_server

from safetyplan.domain import Content, Rule, State, Template
from safetyplan.store import Store
from safetyplan.ui.main_window import MainWindow
from safetyplan.ui.worker import Account

MONDAYS = Template(Content("MSDS 교육", trainer="보건관리자", place="교육장"), Rule(frozenset({0})))


@pytest.fixture
def window():
    app = QApplication.instance() or QApplication([])
    store = Store(":memory:")
    store.save_template(MONDAYS)
    window = MainWindow(store, 2022, 8)
    window.app = app
    yield window
    window.close()


def finish(window):
    loop = QEventLoop()
    window.worker.finished.connect(loop.quit)
    QTimer.singleShot(60_000, loop.quit)
    loop.exec()
    window.app.processEvents()
    assert window.worker is None


def test_place_edit_and_copy_to_next_month(window):
    window.library.setCurrentRow(0)
    window.place_template()
    assert [p.day.day for p in window.plans] == [1, 8, 22, 29]
    window.place_template()
    assert len(window.plans) == 4

    window.calendar.select(window.plans[0].day)
    window.day_list.setCurrentRow(0)
    window.remove_plan()
    assert [p.day.day for p in window.plans] == [8, 22, 29]

    window.move_month(1)
    window.copy_last_month()
    assert [p.day.day for p in window.plans] == [5, 19, 26]  # 12일은 추석 대체공휴일


def test_changing_calendar_clears_comparison(window):
    window.library.setCurrentRow(0)
    window.place_template()
    from safetyplan.domain import compare
    window.on_compared(compare(window.plans, []), [])
    assert window.primary.text() == "빠진 4건 등록"
    window.calendar.select(window.plans[0].day)
    window.day_list.setCurrentRow(0)
    window.remove_plan()
    assert window.primary.text() == "사이트와 비교"


@pytest.mark.browser
def test_compare_register_and_export(window, tmp_path):
    app = create_app(latency=0, fail_every=3)
    server = make_server("127.0.0.1", 0, app, threaded=True)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        window.account = Account(f"http://127.0.0.1:{server.port}", "demo", "demo1234", False)
        window.library.setCurrentRow(0)
        window.place_template()
        window.run_primary()
        finish(window)
        assert window.primary.text() == "빠진 4건 등록"
        window.run_primary()
        finish(window)
        assert len(window.diff.with_state(State.SAME)) == 4
        assert "4건을 등록하고" in window.status.text()
        window.write_result(str(tmp_path / "r.xlsx"))
        assert openpyxl.load_workbook(tmp_path / "r.xlsx").active["G2"].value == "등록됨"

        window.archive_library()
        window.library.setCurrentRow(0)
        window.import_site()
        finish(window)
        assert "1개를 보관함에" in window.status.text()
    finally:
        server.shutdown()

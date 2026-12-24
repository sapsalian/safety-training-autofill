"""빈 달력에서 교육 2종을 체크해 52건을 등록하기까지 실제 속도로 녹화한다."""

import pickle
import sys
import time
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path[:0] = [str(ROOT / "bench"), str(ROOT / "demo")]

from after import TEMPLATES  # noqa: E402
from before import read_state, start_site, summarize  # noqa: E402
from compose import pointer  # noqa: E402
from PyQt6.QtCore import QBuffer, QEventLoop, QPoint, QTimer  # noqa: E402
from PyQt6.QtGui import QColor, QPainter  # noqa: E402
from PyQt6.QtWidgets import QApplication, QPushButton  # noqa: E402
from screencast import Screencast  # noqa: E402

from safetyplan.store import Store  # noqa: E402
from safetyplan.ui import theme, worker  # noqa: E402
from safetyplan.ui.main_window import MainWindow  # noqa: E402

PORT = 5102
casts: list[Screencast] = []


class RecordedSite(worker.BrowserSite):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        casts.append(Screencast(self.driver.capabilities["ms:edgeOptions"]["debuggerAddress"]))


def finish(window: MainWindow) -> None:
    loop = QEventLoop()
    window.worker.finished.connect(loop.quit)
    loop.exec()


def main() -> None:
    server = start_site(PORT)
    app = QApplication([])
    app.setStyleSheet(theme.STYLE)
    store = Store(":memory:")
    for template in TEMPLATES:
        store.save_template(template)
    window = MainWindow(store, 2022, 8)
    window.resize(1180, 857)
    window.account = worker.Account(f"http://127.0.0.1:{PORT}", "demo", "demo1234", False)
    worker.BrowserSite = RecordedSite
    frames: list[tuple[float, bytes]] = []
    hand: list = [None, False]  # 마우스 위치, 눌렀는지
    window.ensurePolished()
    window.grab()

    def grab() -> None:
        now = time.perf_counter()
        image = window.grab()
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if dialog := app.activeModalWidget():
            corner = QPoint((window.width() - dialog.width()) // 2, (window.height() - dialog.height()) // 2)
            painter.fillRect(window.rect(), QColor(20, 30, 40, 70))
            painter.drawPixmap(corner, dialog.grab())
            if hand[0] is dialog.findChild(QPushButton, "primary"):
                spot = corner + hand[0].mapTo(dialog, hand[0].rect().center())
                pointer(painter, spot.x(), spot.y(), hand[1])
        elif hand[0]:
            spot = hand[0].mapTo(window, hand[0].rect().center())
            pointer(painter, spot.x(), spot.y(), hand[1])
        painter.end()
        buffer = QBuffer()
        buffer.open(QBuffer.OpenModeFlag.WriteOnly)
        image.save(buffer, "JPG", 93)
        frames.append((now, bytes(buffer.data())))

    def pause(seconds: float) -> None:
        loop = QEventLoop()
        QTimer.singleShot(int(seconds * 1000), loop.quit)
        loop.exec()

    def press(button) -> None:
        """손으로 하는 쪽과 같이 옮겨 가는 데 1초를 쓴다."""
        hand[:] = [button, False]
        pause(1)
        hand[1] = True
        grab()
        pause(0.15)
        hand[1] = False

    def answer() -> None:
        button = app.activeModalWidget().findChild(QPushButton, "primary")
        press(button)
        hand[0] = None
        button.click()

    def confirm(diff) -> bool:
        QTimer.singleShot(0, answer)
        return ask(diff)

    ask, window.confirm = window.confirm, confirm
    timer = QTimer()
    timer.timeout.connect(grab)
    try:
        grab()
        timer.start(100)
        started = time.perf_counter()
        for row in list(window.library.rows.values()):
            press(row.box)
            row.box.click()
        press(window.primary)
        hand[0] = None
        window.register()
        counts: list[float] = []
        window.worker.progress.connect(lambda _i, _n, _p, error: error or counts.append(time.perf_counter()))
        finish(window)
        ended = time.perf_counter()
        app.processEvents()
        grab()
        timer.stop()
        result = summarize(read_state(PORT)["plans"])
        for cast in casts:
            cast.stop()
        raw = ROOT / "demo/raw"
        raw.mkdir(exist_ok=True)
        with open(raw / "auto.pickle", "wb") as file:
            pickle.dump({"started": started, "ended": ended, "app": frames, "counts": counts,
                         "result": result, "editor": casts[0].frames["editor"]}, file)
        print("걸린 시간", round(ended - started, 1), result, len(frames), len(casts[0].frames["editor"]))
    finally:
        server.kill()


if __name__ == "__main__":
    main()

"""빈 앱에서 첫 교육을 만들고 52건을 등록하기까지, 이어서 다음 달까지 실제 속도로 녹화한다.

타자와 마우스 속도는 record_manual.py와 같다. 앱과 브라우저 창은 화면에 띄우지 않는다.
"""

import pickle
import sys
import time
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path[:0] = [str(ROOT / "bench"), str(ROOT / "demo")]

from after import TEMPLATES  # noqa: E402
from before import read_state, start_site, summarize  # noqa: E402
from compose import pointer  # noqa: E402
from PyQt6.QtCore import QBuffer, QEvent, QEventLoop, QObject, QPoint, QPointF, Qt, QTime, QTimer  # noqa: E402
from PyQt6.QtGui import QColor, QPainter  # noqa: E402
from PyQt6.QtWidgets import QApplication, QCheckBox, QDialog, QPushButton, QWidget  # noqa: E402
from record_manual import KEY, MAIN, MOVE, PRESS, strokes  # noqa: E402
from screencast import Screencast  # noqa: E402

from safety_training_autofill.store import Store  # noqa: E402
from safety_training_autofill.ui import theme, worker  # noqa: E402
from safety_training_autofill.ui.main_window import MainWindow  # noqa: E402

PORT = 5102
casts: list[Screencast] = []


class RecordedSite(worker.BrowserSite):
    """화면에 띄우지 않고 녹화한다. 창 크기는 손으로 넣는 쪽과 같다."""

    def __init__(self, url: str, profile: dict, headless: bool) -> None:
        super().__init__(url, profile, headless=True)
        self.driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", MAIN)
        casts.append(Screencast(self.driver.capabilities["ms:edgeOptions"]["debuggerAddress"]))


class Hidden(QObject):
    """창이 모니터에 나타나지 않게 한다. 그림으로는 그대로 얻을 수 있다."""

    def eventFilter(self, target, event) -> bool:
        if event.type() == QEvent.Type.Polish and isinstance(target, QWidget) and target.isWindow():
            target.setAttribute(Qt.WidgetAttribute.WA_DontShowOnScreen)
        return False


class Recorder:
    def __init__(self, app: QApplication, window: MainWindow) -> None:
        self.app, self.window = app, window
        self.frames: list[tuple[float, bytes]] = []
        self.position = QPointF(700, 420)
        self.pressed = False
        self.clock = time.perf_counter()
        self.timer = QTimer()
        self.timer.timeout.connect(self.grab)

    def dialog(self) -> QDialog | None:
        return self.app.activeModalWidget()

    def corner(self, dialog: QWidget) -> QPoint:
        return QPoint((self.window.width() - dialog.width()) // 2, (self.window.height() - dialog.height()) // 2)

    def grab(self) -> None:
        now = time.perf_counter()
        image = self.window.grab()
        painter = QPainter(image)
        painter.setRenderHint(QPainter.RenderHint.Antialiasing)
        if dialog := self.dialog():
            corner = self.corner(dialog)
            painter.fillRect(self.window.rect(), QColor(20, 30, 40, 70))
            painter.drawPixmap(corner, dialog.grab())
            painter.setPen(QColor("#8d98a3"))
            painter.setBrush(Qt.BrushStyle.NoBrush)
            painter.drawRect(corner.x(), corner.y(), dialog.width(), dialog.height())
        if self.window.worker is None or dialog:
            pointer(painter, self.position.x(), self.position.y(), self.pressed)
        painter.end()
        buffer = QBuffer()
        buffer.open(QBuffer.OpenModeFlag.WriteOnly)
        image.save(buffer, "JPG", 90)
        self.frames.append((now, bytes(buffer.data())))

    def wait(self, seconds: float) -> None:
        self.clock = max(self.clock + seconds, time.perf_counter() - 0.05)
        loop = QEventLoop()
        QTimer.singleShot(max(0, round((self.clock - time.perf_counter()) * 1000)), Qt.TimerType.PreciseTimer, loop.quit)
        loop.exec()

    def click(self, widget: QWidget) -> None:
        spot = widget.rect().center()
        if isinstance(widget, QCheckBox):
            spot.setX(10)
        else:
            spot.setX(min(spot.x(), 150))
        top = widget.window()
        target = QPointF(widget.mapTo(top, spot) + (QPoint() if top is self.window else self.corner(top)))
        start = self.position
        for step in range(1, 15):
            self.position = start + (target - start) * (1 - (1 - step / 14) ** 3)
            self.wait(MOVE / 14)
        self.pressed = True
        widget.setFocus()
        self.wait(PRESS)
        self.pressed = False

    def type(self, line, text: str) -> None:
        self.click(line)
        write = getattr(line, "setPlainText", None) or line.setText
        done = ""
        for char in text:
            for shown in strokes(char):
                write(done + shown)
                self.wait(KEY)
            done += char

    def set_time(self, box, text: str) -> None:
        self.click(box)
        hour, minute = map(int, text.split(":"))
        self.wait(KEY * 3)
        box.setTime(QTime(hour, 0))
        self.wait(KEY * 2)
        box.setTime(QTime(hour, minute))

    def during(self, opening, steps) -> None:
        """창이 열려 있는 동안 할 일을 이어서 한다."""
        def go() -> None:
            dialog = self.dialog()
            steps(dialog)
            button = dialog.findChild(QPushButton, "primary")
            self.click(button)
            button.click()
        QTimer.singleShot(0, go)
        opening()

    def make_training(self, content) -> None:
        def fill(dialog) -> None:
            # 요일은 월~토, 공휴일 제외가 처음부터 골라져 있다
            self.type(dialog.lines["title"], content.title)
            self.set_time(dialog.start, content.start_time)
            self.set_time(dialog.end, content.end_time)
            for box, value in ((dialog.kind, content.kind), (dialog.executed, content.executed)):
                self.click(box)
                self.wait(0.6)
                box.setCurrentText(value)
                self.wait(0.3)
            for name in ("trainer", "place", "trainee"):
                self.type(dialog.lines[name], getattr(content, name))
            self.type(dialog.detail, content.detail)
        self.click(self.window.new_button)
        self.during(self.window.new_template, fill)

    def register(self) -> list[float]:
        """등록 버튼부터 끝날 때까지. 한 건씩 저장된 시각을 돌려준다."""
        counts: list[float] = []
        ask_account, ask = MainWindow.ask_account, MainWindow.confirm
        window = self.window

        def account() -> bool:
            answer = []
            def fill(dialog) -> None:
                self.type(dialog.user, "demo")
                self.type(dialog.password, "demo1234")
                self.click(dialog.show_browser)
                dialog.show_browser.setChecked(True)
            self.during(lambda: answer.append(ask_account(window)), fill)
            return answer[0]

        def confirm(diff) -> bool:
            answer = []
            self.clock = time.perf_counter()
            self.during(lambda: answer.append(ask(window, diff)), lambda _dialog: None)
            return answer[0]

        window.ask_account, window.confirm = account, confirm
        self.click(window.primary)
        window.register()
        window.worker.progress.connect(lambda _i, _n, _p, error: error or counts.append(time.perf_counter()))
        loop = QEventLoop()
        window.worker.finished.connect(loop.quit)
        loop.exec()
        self.clock = time.perf_counter()
        return counts


def main() -> None:
    server = start_site(PORT)
    app = QApplication([])
    app.setStyleSheet(theme.STYLE)
    hidden = Hidden()
    app.installEventFilter(hidden)
    worker.BrowserSite = RecordedSite
    store = Store(":memory:")
    store.set_setting("url", f"http://127.0.0.1:{PORT}")
    window = MainWindow(store, 2022, 8)
    window.resize(1180, 857)
    window.show()
    recorder = Recorder(app, window)
    try:
        recorder.grab()
        recorder.timer.start(100)
        started = recorder.clock = time.perf_counter()
        for template in TEMPLATES:
            recorder.make_training(template.content)
        assert [t.content for t in store.templates()] == [t.content for t in TEMPLATES]
        made = time.perf_counter()
        counts = recorder.register()
        ended = time.perf_counter()
        recorder.wait(0.3)
        recorder.grab()
        recorder.timer.stop()
        casts[0].stop()
        result = summarize(read_state(PORT)["plans"])

        # 다음 달은 교육이 남아 있으므로 체크만 한다
        window.move_month(1)
        again = recorder.clock = time.perf_counter()
        for row in list(window.library.rows.values()):
            recorder.click(row.box)
            row.box.click()
        recorder.register()
        following = {"seconds": time.perf_counter() - again, "plans": len(window.plans), "message": window.message.text()}

        zero = lambda frames: [(t - started, data) for t, data in frames]  # noqa: E731
        raw = ROOT / "demo/raw"
        raw.mkdir(exist_ok=True)
        (raw / "auto.pickle").write_bytes(pickle.dumps({
            "ended": ended - started, "made": made - started, "counts": [t - started for t in counts], "result": result,
            "following": following, "app": zero(recorder.frames),
            "main": zero(casts[0].frames["main"]), "editor": zero(casts[0].frames["editor"])}))
        print("교육 입력", round(made - started, 1), "등록까지", round(ended - started, 1), result)
        print("다음 달", following, "장면", len(recorder.frames), {k: len(v) for k, v in casts[0].frames.items()})
    finally:
        server.kill()


if __name__ == "__main__":
    main()

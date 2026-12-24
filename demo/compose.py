"""녹화한 두 화면을 나란히 붙여 영상과 README용 GIF를 만든다.

    python demo/compose.py en
    python demo/compose.py ko
"""

import argparse
import pickle
import subprocess
from bisect import bisect_right
from pathlib import Path

from PyQt6.QtCore import QPointF, QRectF, Qt
from PyQt6.QtGui import QColor, QFont, QFontMetricsF, QGuiApplication, QImage, QPainter, QPen, QPolygonF

ROOT = Path(__file__).parents[1]
W, H, FPS = 1920, 1080, 30
PAPER, INK, MUTED, LINE = "#ffffff", "#1f2933", "#66727f", "#cfd6dd"
MANUAL, AUTO = "#a85b12", "#1f5fa8"
PANEL_W, PANEL_H, TOP = 912, 662, 118
LEFT, RIGHT = 32, 976
RACE, REST_SECONDS = 5, 12  # 함께 달리는 동안의 배속, 남은 손 입력을 보여주는 시간
GIF_RACE, GIF_REST_SECONDS, GIF_FPS = 10, 6, 8

TEXT = {
    "en": {
        "title": "Registering one month of safety training plans",
        "sub": "52 plans, 11 fields each. Both sides start from nothing.",
        "manual": "By hand", "auto": "safety-training-autofill",
        "unit": "of 52", "speed": "{}x speed", "done": "Done",
        "typing": "One plan at a time, 11 fields each",
        "making": "Entering two trainings, just once", "asking": "Logging in and confirming the count", "running": "Registering on the site by itself",
        "checked": "All 52 found on the site", "all": "All 52 registered",
        "when": "safety-training-autofill is done. By hand: {} of 52.",
        "behind": "Still typing by hand: {} longer", "after": "By hand took {} longer",
        "result": "One month, 52 plans", "time": "{} min {} s",
        "next": "From the next month on, just check the trainings: {plans} plans in {seconds} s",
        "note": "Both sides re-enacted at 300 keystrokes/min and 1 s to reach each field, without a pause. "
                "The 52 plans by hand were recorded in parts and joined.\n"
                "Measured on the mock site. A real site responds more slowly.",
        "editor": "New training plan", "browser": "Browser",
    },
    "ko": {
        "title": "한 달 치 안전교육 계획 등록하기",
        "sub": "52건, 한 건에 11칸. 양쪽 모두 처음부터 시작합니다.",
        "manual": "손으로 하나씩", "auto": "safety-training-autofill",
        "unit": "/ 52건", "speed": "{}배속", "done": "완료",
        "typing": "한 건마다 11칸을 직접 입력",
        "making": "교육 2종을 처음 한 번만 입력", "asking": "로그인하고 등록할 건수 확인", "running": "사이트에 알아서 등록하는 중",
        "checked": "사이트에서 52건 모두 확인", "all": "52건 모두 등록",
        "when": "safety-training-autofill이 끝난 순간, 손으로는 52건 중 {}건",
        "behind": "손으로는 아직 입력하는 중: {} 더 지남", "after": "손으로는 {} 더 걸렸습니다",
        "result": "한 달 치 52건", "time": "{}분 {}초",
        "next": "다음 달부터는 교육을 체크만 하면 됩니다: {plans}건에 {seconds}초",
        "note": "양쪽 모두 분당 300타, 칸마다 이동 1초로 쉬지 않고 재연했습니다. 손 입력 52건은 나눠 찍어 이어 붙였습니다.\n"
                "모의 사이트에서 잰 값입니다. 실제 사이트는 응답이 더 느립니다.",
        "editor": "교육계획 등록", "browser": "브라우저",
    },
}


class Clip:
    """시각이 붙은 그림 묶음에서 그 순간의 그림을 꺼낸다."""

    def __init__(self, frames: list[tuple[float, bytes]]) -> None:
        self.times = [t for t, _ in frames]
        self.data = [d for _, d in frames]
        self._cached: tuple[int, QImage | None] = (-1, None)

    def at(self, t: float) -> QImage | None:
        index = bisect_right(self.times, t) - 1
        if index < 0:
            return None
        if self._cached[0] != index:
            self._cached = (index, QImage.fromData(self.data[index]))
        return self._cached[1]


def font(size: float, bold: bool = False) -> QFont:
    result = QFont("Malgun Gothic")
    result.setPixelSize(int(size))
    result.setBold(bold)
    return result


def write(p: QPainter, x: float, y: float, text: str, size: float, color: str = INK, bold: bool = False,
          align=Qt.AlignmentFlag.AlignLeft, width: float = 1200) -> None:
    p.setFont(font(size, bold))
    p.setPen(QColor(color))
    left = x if align == Qt.AlignmentFlag.AlignLeft else x - width if align == Qt.AlignmentFlag.AlignRight else x - width / 2
    p.drawText(QRectF(left, y, width, size * 4), align | Qt.AlignmentFlag.AlignTop, text)


def pointer(p: QPainter, x: float, y: float, pressed: bool) -> None:
    if pressed:
        p.setPen(QPen(QColor(MANUAL), 3))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(QPointF(x, y), 15, 15)
    shape = QPolygonF([QPointF(x + a, y + b) for a, b in
                       ((0, 0), (0, 22), (5.2, 17.2), (9, 25.5), (12.8, 23.8), (9.2, 15.8), (16, 15.4))])
    p.setPen(QPen(QColor("#ffffff"), 1.6))
    p.setBrush(QColor("#111111"))
    p.drawPolygon(shape)


def clock(seconds: float) -> str:
    return f"{int(seconds // 60)}:{int(seconds % 60):02}"


class Film:
    def __init__(self, language: str) -> None:
        self.text = TEXT[language]
        raw = ROOT / "demo/raw"
        manual = pickle.loads((raw / "manual.pickle").read_bytes())
        auto = pickle.loads((raw / "auto.pickle").read_bytes())
        for side in (manual, auto):
            assert side["result"]["registered"] == 52 and side["result"]["missing"] == 0
        self.main, self.editor = Clip(manual["main"]), Clip(manual["editor"])
        self.final = QImage.fromData(manual["final"])
        self.opened, self.cursor, self.ends = manual["opened"], manual["cursor"], manual["ends"]
        self.cursor_times = [c[0] for c in self.cursor]
        self.manual_end = self.ends[-1]
        self.app, self.site, self.site_editor = Clip(auto["app"]), Clip(auto["main"]), Clip(auto["editor"])
        self.made, self.auto_end, self.auto_counts = auto["made"], auto["ended"], auto["counts"]
        self.confirmed = self.site_editor.times[0]  # 등록을 확인하면 입력 창이 열린다
        self.following = auto["following"]

    def length(self, seconds: float) -> str:
        return self.text["time"].format(*divmod(int(seconds), 60))

    def base(self, p: QPainter) -> None:
        p.fillRect(0, 0, W, H, QColor("#eef1f4"))
        write(p, LEFT, 26, self.text["title"], 34, bold=True)
        write(p, LEFT, 78, self.text["manual"], 24, MANUAL, True)
        write(p, RIGHT, 78, self.text["auto"], 24, AUTO, True)

    def status(self, p: QPainter, x: float, speed: int, color: str) -> None:
        """배속은 창마다 따로 적는다. 0이면 끝난 것이다."""
        text = self.text["speed"].format(speed) if speed else self.text["done"]
        write(p, x + PANEL_W, 78, text, 24, color, True, Qt.AlignmentFlag.AlignRight)

    @staticmethod
    def frame_line(p: QPainter, box: QRectF) -> None:
        p.setPen(QPen(QColor(LINE), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(box)

    def window(self, p: QPainter, box: QRectF, title: str, image: QImage) -> None:
        """제목 줄이 달린 창 하나를 그린다."""
        p.fillRect(box.adjusted(-1, -30, 1, 1), QColor("#5d6a77"))
        p.fillRect(QRectF(box.left(), box.top() - 29, box.width(), 29), QColor("#dfe4e9"))
        write(p, box.left() + 10, box.top() - 25, title, 15)
        p.drawImage(box, image)

    def manual_panel(self, p: QPainter, t: float, speed: int) -> None:
        box = QRectF(LEFT, TOP, PANEL_W, PANEL_H)
        scale = PANEL_W / 1180
        done = t >= self.manual_end
        p.save()
        p.setClipRect(box)
        p.drawImage(box, self.final if done else self.main.at(max(t, 0)) or self.main.at(self.main.times[0]))
        if not done and t >= self.opened and (image := self.editor.at(t)):
            p.fillRect(box, QColor(20, 30, 40, 70))
            self.popup = QRectF(LEFT + 50, TOP + 44, 812, 604)
            self.window(p, self.popup, self.text["editor"], image)
        index = bisect_right(self.cursor_times, t) - 1
        if index >= 0 and not done:
            _, window, x, y, pressed = self.cursor[index]
            if window == "main":
                pointer(p, LEFT + x * scale, TOP + y * scale, pressed)
            else:
                ratio = 812 / 860
                pointer(p, self.popup.left() + x * ratio, self.popup.top() + y * ratio, pressed)
        p.restore()
        self.frame_line(p, box)
        self.status(p, LEFT, 0 if done else speed, MANUAL)
        self.score(p, LEFT, bisect_right(self.ends, t), min(t, self.manual_end), MANUAL, self.text["all" if done else "typing"])

    def auto_panel(self, p: QPainter, t: float, speed: int) -> None:
        box = QRectF(RIGHT, TOP, PANEL_W, PANEL_H)
        done = t >= self.auto_end
        p.drawImage(box, self.app.at(self.app.times[-1] if done else max(t, 0)) or self.app.at(self.app.times[0]))
        if not done and (image := self.site.at(t)):
            # 앱 앞에 뜬 브라우저 창. 달력의 첫째 주와 아래 진행 상황은 가리지 않는다.
            p.save()
            p.setClipRect(box)
            browser = QRectF(box.right() - 612, box.top() + 208, 604, 439)
            self.window(p, browser, self.text["browser"], image)
            if self.editing(t):
                p.fillRect(browser, QColor(20, 30, 40, 70))
                inner = self.site_editor.at(t)
                self.window(p, QRectF(browser.left() + 24, browser.top() + 34, 556, 556 * inner.height() / inner.width()),
                            self.text["editor"], inner)
            p.restore()
        self.frame_line(p, box)
        self.status(p, RIGHT, 0 if done else speed, AUTO)
        note = "checked" if done else "making" if t < self.made else "asking" if t < self.confirmed else "running"
        self.score(p, RIGHT, 52 if done else bisect_right(self.auto_counts, t), min(t, self.auto_end), AUTO, self.text[note])

    def editing(self, t: float) -> bool:
        return self.site_editor.times[0] <= t <= self.auto_counts[-1]

    def score(self, p: QPainter, x: float, count: int, t: float, color: str, note: str) -> None:
        y = TOP + PANEL_H + 8
        write(p, x, y, str(count), 92, color, True)
        width = QFontMetricsF(font(92, True)).horizontalAdvance(str(count))
        write(p, x + width + 14, y + 66, self.text["unit"], 30, MUTED)
        write(p, x + 330, y + 26, clock(max(t, 0)), 66, INK, True)
        write(p, x, y + 138, note, 22, MUTED)

    def banner(self, p: QPainter, text: str) -> None:
        p.fillRect(QRectF(0, 986, W, 94), QColor("#1f2933"))
        write(p, W / 2, 1004, text, 40, "#ffffff", True, Qt.AlignmentFlag.AlignHCenter, 1800)

    def title(self, p: QPainter) -> None:
        p.fillRect(0, 0, W, H, QColor("#eef1f4"))
        center = Qt.AlignmentFlag.AlignHCenter
        write(p, W / 2, 400, self.text["title"], 62, bold=True, align=center, width=1800)
        write(p, W / 2, 510, self.text["sub"], 36, MUTED, align=center, width=1800)

    def ending(self, p: QPainter) -> None:
        p.fillRect(0, 0, W, H, QColor("#eef1f4"))
        write(p, 200, 130, self.text["result"], 40, MUTED)
        for y, name, seconds, color in ((240, self.text["manual"], self.manual_end, MANUAL),
                                        (450, self.text["auto"], self.auto_end, AUTO)):
            write(p, 200, y, name, 34, color, True)
            write(p, 1720, y - 38, self.length(seconds), 78, INK, True, Qt.AlignmentFlag.AlignRight)
            p.fillRect(QRectF(200, y + 82, 1520, 26), QColor("#dbe1e7"))
            p.fillRect(QRectF(200, y + 82, 1520 * seconds / self.manual_end, 26), QColor(color))
        write(p, 200, 650, self.text["after"].format(self.length(int(self.manual_end) - int(self.auto_end))), 46, INK, True, width=1600)
        write(p, 200, 736, self.text["next"].format(plans=self.following["plans"], seconds=round(self.following["seconds"])),
              32, AUTO, True, width=1600)
        write(p, 200, 880, self.text["note"], 23, MUTED, width=1640)

    def race(self, t: float, speed: int):
        """양쪽이 같은 배속으로 간다."""
        return lambda p: (self.base(p), self.manual_panel(p, t, speed), self.auto_panel(p, t, speed))

    def rest(self, t: float, speed: int):
        """오른쪽은 끝난 채로 있고 왼쪽만 빠르게 간다."""
        if t <= self.auto_end:
            words = self.text["when"].format(bisect_right(self.ends, t))
        elif t < self.manual_end:
            words = self.text["behind"].format(clock(t - self.auto_end))
        else:
            words = self.text["after"].format(self.length(int(self.manual_end) - int(self.auto_end)))
        return lambda p: (self.base(p), self.manual_panel(p, t, speed), self.auto_panel(p, self.auto_end, 0), self.banner(p, words))

    def scenes(self, race: int = RACE, rest: float = REST_SECONDS):
        """(길이, 그리는 함수). 왼쪽은 오른쪽이 끝난 순간 잠깐 멈춘다."""
        left = self.manual_end - self.auto_end
        speed = round(left / rest / 10) * 10
        yield 3.0, lambda t: self.title
        yield self.auto_end / race, lambda t: self.race(t * race, race)
        yield 4.0, lambda t: self.rest(self.auto_end, race)
        yield left / speed, lambda t: self.rest(self.auto_end + t * speed, speed)
        yield 3.5, lambda t: self.rest(self.manual_end, 0)
        yield 7.0, lambda t: self.ending

    def frame(self, draw) -> QImage:
        image = QImage(W, H, QImage.Format.Format_RGB32)
        p = QPainter(image)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        draw(p)
        p.end()
        return image

    def render(self, out: Path) -> None:
        pipe = subprocess.Popen(
            ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr0", "-s", f"{W}x{H}", "-r", str(FPS),
             "-i", "-", "-c:v", "libx264", "-preset", "fast", "-crf", "23", "-pix_fmt", "yuv420p",
             "-movflags", "+faststart", str(out)], stdin=subprocess.PIPE)
        for length, scene in self.scenes():
            for number in range(round(length * FPS)):
                image = self.frame(scene(number / FPS))
                pipe.stdin.write(image.constBits().asstring(image.sizeInBytes()))
        pipe.stdin.close()
        if pipe.wait():
            raise SystemExit("영상을 만들지 못했습니다.")


def gif(film: Film, out: Path) -> None:
    """제목과 마무리를 빼고 더 빠르게 보여준다."""
    pipe = subprocess.Popen(
        ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr0", "-s", f"{W}x{H}", "-r", str(GIF_FPS),
         "-i", "-", "-vf", "scale=960:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=256[p];"
         "[b][p]paletteuse=dither=none:diff_mode=rectangle", str(out)], stdin=subprocess.PIPE)
    for length, scene in list(film.scenes(GIF_RACE, GIF_REST_SECONDS))[1:-1]:
        for number in range(round(length * GIF_FPS)):
            image = film.frame(scene(number / GIF_FPS))
            pipe.stdin.write(image.constBits().asstring(image.sizeInBytes()))
    pipe.stdin.close()
    if pipe.wait():
        raise SystemExit("GIF를 만들지 못했습니다.")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("language", choices=TEXT)
    parser.add_argument("--gif-only", action="store_true")
    parser.add_argument("--still", type=Path, help="영상 대신 장면별 그림만 저장할 폴더")
    args = parser.parse_args()
    _app = QGuiApplication([])
    film = Film(args.language)
    if args.still:
        for number, (length, scene) in enumerate(film.scenes()):
            film.frame(scene(length * 0.55)).save(str(args.still / f"scene_{args.language}_{number}.png"))
        return
    video = ROOT / f"docs/images/demo.{args.language}.mp4"
    if not args.gif_only:
        film.render(video)
    gif(film, ROOT / f"docs/images/demo.{args.language}.gif")
    print(video.name, "앱", film.length(film.auto_end), "손", film.length(film.manual_end), film.following)


if __name__ == "__main__":
    main()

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
FAST, GIF_SPEED, GIF_FPS = 8, 4, 8

TEXT = {
    "en": {
        "title": "Registering one month of safety training plans",
        "sub": "52 plans, 11 fields each",
        "manual": "By hand", "auto": "safety-plan-sync",
        "unit": "of 52", "typing": "300 keystrokes/min, 1 s to reach each field",
        "real": "Real time", "fast": "{}x speed",
        "running": "Adds only what is missing on the site", "checked": "All 52 found on the site",
        "result": "One month, 52 plans", "about": "about {} min", "seconds": "{:.0f} sec",
        "note": "By hand: two plans re-enacted at 300 keystrokes/min without a pause, then multiplied to 52.\n"
                "safety-plan-sync: measured on the mock site. A real site responds more slowly.",
        "editor": "New training plan",
    },
    "ko": {
        "title": "한 달 치 안전교육 계획 등록하기",
        "sub": "52건, 한 건에 11칸",
        "manual": "손으로 하나씩", "auto": "safety-plan-sync",
        "unit": "/ 52건", "typing": "분당 300타, 칸마다 이동 1초",
        "real": "실제 속도", "fast": "{}배속",
        "running": "사이트에 빠진 것만 등록", "checked": "사이트에서 52건 모두 확인",
        "result": "한 달 치 52건", "about": "약 {}분", "seconds": "{:.0f}초",
        "note": "손 입력: 분당 300타로 쉬지 않고 넣은 2건을 재서 52건으로 계산한 값입니다.\n"
                "safety-plan-sync: 모의 사이트에서 잰 값입니다. 실제 사이트는 응답이 더 느립니다.",
        "editor": "교육계획 등록",
    },
}


class Clip:
    """시각이 붙은 그림 묶음에서 그 순간의 그림을 꺼낸다."""

    def __init__(self, frames: list[tuple[float, bytes]], start: float) -> None:
        self.times = [t - start for t, _ in frames]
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
        start = manual["started"]
        self.main, self.editor = Clip(manual["main"], start), Clip(manual["editor"], start)
        self.opened = manual["opened"] - start
        self.cursor = [(t - start, *rest) for t, *rest in manual["cursor"]]
        self.cursor_times = [c[0] for c in self.cursor]
        self.ends = manual["ends"]
        self.app, self.auto_editor = Clip(auto["app"], auto["started"]), Clip(auto["editor"], auto["started"])
        self.auto_end = auto["ended"] - auto["started"]
        assert auto["result"]["registered"] == 52 and auto["result"]["missing"] == 0
        self.auto_counts = [t - auto["started"] for t in auto["counts"]]  # 한 건씩 저장된 시각
        self.minutes = round(self.ends[1] * 26 / 60)

    def base(self, p: QPainter, speed: int) -> None:
        p.fillRect(0, 0, W, H, QColor("#eef1f4"))
        write(p, LEFT, 26, self.text["title"], 34, bold=True)
        write(p, W - 32, 34, self.text["fast"].format(speed) if speed > 1 else self.text["real"], 24,
              MANUAL if speed > 1 else MUTED, speed > 1,
              Qt.AlignmentFlag.AlignRight)
        write(p, LEFT, 78, self.text["manual"], 24, MANUAL, True)
        write(p, RIGHT, 78, self.text["auto"], 24, AUTO, True)

    def manual_panel(self, p: QPainter, t: float) -> None:
        box = QRectF(LEFT, TOP, PANEL_W, PANEL_H)
        scale = PANEL_W / 1180
        p.save()
        p.setClipRect(box)
        if image := self.main.at(max(t, 0)) or self.main.at(self.main.times[0]):
            p.drawImage(box, image)
        if t >= self.opened and (image := self.editor.at(t)):
            p.fillRect(box, QColor(20, 30, 40, 70))
            self.popup = QRectF(LEFT + 50, TOP + 44, 812, 604)
            p.fillRect(self.popup.adjusted(-1, -30, 1, 1), QColor("#5d6a77"))
            p.fillRect(self.popup.adjusted(0, -29, 0, 0), QColor("#dfe4e9"))
            write(p, self.popup.left() + 10, self.popup.top() - 25, self.text["editor"], 15)
            p.drawImage(self.popup, image)
        index = bisect_right(self.cursor_times, t) - 1
        if index >= 0:
            _, window, x, y, pressed = self.cursor[index]
            if window == "main":
                pointer(p, LEFT + x * scale, TOP + y * scale, pressed)
            else:
                ratio = 812 / 860
                pointer(p, self.popup.left() + x * ratio, self.popup.top() + y * ratio, pressed)
        p.restore()
        p.setPen(QPen(QColor(LINE), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(box)
        self.score(p, LEFT, sum(end <= t for end in self.ends), t, MANUAL, self.text["typing"])

    def auto_panel(self, p: QPainter, t: float) -> None:
        box = QRectF(RIGHT, TOP, PANEL_W, PANEL_H)
        p.drawImage(box, self.app.at(max(t, 0)) or self.app.at(self.app.times[-1]))
        p.setPen(QPen(QColor(LINE), 1))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawRect(box)
        finished = t >= self.auto_end
        count = 52 if finished else bisect_right(self.auto_counts, t)
        self.score(p, RIGHT, count, min(t, self.auto_end), AUTO, self.text["checked" if finished else "running"])
        if not finished and (image := self.auto_editor.at(t)):
            small = QRectF(RIGHT + PANEL_W - 300, TOP + PANEL_H + 24, 300, 300 * image.height() / image.width())
            p.drawImage(small, image)
            p.drawRect(small)

    def score(self, p: QPainter, x: float, count: int, t: float, color: str, note: str) -> None:
        y = TOP + PANEL_H + 14
        write(p, x, y, str(count), 92, color, True)
        width = QFontMetricsF(font(92, True)).horizontalAdvance(str(count))
        write(p, x + width + 14, y + 66, self.text["unit"], 30, MUTED)
        write(p, x + 330, y + 26, clock(max(t, 0)), 66, INK, True)
        write(p, x, y + 142, note, 22, MUTED)

    def title(self, p: QPainter) -> None:
        p.fillRect(0, 0, W, H, QColor("#eef1f4"))
        center = Qt.AlignmentFlag.AlignHCenter
        write(p, W / 2, 400, self.text["title"], 62, bold=True, align=center, width=1800)
        write(p, W / 2, 510, self.text["sub"], 36, MUTED, align=center, width=1800)

    def ending(self, p: QPainter) -> None:
        p.fillRect(0, 0, W, H, QColor("#eef1f4"))
        write(p, 200, 190, self.text["result"], 40, MUTED)
        for y, name, value, share, color in (
            (310, self.text["manual"], self.text["about"].format(self.minutes), 1.0, MANUAL),
            (540, self.text["auto"], self.text["seconds"].format(self.auto_end), self.auto_end / 60 / self.minutes, AUTO),
        ):
            write(p, 200, y, name, 34, color, True)
            write(p, 1720, y - 38, value, 78, INK, True, Qt.AlignmentFlag.AlignRight)
            p.fillRect(QRectF(200, y + 82, 1520, 26), QColor("#dbe1e7"))
            p.fillRect(QRectF(200, y + 82, max(1520 * share, 6), 26), QColor(color))
        write(p, 200, 790, self.text["note"], 25, MUTED, width=1600)

    def race(self, t: float, speed: int):
        return lambda p: (self.base(p, speed), self.manual_panel(p, t), self.auto_panel(p, t))

    def scenes(self):
        """(길이, 그리는 함수)"""
        meet = self.auto_end + 2.5
        yield 3.0, lambda t: self.title
        yield meet, lambda t: self.race(t, 1)
        yield (self.ends[1] - meet) / FAST + 0.8, lambda t: self.race(meet + t * FAST, FAST)
        yield 6.0, lambda t: self.ending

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
    """나란히 등록하는 장면만 빠르게 보여준다."""
    pipe = subprocess.Popen(
        ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr0", "-s", f"{W}x{H}", "-r", str(GIF_FPS),
         "-i", "-", "-vf", "scale=960:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=256[p];"
         "[b][p]paletteuse=dither=none:diff_mode=rectangle", str(out)], stdin=subprocess.PIPE)
    for number in range(int((film.auto_end + 6) / GIF_SPEED * GIF_FPS)):
        image = film.frame(film.race(number / GIF_FPS * GIF_SPEED, GIF_SPEED))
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
    print(video.name, f"{film.auto_end:.1f}초, 손 입력 {film.minutes}분")


if __name__ == "__main__":
    main()

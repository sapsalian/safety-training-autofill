"""옛 버전이 모의 사이트에서 돌아가는 모습을 GIF로 만든다.

    python demo/record_old.py v1
    python demo/record_old.py v2

legacy 코드는 고치지 않고 실행한다. 사이트 주소와 엑셀 위치, 브라우저 여는 방법만 이 PC에 맞춘다.
고정 대기는 줄여서 돌린 뒤, 줄인 만큼 시각을 되돌려 원래 속도의 시계로 보여준다.
"""

import argparse
import ctypes
import pickle
import subprocess
import sys
import time
import types
from bisect import bisect_right
from concurrent.futures import ProcessPoolExecutor
from ctypes import wintypes
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path[:0] = [str(ROOT / "bench"), str(ROOT / "demo")]

ANSWERS = {"v1": ["demo", "demo1234"], "v2": ["demo", "demo1234", "2022", "8", "맞습니다", "OK"]}
DAYS = ("2022/02/21", "2022/02/22")  # v1은 날짜마다 엑셀을 10줄씩 채운다
SITE = {"v1": (5111, "--menu", "topbar"), "v2": (5112,)}  # 두 버전 사이에 사이트 메뉴가 바뀌었다
REPLAY = 8  # 녹화할 때 고정 대기를 줄이는 배율
W, HEAD = 1180, 64


def fill_form(path: Path) -> list[list]:
    """v1 엑셀 양식의 예시를 두 날짜에 옮겨 적고, 그림에 쓸 칸을 돌려준다."""
    import openpyxl

    book = openpyxl.load_workbook(next((ROOT / "legacy/v1").glob("*.xlsx")))
    sheet = book.active
    for number, day in enumerate(DAYS):
        for row in range(1, 11):
            target = 11 + number * 10 + row - 1
            sheet.cell(target, 2).value = day if row in (4, 5) else sheet.cell(row, 2).value
            if row == 6:
                sheet.cell(target, 3).value = sheet.cell(row, 3).value
    book.save(path)
    return [[cell.value for cell in row[:3]] for row in sheet.iter_rows(min_row=1, max_row=10 + 10 * len(DAYS))]


def grab(hwnd: int) -> tuple[int, int, bytes]:
    """창이 화면에 보이지 않아도 그 모습을 그대로 찍는다."""
    user, gdi = ctypes.windll.user32, ctypes.windll.gdi32
    for function in (user.GetWindowDC, gdi.CreateCompatibleDC, gdi.CreateCompatibleBitmap, gdi.SelectObject):
        function.restype = ctypes.c_void_p
    user.GetWindowDC.argtypes = [ctypes.c_void_p]
    gdi.CreateCompatibleDC.argtypes = [ctypes.c_void_p]
    gdi.CreateCompatibleBitmap.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int]
    gdi.SelectObject.argtypes = [ctypes.c_void_p, ctypes.c_void_p]
    user.PrintWindow.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint]
    gdi.GetDIBits.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint, ctypes.c_uint,
                              ctypes.c_void_p, ctypes.c_void_p, ctypes.c_uint]
    rect = wintypes.RECT()
    user.GetWindowRect(ctypes.c_void_p(hwnd), ctypes.byref(rect))
    width, height = rect.right - rect.left, rect.bottom - rect.top
    screen = user.GetWindowDC(hwnd)
    memory = gdi.CreateCompatibleDC(screen)
    bitmap = gdi.CreateCompatibleBitmap(screen, width, height)
    gdi.SelectObject(memory, bitmap)
    user.PrintWindow(hwnd, memory, 0)
    header = (ctypes.c_uint32 * 10)(40, width, -height & 0xFFFFFFFF, 1 | 32 << 16)
    pixels = ctypes.create_string_buffer(width * height * 4)
    gdi.GetDIBits(memory, bitmap, 0, height, pixels, header, 0)
    return width, height, pixels.raw


def ask(asked: list[tuple[str, tuple, dict, str]]) -> list[tuple[int, int, bytes]]:
    """옛 코드가 띄운 질문을 같은 라이브러리의 실제 창으로 띄워 찍는다.

    보이지 않는 별도 데스크톱에 띄우므로 쓰던 화면을 가리지 않는다.
    """
    user = ctypes.windll.user32
    user.CreateDesktopW.restype = ctypes.c_void_p
    user.SetThreadDesktop.argtypes = [ctypes.c_void_p]
    if not user.SetThreadDesktop(user.CreateDesktopW("record_old", None, None, 0, 0x10000000, None)):
        raise OSError("별도 데스크톱을 만들지 못했습니다.")
    import tkinter

    import pymsgbox

    shots = []

    def answer(root, _n=0) -> None:
        def entries(widget):
            for child in widget.winfo_children():
                if isinstance(child, tkinter.Entry):
                    yield child
                yield from entries(child)

        for entry in entries(root):
            entry.insert(0, reply)
        root.update()
        shots.append(grab(int(root.wm_frame(), 16)))

    tkinter.Misc.mainloop = answer
    for kind, args, options, reply in asked:
        if kind == "confirm":
            options = {**options, "_tkinter": True}  # 윈도우 기본 창은 누를 때까지 멈춰 있어서 찍을 수 없다
        getattr(pymsgbox, kind)(*args, **options)
    return shots


def record(version: str) -> dict:
    from selenium import webdriver
    from selenium.webdriver.remote.webdriver import WebDriver

    from before import read_state, start_site
    from screencast import Screencast

    port, *options = SITE[version]
    asked, saves, jumps, drivers, casts = [], [], [(0.0, 0.0)], [], []
    answers = iter(ANSWERS[version])

    def reply(kind: str):
        def show(*args, **kwargs):
            asked.append((kind, args, kwargs, next(answers)))
            return asked[-1][-1]
        return show

    def browser(*_args, **_kwargs):
        edge = webdriver.EdgeOptions()
        edge.add_argument("--headless=new")
        edge.add_argument(f"--window-size={W},860")
        drivers.append(real_edge(options=edge))
        casts.append(Screencast(drivers[-1].capabilities["ms:edgeOptions"]["debuggerAddress"]))
        return drivers[-1]

    def sleep(seconds: float) -> None:
        """줄인 대기 시간을 적어 둔다. 옛 코드는 저장을 누른 뒤에만 새 on_select를 두고 3초 쉰다."""
        if sys._getframe(1).f_globals is not scope:  # 셀레늄이나 녹화 도구가 쉬는 것
            return real_sleep(seconds)
        if seconds == 3 and scope.get("on_select") is not seen[0]:
            seen[0] = scope["on_select"]
            saves.append(time.perf_counter())
        real_sleep(seconds / REPLAY)
        jumps.append((time.perf_counter(), jumps[-1][1] + seconds - seconds / REPLAY))

    gui = types.ModuleType("pyautogui")
    gui.prompt, gui.password, gui.confirm = reply("prompt"), reply("password"), reply("confirm")
    manager = types.ModuleType("webdriver_manager.microsoft")
    manager.EdgeChromiumDriverManager = lambda: types.SimpleNamespace(install=lambda: None)
    sys.modules.update({"pyautogui": gui, "webdriver_manager": types.ModuleType("webdriver_manager"),
                        "webdriver_manager.microsoft": manager})
    WebDriver.find_element_by_css_selector = lambda self, s: self.find_element("css selector", s)
    WebDriver.find_element_by_tag_name = lambda self, s: self.find_element("tag name", s)
    real_edge, real_sleep = webdriver.Edge, time.sleep
    webdriver.Edge = webdriver.Chrome = browser

    form = ROOT / "demo/raw/form.xlsx"
    rows = fill_form(form) if version == "v1" else []
    source = (ROOT / f"legacy/{version}/autoadd.py").read_text(encoding="utf-8")
    source = source.replace("https://safety.example.com", f"http://127.0.0.1:{port}")
    source = source.replace("C:/Program Files/AutoAdd/dist/추가할 데이터.xlsx", form.as_posix())
    scope, seen = {"__name__": "__main__"}, [None]
    site = start_site(port, *options)
    time.sleep = sleep
    started = time.perf_counter()
    try:
        exec(compile(source, f"{version}/autoadd.py", "exec"), scope)
        ended = time.perf_counter()
        real_sleep(0.5)
        registered = len(read_state(port)["plans"])
    finally:
        time.sleep = real_sleep
        for cast in casts:
            cast.stop()
        for driver in drivers:
            driver.quit()
        site.kill()

    def original(t: float) -> float:
        return t - started + jumps[bisect_right(jumps, (t, float("inf"))) - 1][1]

    assert registered == len(saves), (registered, len(saves))
    with ProcessPoolExecutor(1) as pool:
        windows = pool.submit(ask, asked).result()
    return {"rows": rows, "windows": windows, "saves": [original(t) for t in saves], "ended": original(ended),
            **{name: [(original(t), data) for t, data in frames] for name, frames in casts[0].frames.items()}}


def compose(version: str, take: dict, out: Path) -> None:
    from PyQt6.QtCore import QRectF, Qt
    from PyQt6.QtGui import QColor, QGuiApplication, QImage, QPainter, QPen

    from compose import INK, LINE, MANUAL, MUTED, Clip, clock, font, write

    _app = QGuiApplication([])
    main, editor = Clip(take["main"]), Clip(take["editor"])
    height = main.at(main.times[-1]).height()
    total, fps = len(take["saves"]), 8
    right, center = Qt.AlignmentFlag.AlignRight, Qt.AlignmentFlag.AlignHCenter

    def sheet() -> QImage:
        """엑셀 양식의 실제 칸 내용을 표로 그린다."""
        tall, normal = 84, 30
        heights = [tall if name == "실행사항" else normal for name, *_ in take["rows"]]
        columns = [(44, 190), (234, 600), (834, W - 834)]
        image = QImage(W, normal + sum(heights), QImage.Format.Format_RGB32)
        image.fill(QColor("#ffffff"))
        p = QPainter(image)
        p.setFont(font(15))

        def cell(x, y, width, tall, text, back=None, align=Qt.AlignmentFlag.AlignVCenter):
            box = QRectF(x, y, width, tall)
            if back:
                p.fillRect(box, QColor(back))
            p.setPen(QPen(QColor(LINE), 1))
            p.drawRect(box)
            p.setPen(QColor(INK))
            p.drawText(box.adjusted(7, 0, -5, 0), align, text)

        middle = Qt.AlignmentFlag.AlignCenter
        cell(0, 0, 44, normal, "", "#e9edf0")
        for (x, width), name in zip(columns, "ABC"):
            cell(x, 0, width, normal, name, "#e9edf0", middle)
        y = normal
        for number, (row, tall) in enumerate(zip(take["rows"], heights), 1):
            cell(0, y, 44, tall, str(number), "#e9edf0", middle)
            for (x, width), value in zip(columns, row):
                cell(x, y, width, tall, str(value or "").strip(), "#f4f6f8" if x == 44 or number <= 10 else None)
            y += tall
        p.end()
        return image

    def frame(body, count: int | None = None, seconds: float | None = None, speed: int = 0) -> QImage:
        image = QImage(W, HEAD + height, QImage.Format.Format_RGB32)
        image.fill(QColor("#eef1f4"))
        p = QPainter(image)
        p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
        write(p, 20, 12, version, 30, MANUAL, True)
        if count is not None:
            write(p, W / 2, 12, f"{count} / {total}", 30, INK, True, center)
            write(p, W - 110, 12, clock(seconds), 30, INK, True, right)
        if speed:
            write(p, W - 20, 17, f"{speed}x", 24, MUTED, False, right)
        p.setClipRect(QRectF(0, HEAD, W, height))
        p.translate(0, HEAD)
        body(p)
        p.end()
        return image

    def screen(t: float):
        def draw(p: QPainter) -> None:
            p.drawImage(QRectF(0, 0, W, height), main.at(t) or main.at(main.times[0]))
            if popup := editor.at(t):
                p.fillRect(QRectF(0, 0, W, height), QColor(20, 30, 40, 90))
                box = QRectF((W - popup.width()) / 2, (height - popup.height()) / 2 + 14, popup.width(), popup.height())
                p.fillRect(box.adjusted(-1, -30, 1, 1), QColor("#5d6a77"))
                p.fillRect(QRectF(box.left(), box.top() - 29, box.width(), 29), QColor("#dfe4e9"))
                p.drawImage(box, popup)
        return draw

    def question(shot: tuple[int, int, bytes]):
        width, tall, pixels = shot
        window = QImage(pixels, width, tall, QImage.Format.Format_RGB32).copy()

        def draw(p: QPainter) -> None:
            size = min(1.6, 900 / width)
            p.drawImage(QRectF((W - width * size) / 2, (height - tall * size) / 2, width * size, tall * size), window)
        return draw

    def at(t: float, speed: int) -> QImage:
        return frame(screen(t), bisect_right(take["saves"], t), min(t, take["ended"]), speed)

    def frames():
        if take["rows"]:
            form = sheet()
            slack = form.height() - height
            for number in range(5 * fps):
                go = min(max(number / fps - 1.5, 0) / 1.5, 1)
                yield frame(lambda p, y=round(-slack * go * go * (3 - 2 * go)): p.drawImage(0, y, form))
        for shot in take["windows"]:
            yield from [frame(question(shot))] * round(1.4 * fps)
        slow = 5
        turn = take["saves"][min(2, total - 1)] + 1.5
        for number in range(round(turn / slow * fps)):
            yield at(number / fps * slow, slow)
        if turn < take["saves"][-1]:
            fast = round((take["ended"] - turn) / 6 / 10) * 10
            for number in range(round((take["ended"] - turn) / fast * fps)):
                yield at(turn + number / fps * fast, fast)
        yield from [at(take["ended"], 0)] * (3 * fps)

    pipe = subprocess.Popen(
        ["ffmpeg", "-y", "-v", "error", "-f", "rawvideo", "-pix_fmt", "bgr0", "-s", f"{W}x{HEAD + height}", "-r", str(fps),
         "-i", "-", "-vf", "scale=860:-1:flags=lanczos,split[a][b];[a]palettegen=max_colors=128[p];"
         "[b][p]paletteuse=dither=none:diff_mode=rectangle", str(out)], stdin=subprocess.PIPE)
    for image in frames():
        pipe.stdin.write(image.constBits().asstring(image.sizeInBytes()))
    pipe.stdin.close()
    if pipe.wait():
        raise SystemExit("GIF를 만들지 못했습니다.")
    print(out.name, f"{total}건", clock(take["ended"]), f"{out.stat().st_size / 1e6:.1f}MB")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("version", choices=SITE)
    parser.add_argument("--reuse", action="store_true", help="지난 녹화로 GIF만 다시 만든다")
    args = parser.parse_args()
    raw = ROOT / f"demo/raw/{args.version}.pickle"
    if not args.reuse:
        raw.parent.mkdir(exist_ok=True)
        raw.write_bytes(pickle.dumps(record(args.version)))
    compose(args.version, pickle.loads(raw.read_bytes()), ROOT / f"docs/images/{args.version}.gif")


if __name__ == "__main__":
    main()

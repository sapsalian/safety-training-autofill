"""사람이 한 건씩 넣는 모습을 정해진 속도로 재연한다.

타자는 분당 300타, 칸마다 마우스를 옮겨 누르는 데 1초로 잡았다.
내용을 떠올리거나 고쳐 쓰는 시간은 넣지 않았으므로 실제보다 빠른 편이다.
"""

import pickle
import sys
import time
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path[:0] = [str(ROOT / "bench"), str(ROOT / "demo")]

from after import TEMPLATES  # noqa: E402
from before import start_site  # noqa: E402
from screencast import Screencast  # noqa: E402

from safetyplan.site import BrowserSite, load_profile  # noqa: E402

KEY = 60 / 300
MOVE, PRESS = 0.7, 0.3
PORT = 5101

LEAD = "ㄱㄲㄴㄷㄸㄹㅁㅂㅃㅅㅆㅇㅈㅉㅊㅋㅌㅍㅎ"
TWO_KEY_VOWELS = {9, 10, 11, 14, 15, 16, 19}
TWO_KEY_TAILS = {3, 5, 6, 9, 10, 11, 12, 13, 14, 15, 18}


def strokes(char: str) -> list[str]:
    """글쇠를 하나 누를 때마다 화면에 보이는 글자. 한 → ㅎ, 하, 한"""
    code = ord(char) - 0xAC00
    if not 0 <= code < 11172:
        return [char]
    lead, vowel, tail = code // 588, code % 588 // 28, code % 28
    open_syllable = chr(0xAC00 + (lead * 21 + vowel) * 28)
    shown = [LEAD[lead]] + [open_syllable] * (2 if vowel in TWO_KEY_VOWELS else 1)
    return shown + [char] * (0 if not tail else 2 if tail in TWO_KEY_TAILS else 1)


class Person:
    def __init__(self, site: BrowserSite) -> None:
        self.site, self.driver = site, site.driver
        self.clock = time.perf_counter()
        self.position = (760.0, 420.0)
        self.cursor: list[tuple[float, str, float, float, bool]] = []

    def wait(self, seconds: float) -> None:
        """프로그램이 쓴 시간까지 포함해 정해진 속도를 지킨다."""
        self.clock = max(self.clock + seconds, time.perf_counter() - 0.05)
        time.sleep(max(0, self.clock - time.perf_counter()))

    def click(self, window: str, selector: str, offset=(0, 0)):
        element = self.driver.find_element("css selector", selector)
        x, y = self.driver.execute_script(
            "const r=arguments[0].getBoundingClientRect();return [r.left+Math.min(r.width*.5,150),r.top+r.height*.5]", element)
        target = (x + offset[0], y + offset[1])
        start = self.position
        for step in range(1, 15):
            ease = 1 - (1 - step / 14) ** 3
            self.position = tuple(a + (b - a) * ease for a, b in zip(start, target))
            self.cursor.append((time.perf_counter(), window, *self.position, False))
            self.wait(MOVE / 14)
        self.cursor.append((time.perf_counter(), window, *target, True))
        element.click()
        self.wait(PRESS)
        self.cursor.append((time.perf_counter(), window, *target, False))
        return element

    def type(self, element, text: str) -> None:
        done = ""
        for char in text:
            for shown in strokes(char):
                self.driver.execute_script(
                    "arguments[0].value=arguments[1];arguments[0].scrollLeft=1e5;arguments[0].scrollTop=1e5", element, done + shown)
                self.wait(KEY)
            done += char

    def fill(self, values: dict[str, str], fields: dict[str, str]) -> None:
        self.click("editor", "#btn_new > a")
        for name, selector in fields.items():
            element = self.click("editor", selector)
            if element.tag_name == "select":
                self.wait(0.6)
                self.driver.execute_script(
                    "const s=arguments[0];s.selectedIndex=[...s.options].findIndex(o=>o.text===arguments[1])", element, values[name])
                self.wait(0.3)
            else:
                self.type(element, values[name])
        self.click("editor", "#btn_save")
        while self.driver.find_element("css selector", "#save_message").get_attribute("data-state") != "done":
            time.sleep(0.02)
        self.wait(0.4)


def main() -> None:
    server = start_site(PORT)
    site = BrowserSite(f"http://127.0.0.1:{PORT}", load_profile(), headless=True)
    try:
        driver = site.driver
        driver.set_window_size(1196, 950)
        driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride",
                               {"width": 1180, "height": 857, "deviceScaleFactor": 1, "mobile": False})
        site.login("demo", "demo1234")
        site.fetch(2022, 8)
        driver.switch_to.default_content()
        offset = driver.execute_script("const r=document.querySelector('iframe').getBoundingClientRect();return [r.left,r.top]")
        driver.switch_to.frame(driver.find_element("css selector", "iframe"))
        cast = Screencast(driver.capabilities["ms:edgeOptions"]["debuggerAddress"])
        time.sleep(1)

        person = Person(site)
        started = person.clock
        person.click("main", "#btn_new", offset)
        site.wait.until(lambda d: len(d.window_handles) == 2)
        driver.switch_to.window(driver.window_handles[-1])
        driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride",
                               {"width": 860, "height": 640, "deviceScaleFactor": 1, "mobile": False})
        site._find("#btn_new > a", "추가 버튼")
        opened = time.perf_counter()
        person.position = (430, 200)
        ends = []
        fields = load_profile()["editor"]["fields"]
        # 하루에 넣는 두 건: 위험성 평가 회의와 MSDS 교육
        for template in TEMPLATES:
            values = {**vars(template.content), "start_date": "2022/08/01", "end_date": "2022/08/01"}
            person.fill(values, fields)
            ends.append(time.perf_counter() - started)
        time.sleep(0.5)
        cast.stop()
        raw = ROOT / "demo/raw"
        raw.mkdir(exist_ok=True)
        with open(raw / "manual.pickle", "wb") as file:
            pickle.dump({"started": started, "opened": opened, "ends": ends, "cursor": person.cursor, **cast.frames}, file)
        print("건별 끝난 시각", [round(e, 1) for e in ends], {k: len(v) for k, v in cast.frames.items()})
    finally:
        site.close()
        server.kill()


if __name__ == "__main__":
    main()

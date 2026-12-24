"""사람이 한 건씩 넣는 모습을 정해진 속도로 재연한다.

타자는 분당 300타, 칸마다 마우스를 옮겨 누르는 데 1초로 잡았다.
내용을 떠올리거나 고쳐 쓰는 시간은 넣지 않았으므로 실제보다 빠른 편이다.

52건을 이어서 넣으면 한 시간쯤 걸려서, 여러 브라우저가 날짜를 나눠 실제 속도로 동시에 넣고
날짜 순서대로 이어 붙인다. 입력을 빠르게 돌리지는 않는다.
"""

import argparse
import base64
import pickle
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from datetime import date
from pathlib import Path

ROOT = Path(__file__).parents[1]
sys.path[:0] = [str(ROOT / "bench"), str(ROOT / "demo")]

from after import TEMPLATES  # noqa: E402
from before import read_state, start_site, summarize  # noqa: E402
from screencast import Screencast  # noqa: E402
from selenium.common.exceptions import StaleElementReferenceException  # noqa: E402

from safety_training_autofill.site import BrowserSite, load_profile  # noqa: E402

KEY = 60 / 300
MOVE, PRESS = 0.7, 0.3
PORT = 5101
MAIN = {"width": 1180, "height": 857, "deviceScaleFactor": 1, "mobile": False}
EDITOR = {"width": 860, "height": 640, "deviceScaleFactor": 1, "mobile": False}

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

    def locate(self, selector: str):
        """칸과 누를 자리. 화면이 새로 그려지는 중이면 False를 돌려줘 다시 찾게 한다."""
        try:
            element = self.driver.find_element("css selector", selector)
            return element, self.driver.execute_script(
                "const r=arguments[0].getBoundingClientRect();return [r.left+Math.min(r.width*.5,150),r.top+r.height*.5]", element)
        except StaleElementReferenceException:
            return False

    def click(self, window: str, selector: str, offset=(0, 0)):
        element, (x, y) = self.site.wait.until(lambda _d: self.locate(selector))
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
        message = self.driver.find_element("css selector", "#save_message")
        deadline = time.perf_counter() + 10
        while (state := message.get_attribute("data-state")) != "done":
            if state == "error" or time.perf_counter() > deadline:
                console = [entry["message"] for entry in self.driver.get_log("browser")]
                raise RuntimeError(f"저장하지 못했습니다: {message.text} {console}")
            time.sleep(0.02)
        self.wait(0.4)


def record(part: int, days: list[date]) -> dict:
    """며칠 치를 실제 속도로 넣는다. 첫 부분만 목록 화면의 추가 버튼부터 시작한다."""
    site = BrowserSite(f"http://127.0.0.1:{PORT}", load_profile(), headless=True)
    try:
        driver = site.driver
        driver.set_window_size(1196, 950)
        driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", MAIN)
        site.login("demo", "demo1234")
        site.fetch(2022, 8)
        driver.switch_to.default_content()
        offset = driver.execute_script("const r=document.querySelector('iframe').getBoundingClientRect();return [r.left,r.top]")
        driver.switch_to.frame(driver.find_element("css selector", "iframe"))
        # 뒷부분은 빠르게 돌려 보여주므로 1초에 한 장이면 된다
        cast = Screencast(driver.capabilities["ms:edgeOptions"]["debuggerAddress"], gap=0 if part == 0 else 1)
        time.sleep(1)

        person = Person(site)
        started = person.clock
        person.click("main", "#btn_new", offset)
        site.wait.until(lambda d: len(d.window_handles) == 2)
        driver.switch_to.window(driver.window_handles[-1])
        driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", EDITOR)
        site._find("#btn_new > a", "추가 버튼")
        opened = time.perf_counter()
        person.position = (430, 200)
        if part:
            started = person.clock = time.perf_counter()
            person.cursor.clear()
        ends = []
        fields = load_profile()["editor"]["fields"]
        for day in days:
            for template in TEMPLATES:
                text = f"{day:%Y/%m/%d}"
                person.fill({**vars(template.content), "start_date": text, "end_date": text}, fields)
                ends.append(time.perf_counter() - started)
        time.sleep(0.3)
        cast.stop()
        return {"opened": opened - started, "ends": ends,
                "cursor": [(t - started, *rest) for t, *rest in person.cursor],
                **{name: [(t - started, data) for t, data in frames] for name, frames in cast.frames.items()}}
    finally:
        site.close()


def final_list() -> bytes:
    """52건이 모두 들어간 목록 화면."""
    site = BrowserSite(f"http://127.0.0.1:{PORT}", load_profile(), headless=True)
    try:
        site.driver.execute_cdp_cmd("Emulation.setDeviceMetricsOverride", MAIN)
        site.login("demo", "demo1234")
        assert len(site.fetch(2022, 8)) == 52
        return base64.b64decode(site.driver.execute_cdp_cmd("Page.captureScreenshot", {"format": "png"})["data"])
    finally:
        site.close()


def join(parts: list[dict]) -> dict:
    """나눠 찍은 것을 한 사람이 이어서 넣은 것처럼 붙인다."""
    whole = {"opened": parts[0]["opened"], "main": parts[0]["main"], "editor": [], "cursor": [], "ends": []}
    offset = 0.0
    for part in parts:
        last = part["ends"][-1]
        whole["ends"] += [offset + end for end in part["ends"]]
        for name in ("editor", "cursor"):
            whole[name] += [(offset + t, *rest) for t, *rest in part[name] if (not offset or t >= 0) and t <= last]
        offset += last
    return whole


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--parts", type=int, default=13, help="동시에 띄울 브라우저 수")
    parser.add_argument("--days", type=int, default=26, help="앞에서부터 며칠 치를 넣을지")
    args = parser.parse_args()
    days = TEMPLATES[0].rule.dates(2022, 8)[:args.days]
    size = -(-len(days) // args.parts)
    chunks = [days[i:i + size] for i in range(0, len(days), size)]
    server = start_site(PORT)
    try:
        with ProcessPoolExecutor(len(chunks)) as pool:
            jobs = []
            for part, chunk in enumerate(chunks):
                jobs.append(pool.submit(record, part, chunk))
                time.sleep(1.5)  # 브라우저가 한꺼번에 뜨지 않게 한다
            whole = join([job.result() for job in jobs])
        result = summarize(read_state(PORT)["plans"])
        print("걸린 시간", round(whole["ends"][-1], 1), result)
        times = [b - a for a, b in zip([0, *whole["ends"]], whole["ends"])]
        print("건별 시간", [round(t, 1) for t in times])
        if args.days == 26:
            whole["final"], whole["result"] = final_list(), result
            raw = ROOT / "demo/raw"
            raw.mkdir(exist_ok=True)
            (raw / "manual.pickle").write_bytes(pickle.dumps(whole))
    finally:
        server.kill()


if __name__ == "__main__":
    main()

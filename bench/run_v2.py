"""legacy/v2/autoadd.py를 고치지 않고 모의 사이트에서 실행한다.

입력 창과 드라이버 설치만 대신하고, Selenium 4.3에서 없어진 명령을 되살린다.
--speed 20이면 고정 대기를 1/20만 기다리고, 원래 대기 시간은 따로 더해 보고한다.
"""

import argparse
import json
import re
import sys
import time
import types
from pathlib import Path

from selenium import webdriver
from selenium.webdriver.remote.webdriver import WebDriver

parser = argparse.ArgumentParser()
parser.add_argument("--url", required=True)
parser.add_argument("--year", default="2022")
parser.add_argument("--month", default="7")
parser.add_argument("--speed", type=float, default=1)
parser.add_argument("--stop-after", type=int, default=0, help="N건 저장 뒤 강제 종료를 흉내 낸다")
args = parser.parse_args()

answers = iter(["demo", args.year, args.month])
gui = types.ModuleType("pyautogui")
gui.prompt = lambda *_a, **_k: next(answers)
gui.password = lambda *_a, **_k: "demo1234"
gui.confirm = lambda *_a, **_k: "맞습니다"
manager = types.ModuleType("webdriver_manager.microsoft")
manager.EdgeChromiumDriverManager = lambda: types.SimpleNamespace(install=lambda: None)
sys.modules.update({
    "pyautogui": gui,
    "webdriver_manager": types.ModuleType("webdriver_manager"),
    "webdriver_manager.microsoft": manager,
})
WebDriver.find_element_by_css_selector = lambda self, s: self.find_element("css selector", s)
WebDriver.find_element_by_tag_name = lambda self, s: self.find_element("tag name", s)

drivers = []
real_edge = webdriver.Edge


def headless_edge(**_kwargs):
    options = webdriver.EdgeOptions()
    options.add_argument("--headless=new")
    drivers.append(real_edge(options=options))
    return drivers[-1]


webdriver.Edge = headless_edge

real_sleep = time.sleep
skipped = 0.0
saves = 0


class Stopped(Exception):
    pass


def sleep(seconds):
    """옛 코드는 저장을 누른 직후에만 3초를 쉬고 i를 늘린다. 그 시점을 저장 횟수로 센다."""
    global skipped, saves
    real_sleep(seconds / args.speed)
    skipped += seconds - seconds / args.speed
    if seconds == 3 and "is_on" in scope and scope.get("on_select") is not scope.get("_seen"):
        scope["_seen"] = scope.get("on_select")
        saves += 1
        if args.stop_after and saves >= args.stop_after:
            raise Stopped


source = (Path(__file__).parents[1] / "legacy/v2/autoadd.py").read_text(encoding="utf-8")
source = re.sub(r"https://safety\.example\.com", args.url, source)
scope = {"__name__": "__main__"}
time.sleep = sleep
started = time.perf_counter()
try:
    exec(compile(source, "autoadd.py", "exec"), scope)
except Stopped:
    pass
except Stopped:
    pass
except Exception:
    print('page:', drivers[-1].current_url, file=sys.stderr)
    raise
finally:
    for driver in drivers:
        driver.quit()
elapsed = time.perf_counter() - started
print(json.dumps({"measured": round(elapsed, 1), "original_time": round(elapsed + skipped, 1), "saves": saves}))

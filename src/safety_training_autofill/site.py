"""엣지 브라우저로 안전관리 사이트를 다룬다. 메뉴와 칸 위치는 설정 파일에서 읽는다."""

from __future__ import annotations

import json
from dataclasses import asdict
from datetime import date
from pathlib import Path

from selenium import webdriver
from selenium.common.exceptions import StaleElementReferenceException, TimeoutException, WebDriverException
from selenium.webdriver.common.by import By
from selenium.webdriver.support import expected_conditions as ec
from selenium.webdriver.support.select import Select
from selenium.webdriver.support.ui import WebDriverWait

from .domain import Plan, SiteRecord
from .engine import LoginFailed, SaveRejected, SaveUnknown, SiteError

CSS = By.CSS_SELECTOR
SITES = Path(__file__).parent / "sites"


def load_profile(name: str = "mock") -> dict:
    return json.loads((SITES / f"{name}.json").read_text(encoding="utf-8"))


class BrowserSite:
    def __init__(self, base_url: str, profile: dict, *, headless: bool = False, timeout: float = 10) -> None:
        self.base_url = base_url.rstrip("/")
        self.profile = profile
        options = webdriver.EdgeOptions()
        if headless:
            options.add_argument("--headless=new")
        try:
            self.driver = webdriver.Edge(options=options)
        except WebDriverException as exc:
            raise SiteError("엣지 브라우저를 열지 못했습니다.") from exc
        self.wait = WebDriverWait(self.driver, timeout, poll_frequency=0.05)
        self.main = self.driver.current_window_handle
        self.editor: str | None = None

    def close(self) -> None:
        try:
            self.driver.quit()
        except WebDriverException:
            pass

    def login(self, user: str, password: str) -> None:
        login = self.profile["login"]
        try:
            self.driver.get(self.base_url + self.profile["login_path"])
        except WebDriverException as exc:
            raise SiteError(f"사이트에 접속하지 못했습니다: {self.base_url}") from exc
        self._find(login["user"], "아이디 칸").send_keys(user)
        self._find(login["password"], "비밀번호 칸").send_keys(password)
        self._find(login["submit"], "로그인 버튼").click()

        first_menu = self.profile["menu"][0]

        def outcome(driver):
            if driver.find_elements(CSS, first_menu):
                return "ok"
            try:
                errors = driver.find_elements(CSS, login["error"])
                return errors[0].text if errors and errors[0].text else False
            except StaleElementReferenceException:  # 찾은 직후 다음 화면으로 넘어갔다
                return False

        try:
            result = self.wait.until(outcome)
        except TimeoutException:
            raise SiteError("로그인한 뒤 메뉴를 찾지 못했습니다. 사이트 메뉴가 바뀌었는지 확인하세요.") from None
        if result != "ok":
            raise LoginFailed(result)
        for selector in self.profile["menu"]:
            self._find(selector, "교육계획 메뉴").click()

    def fetch(self, year: int, month: int) -> list[SiteRecord]:
        spec = self.profile["list"]
        self._to_list()
        table = self._find(spec["table"], "계획 목록")
        box = self._find(spec["month"], "조회할 달 칸")
        box.clear()
        box.send_keys(f"{year:04}-{month:02}")
        self._find(spec["search"], "조회 버튼").click()
        try:
            self.wait.until(ec.staleness_of(table))
        except TimeoutException:
            raise SiteError("계획 목록을 새로 불러오지 못했습니다.") from None
        table = self._find(spec["table"], "계획 목록")
        if table.get_attribute(spec["month_attribute"]) != f"{year:04}-{month:02}":
            raise SiteError("사이트가 다른 달의 목록을 보여줬습니다.")
        # 한 칸씩 읽으면 수백 번 왕복하므로 한 번에 읽는다.
        rows = self.driver.execute_script(
            "return [...document.querySelectorAll(arguments[0])]"
            ".map(r => [...r.cells].map(c => c.textContent.trim()))", spec["rows"],
        )
        return [self._record(dict(zip(spec["columns"], row))) for row in rows]

    def create(self, plan: Plan) -> None:
        spec = self.profile["editor"]
        self._to_editor()
        self._find(spec["new"], "추가 버튼").click()
        day = f"{plan.day:%Y/%m/%d}"
        values = {**asdict(plan.content), "start_date": day, "end_date": day}
        for name, selector in spec["fields"].items():
            box = self._find(selector, f"{name} 칸")
            if box.tag_name == "select":
                Select(box).select_by_visible_text(values[name])
            else:
                box.clear()
                box.send_keys(values[name])
        message = self._find(spec["message"], "저장 알림", visible=False)
        self._find(spec["save"], "저장 버튼").click()
        try:
            state = self.wait.until(
                lambda _: (s := message.get_attribute(spec["state_attribute"])) in ("done", "error") and s
            )
        except (TimeoutException, WebDriverException):
            self._drop_editor()
            raise SaveUnknown("저장 결과를 확인하지 못했습니다.") from None
        if state == "error":
            raise SaveRejected(message.text)

    # 창 이동
    def _to_list(self) -> None:
        try:
            self.driver.switch_to.window(self.main)
            self.driver.switch_to.default_content()
            self.driver.switch_to.frame(self._find(self.profile["frame"], "계획 화면"))
        except WebDriverException as exc:
            raise SiteError("브라우저 창이 닫혔습니다.") from exc

    def _to_editor(self) -> None:
        if self.editor in self.driver.window_handles:
            self.driver.switch_to.window(self.editor)
            return
        self._to_list()
        known = set(self.driver.window_handles)
        self._find(self.profile["open_editor"], "추가 버튼").click()
        try:
            self.wait.until(lambda d: set(d.window_handles) - known)
        except TimeoutException:
            raise SiteError("등록 창이 열리지 않았습니다.") from None
        self.editor = (set(self.driver.window_handles) - known).pop()
        self.driver.switch_to.window(self.editor)

    def _drop_editor(self) -> None:
        """응답을 기다리다 만 창은 버리고 다음에 새로 연다."""
        try:
            self.driver.close()
        except WebDriverException:
            pass
        self.editor = None

    def _find(self, selector: str, what: str, visible: bool = True):
        ready = ec.visibility_of_element_located if visible else ec.presence_of_element_located
        try:
            return self.wait.until(ready((CSS, selector)))
        except TimeoutException:
            raise SiteError(f"사이트에서 {what}을(를) 찾지 못했습니다.") from None

    @staticmethod
    def _record(row: dict) -> SiteRecord:
        year, month, day = map(int, row.pop("day").split("/"))
        return SiteRecord(day=date(year, month, day), **row)

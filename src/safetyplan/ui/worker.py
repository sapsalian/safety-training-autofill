"""브라우저 작업을 화면과 따로 돌린다."""

from __future__ import annotations

import threading
from dataclasses import dataclass

from PyQt6.QtCore import QThread, pyqtSignal
from selenium.common.exceptions import WebDriverException

from ..domain import Plan, compare
from ..engine import SiteError, sync
from ..site import BrowserSite, load_profile


@dataclass(frozen=True)
class Account:
    url: str
    user: str
    password: str
    show_browser: bool


class SiteWorker(QThread):
    """사이트를 읽어 알린 뒤, 사용자가 승인하면 같은 로그인으로 이어서 등록한다."""

    checked = pyqtSignal(object)  # 사이트 목록
    progress = pyqtSignal(int, int, object, str)
    synced = pyqtSignal(object)   # Report
    failed = pyqtSignal(object)

    def __init__(self, account: Account, plans: list[Plan], year: int, month: int) -> None:
        super().__init__()
        self.account, self.plans = account, plans
        self.year, self.month = year, month
        self._approved = False
        self._answered = threading.Event()

    def answer(self, approved: bool) -> None:
        self._approved = approved
        self._answered.set()

    def stop(self) -> None:
        self.requestInterruption()
        self._answered.set()

    def run(self) -> None:
        site = None
        try:
            site = BrowserSite(self.account.url, load_profile(), headless=not self.account.show_browser)
            site.login(self.account.user, self.account.password)
            records = site.fetch(self.year, self.month)
            self.checked.emit(records)
            if not compare(self.plans, records).missing:
                return
            self._answered.wait()
            if self._approved and not self.isInterruptionRequested():
                self.synced.emit(sync(site, self.plans, self.year, self.month, progress=self.progress.emit,
                                      should_stop=self.isInterruptionRequested))
        except SiteError as exc:
            self.failed.emit(exc)
        except WebDriverException:
            self.failed.emit(SiteError("브라우저와 연결이 끊겼습니다. 다시 누르면 남은 것만 이어서 등록합니다."))
        finally:
            if site:
                site.close()

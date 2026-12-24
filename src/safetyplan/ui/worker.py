"""브라우저 작업을 화면과 따로 돌린다."""

from __future__ import annotations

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
    progress = pyqtSignal(int, int, object, str)
    compared = pyqtSignal(object, object)  # Diff, 사이트 목록
    synced = pyqtSignal(object)            # Report
    failed = pyqtSignal(object)

    def __init__(self, account: Account, plans: list[Plan], year: int, month: int, register: bool) -> None:
        super().__init__()
        self.account, self.plans = account, plans
        self.year, self.month, self.register = year, month, register

    def run(self) -> None:
        site = None
        try:
            site = BrowserSite(self.account.url, load_profile(), headless=not self.account.show_browser)
            site.login(self.account.user, self.account.password)
            if self.register:
                self.synced.emit(sync(site, self.plans, self.year, self.month, progress=self.progress.emit,
                                      should_stop=self.isInterruptionRequested))
            else:
                records = site.fetch(self.year, self.month)
                self.compared.emit(compare(self.plans, records), records)
        except SiteError as exc:
            self.failed.emit(exc)
        except WebDriverException:
            self.failed.emit(SiteError("브라우저와 연결이 끊겼습니다. 다시 비교하면 남은 것만 이어서 등록합니다."))
        finally:
            if site:
                site.close()

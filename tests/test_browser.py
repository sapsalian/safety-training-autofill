"""모의 사이트에 실제 엣지로 등록한다."""

import threading

import pytest
from app import create_app
from selenium.common.exceptions import StaleElementReferenceException
from werkzeug.serving import make_server

from safety_training_autofill.domain import Content, Rule, Template, expand
from safety_training_autofill.engine import LoginFailed, sync
from safety_training_autofill.site import BrowserSite, load_profile

pytestmark = pytest.mark.browser
PLANS = expand(Template(Content("MSDS 교육", trainer="보건관리자", detail="첫 줄\n둘째 줄"), Rule(frozenset({0}))), 2022, 8)


@pytest.fixture
def open_site():
    servers, sites = [], []

    def start(timeout=5.0, **options):
        app = create_app(latency=0, **options)
        server = make_server("127.0.0.1", 0, app, threaded=True)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        servers.append(server)
        site = BrowserSite(f"http://127.0.0.1:{server.port}", load_profile(), headless=True, timeout=timeout)
        sites.append(site)
        return site, lambda: app.test_client().get("/_test/state").json

    yield start
    for site in sites:
        site.close()
    for server in servers:
        server.shutdown()


def test_register_then_rerun(open_site):
    site, state = open_site()
    site.login("demo", "demo1234")
    assert sync(site, PLANS, 2022, 8).created == 4  # 월요일 5번 가운데 광복절 제외
    assert sync(site, PLANS, 2022, 8).already == 4
    assert [p["start_date"] for p in state()["plans"]] == ["2022/08/01", "2022/08/08", "2022/08/22", "2022/08/29"]
    assert state()["plans"][0]["detail"] == "첫 줄\n둘째 줄"


def test_failed_saves_are_retried(open_site):
    site, state = open_site(fail_every=2)
    site.login("demo", "demo1234")
    assert sync(site, PLANS, 2022, 8).failures == {}
    assert len(state()["plans"]) == 4


def test_hanging_answer_does_not_duplicate(open_site):
    site, state = open_site(timeout=2.0, hang_every=2, hang_seconds=4)
    site.login("demo", "demo1234")
    assert sync(site, PLANS, 2022, 8).failures == {}
    assert (len(state()["plans"]), state()["save_attempts"]) == (4, 4)


def test_login_survives_page_change_while_reading_error(open_site, monkeypatch):
    """로그인 화면의 오류 칸을 찾은 직후 다음 화면으로 넘어가도 로그인은 이어진다."""
    site, _ = open_site()
    find, raced = site.driver.find_elements, []

    class Gone:
        @property
        def text(self):
            raced.append(True)
            raise StaleElementReferenceException

    def racing(by, selector):
        if raced:
            return find(by, selector)
        return [Gone()] if selector == site.profile["login"]["error"] else []

    monkeypatch.setattr(site.driver, "find_elements", racing)
    site.login("demo", "demo1234")
    assert raced


def test_wrong_password(open_site):
    site, _ = open_site()
    with pytest.raises(LoginFailed, match="올바르지 않습니다"):
        site.login("demo", "wrong")

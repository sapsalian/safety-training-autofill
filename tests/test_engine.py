"""가짜 사이트로 저장 실패, 응답 없음, 중단을 재현한다."""

from safety_training_autofill.domain import Content, SiteRecord, Template, expand
from safety_training_autofill.engine import SaveRejected, SaveUnknown, sync

PLANS = expand(Template(Content("MSDS 교육", trainer="보건관리자")), 2022, 8)


class FakeSite:
    def __init__(self, script=()):
        self.rows = []
        self.script = list(script)  # 저장할 때마다 하나씩 꺼내 쓰는 결과
        self.creates = 0

    def login(self, user, password): ...
    def close(self): ...

    def fetch(self, year, month):
        return list(self.rows)

    def create(self, plan):
        self.creates += 1
        result = self.script.pop(0) if self.script else "ok"
        if result == "reject":
            raise SaveRejected("일시적인 오류")
        if result != "lost" and result != "silent":
            c = plan.content
            self.rows.append(SiteRecord(plan.day, c.title, c.kind, c.trainer, c.start_time, c.end_time,
                                        c.place, c.trainee))
        if result in ("lost", "late"):
            raise SaveUnknown("응답 없음")


def run(site, **kwargs):
    return sync(site, PLANS, 2022, 8, **kwargs)


def test_registers_everything_once():
    site = FakeSite()
    report = run(site)
    assert (report.created, report.already, len(site.rows)) == (26, 0, 26)


def test_second_run_does_nothing():
    site = FakeSite()
    run(site)
    report = run(site)
    assert (report.created, report.already, site.creates) == (0, 26, 26)


def test_resumes_after_stop():
    site = FakeSite()
    stopped = run(site, should_stop=lambda: site.creates >= 10)
    assert (stopped.stopped, stopped.created, len(stopped.missing)) == (True, 10, 16)
    assert stopped.failures == {}
    assert run(site).created == 16
    assert len(site.rows) == 26


def test_retries_rejected_save():
    site = FakeSite(["reject", "reject"])
    report = run(site)
    assert (report.created, report.failures, len(site.rows)) == (26, {}, 26)


def test_late_answer_does_not_duplicate():
    site = FakeSite(["late"])
    run(site)
    assert (site.creates, len(site.rows)) == (26, 26)


def test_lost_save_is_retried():
    site = FakeSite(["lost"])
    run(site)
    assert (site.creates, len(site.rows)) == (27, 26)


def test_gives_up_and_reports_reason():
    site = FakeSite(["reject"] * 3)
    report = run(site)
    assert report.created == 25
    assert report.failures == {PLANS[0].key: "일시적인 오류"}


def test_success_message_without_record_is_a_failure():
    report = run(FakeSite(["silent"]))
    assert report.created == 25
    assert "목록에 없습니다" in report.failures[PLANS[0].key]

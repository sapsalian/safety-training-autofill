from datetime import date

from safetyplan.domain import (
    Content, Plan, Rule, SiteRecord, State, Template, compare, expand, merge, templates_from_site,
)

MEETING = Content("위험성 평가 회의", "회의", "현장소장", "15:00", "16:00", "회의실", "관리감독자", "고위험 작업 선별")


def on_site(plan: Plan, **changes) -> SiteRecord:
    c = plan.content
    values = dict(day=plan.day, title=c.title, kind=c.kind, trainer=c.trainer, start_time=c.start_time,
                  end_time=c.end_time, place=c.place, trainee=c.trainee)
    return SiteRecord(**{**values, **changes})


def test_rule_skips_sundays_and_holidays():
    days = Rule().dates(2022, 8)
    assert len(days) == 26
    assert date(2022, 8, 15) not in days  # 광복절
    assert all(d.weekday() != 6 for d in days)


def test_rule_skips_substitute_holiday():
    assert date(2022, 10, 10) not in Rule().dates(2022, 10)  # 한글날 대체공휴일


def test_rule_can_keep_holidays():
    assert date(2022, 8, 15) in Rule(skip_holidays=False).dates(2022, 8)


def test_rule_nth_weekday():
    first_monday = Rule(frozenset({0}), frozenset({1}))
    assert first_monday.dates(2022, 8) == [date(2022, 8, 1)]
    assert first_monday.describe() == "1번째 월, 공휴일 제외"


def test_merge_keeps_edited_plan():
    edited = Plan(date(2022, 8, 1), Content("위험성 평가 회의", start_time="15:00", place="현장 사무실"))
    result = merge([edited], expand(Template(MEETING), 2022, 8))
    assert len(result) == 26
    assert result[0] is edited


def test_compare_states():
    plans = expand(Template(MEETING), 2022, 8)[:4]
    records = [
        on_site(plans[0]),
        on_site(plans[1], place="다른 곳"),
        on_site(plans[2]), on_site(plans[2]),
        on_site(plans[0], title="다른 사람이 넣은 교육"),
    ]
    diff = compare(plans, records)
    assert [i.state for i in diff.items] == [State.SAME, State.DIFFERENT, State.DUPLICATED, State.NEW]
    assert diff.items[1].differences == ("장소",)
    assert [r.title for r in diff.only_on_site] == ["다른 사람이 넣은 교육"]


def test_compare_ignores_whitespace():
    plan = Plan(date(2022, 8, 1), Content("MSDS  교육 ", trainee="신규\n근로자"))
    diff = compare([plan], [on_site(plan, title="MSDS 교육", trainee="신규 근로자")])
    assert diff.items[0].state is State.SAME


def test_templates_from_site_groups_and_skips_known():
    plans = expand(Template(MEETING), 2022, 8)
    records = [on_site(p) for p in plans]
    found = templates_from_site(records, [])
    assert len(found) == 1
    assert found[0].rule.weekdays == frozenset(range(6))
    assert templates_from_site(records, [Template(MEETING)]) == []

from datetime import date

from safety_training_autofill.domain import Content, Rule, Template, expand, record_of
from safety_training_autofill.store import Store


def test_template_and_month_round_trip(tmp_path):
    store = Store(tmp_path / "a.db")
    saved = store.save_template(Template(Content("정기 교육", place="교육장"), Rule(frozenset({1}), frozenset({2}))))
    store.replace_month(2022, 8, expand(saved, 2022, 8))
    store.close()
    store = Store(tmp_path / "a.db")
    assert store.templates() == [saved]
    [plan] = store.plans(2022, 8)
    assert (plan.day, plan.content, plan.template_id) == (date(2022, 8, 9), saved.content, saved.id)
    assert store.plans(2022, 9) == []


def test_archived_template_keeps_plans_and_suggestions():
    store = Store(":memory:")
    saved = store.save_template(Template(Content("정기 교육", place="교육장")))
    store.replace_month(2022, 8, expand(saved, 2022, 8))
    store.archive_template(saved.id)
    assert store.templates() == []
    assert len(store.plans(2022, 8)) == 26
    assert store.used_values("place") == ["교육장"]


def test_archived_template_can_be_listed_and_restored():
    store = Store(":memory:")
    saved = store.save_template(Template(Content("정기 교육")))
    store.archive_template(saved.id)
    assert store.templates(also={saved.id}) == [saved]
    store.archive_template(saved.id, False)
    assert store.templates() == [saved]


def test_snapshot_round_trip():
    store = Store(":memory:")
    assert store.snapshot(2022, 8) is None
    records = [record_of(plan) for plan in expand(Template(Content("정기 교육", place="교육장")), 2022, 8)]
    store.save_snapshot(2022, 8, records)
    assert store.snapshot(2022, 8)[1] == records

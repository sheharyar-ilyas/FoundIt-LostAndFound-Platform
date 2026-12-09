from datetime import date, datetime
from types import SimpleNamespace
from app.matching import match_score, find_matches


def item(id, kind, category="Electronics", title="Black Sony headphones",
         location="Main Library", item_date=date(2026, 11, 12)):
    return SimpleNamespace(id=id, kind=kind, category=category, title=title,
                           location=location, item_date=item_date, created_at=datetime(2026, 11, 13))


def test_matching_similar_opposite_kind():
    assert match_score(item(1, 'lost'), item(2, 'found')) >= 80


def test_matching_rejects_same_kind_and_category():
    assert match_score(item(1, 'lost'), item(2, 'lost')) == 0
    assert match_score(item(1, 'lost'), item(2, 'found', category='Books & Notes')) == 0


def test_matches_prioritized_and_limited():
    report = item(1, 'lost')
    near = item(2, 'found')
    far = item(3, 'found', title='USB cable', location='Canteen', item_date=date(2025, 1, 1))
    output = find_matches(report, [far, near], limit=1)
    assert output == [(near, match_score(report, near))]

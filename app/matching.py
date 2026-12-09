"""Transparent matching rules (FR-06).

Only compare opposite report types in the same category. Award:
  category 40, title token overlap up to 35, location overlap up to 15,
  dates <=7 days 10 / <=30 days 5. Require a score >=55.
"""
import re

STOPWORDS = {"a", "an", "the", "my", "item", "found", "lost", "at", "in", "near", "of", "and", "for"}


def tokens(value):
    return {t for t in re.findall(r"[a-z0-9]+", (value or "").lower()) if len(t) > 1 and t not in STOPWORDS}


def overlap(a, b):
    left, right = tokens(a), tokens(b)
    return len(left & right) / max(1, len(left | right))


def match_score(first, second):
    if first.kind == second.kind or first.category != second.category or first.id == second.id:
        return 0
    title = overlap(first.title, second.title)
    loc = overlap(first.location, second.location)
    delta = abs((first.item_date - second.item_date).days)
    date_points = 10 if delta <= 7 else 5 if delta <= 30 else 0
    return round(40 + (35 * title) + (15 * loc) + date_points)


def find_matches(report, candidates, limit=6):
    matches = [(item, match_score(report, item)) for item in candidates]
    return sorted(((item, score) for item, score in matches if score >= 55), key=lambda p: (-p[1], -p[0].created_at.timestamp()))[:limit]

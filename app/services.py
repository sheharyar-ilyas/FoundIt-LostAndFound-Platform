from .extensions import db
from .models import Notification, StatusHistory


def notify(user_id, title, body, link=None):
    db.session.add(Notification(user_id=user_id, title=title[:140], body=body[:300], link=link))


def set_report_status(report, new_status, actor_id, note):
    if report.status == new_status:
        return
    old = report.status
    report.status = new_status
    db.session.add(StatusHistory(report=report, actor_id=actor_id, old_status=old, new_status=new_status, note=note[:255]))


def sync_claimed_status(report, actor_id):
    if report.status not in {"open", "claimed"}:
        return
    active = report.claims.filter_by(status="pending").count()
    set_report_status(report, "claimed" if active else "open", actor_id, "Pending ownership claim" if active else "No active claims")

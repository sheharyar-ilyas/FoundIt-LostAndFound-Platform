from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user
from .extensions import db
from .models import Claim, Report, ReportFlag, utcnow
from .security import admin_required, clean_text
from .services import notify, set_report_status, sync_claimed_status

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.get("/")
@admin_required
def dashboard():
    pending = db.session.query(Claim).filter_by(status="pending").order_by(Claim.created_at.asc()).all()
    recent = db.session.query(Claim).filter(Claim.status != "pending").order_by(Claim.reviewed_at.desc()).limit(20).all()
    flags = db.session.query(ReportFlag).filter_by(status="pending").order_by(ReportFlag.created_at.asc()).all()
    return render_template("admin/dashboard.html", pending=pending, recent=recent, flags=flags)


@bp.post("/claims/<int:claim_id>/review")
@admin_required
def review(claim_id):
    # A row lock prevents two admins from adjudicating the same claim concurrently on MySQL.
    claim = db.session.query(Claim).filter_by(id=claim_id).with_for_update().first_or_404()
    report = db.session.query(Report).filter_by(id=claim.report_id).with_for_update().first()
    action = request.form.get("decision")
    note = clean_text(request.form.get("note"), 1000, 0) or ""
    if action not in {"approve", "reject"} or claim.status != "pending":
        abort(400, "This claim has already been reviewed or the decision is invalid.")
    if report.kind != "found" or report.status not in {"open", "claimed"}:
        abort(400, "Item is no longer open for claim review.")
    claim.status = "approved" if action == "approve" else "rejected"
    claim.admin_note = note
    claim.reviewed_by_id = current_user.id
    claim.reviewed_at = utcnow()
    if action == "approve":
        # Other pending claims must no longer remain open after the item is returned.
        others = db.session.query(Claim).filter(Claim.report_id == report.id,
                                              Claim.id != claim.id, Claim.status == "pending").all()
        for other in others:
            other.status = "rejected"
            other.admin_note = "Another ownership claim for this item was approved."
            other.reviewed_by_id = current_user.id
            other.reviewed_at = utcnow()
            notify(other.claimant_id, "Claim not approved", f"Another claim for '{report.title}' was approved.",
                   url_for("claims.detail", claim_id=other.id))
        set_report_status(report, "returned", current_user.id, "Administrator approved an ownership claim")
    else:
        # Autoflush makes the rejected state visible to the pending-claims count.
        db.session.flush()
        sync_claimed_status(report, current_user.id)
    notify(claim.claimant_id, f"Claim {claim.status}",
           f"Your ownership claim for '{report.title}' was {claim.status}.",
           url_for("claims.detail", claim_id=claim.id))
    notify(report.author_id, "Claim review completed", f"A claim for '{report.title}' was {claim.status}.",
           url_for("claims.detail", claim_id=claim.id))
    db.session.commit()
    flash(f"Claim {claim.status} successfully.", "success")
    return redirect(url_for("admin.dashboard"))


@bp.post("/flags/<int:flag_id>/review")
@admin_required
def review_flag(flag_id):
    flag = db.session.query(ReportFlag).filter_by(id=flag_id).with_for_update().first()
    if flag is None:
        abort(404)
    decision = request.form.get("decision")
    if flag.status != "pending" or decision not in {"dismiss", "close"}:
        abort(400, "Invalid flag review decision.")
    report = db.session.query(Report).filter_by(id=flag.report_id).with_for_update().first()
    if decision == "close" and report.status in {"open", "claimed"}:
        # Reject all pending claims when taking a suspicious report offline.
        for claim in report.claims.filter_by(status="pending").all():
            claim.status = "rejected"
            claim.admin_note = "The reported item was removed after administrator moderation."
            claim.reviewed_by_id = current_user.id
            claim.reviewed_at = utcnow()
            notify(claim.claimant_id, "Claim closed", f"The report for '{report.title}' was closed by an administrator.",
                   url_for("claims.detail", claim_id=claim.id))
        set_report_status(report, "closed", current_user.id, "Closed after report moderation")
        notify(report.author_id, "Report moderated", f"Your report '{report.title}' was closed after review.",
               url_for("reports.detail", report_id=report.id))
    elif decision == "close":
        abort(400, "Only active reports can be closed by moderation.")
    for other_flag in db.session.query(ReportFlag).filter_by(report_id=report.id, status="pending").all():
        other_flag.status = "resolved"
        other_flag.resolved_by_id = current_user.id
        other_flag.resolved_at = utcnow()
    db.session.commit()
    flash("Report flag reviewed.", "success")
    return redirect(url_for("admin.dashboard"))

from flask import Blueprint, abort, flash, redirect, render_template, request, send_file, url_for
from flask_login import current_user
from .extensions import db
from .models import Claim, Report
from .security import clean_text, verified_required
from .services import notify, sync_claimed_status
from .uploads import save_image, open_image

bp = Blueprint("claims", __name__, url_prefix="/claims")


def can_view(claim, user):
    return user.is_authenticated and (user.is_admin or user.id in {claim.claimant_id, claim.report.author_id})


@bp.route("/new/<int:report_id>", methods=["GET", "POST"])
@verified_required
def create(report_id):
    report = db.get_or_404(Report, report_id)
    if report.kind != "found" or report.status not in {"open", "claimed"}:
        abort(400, "Only active found-item reports can be claimed.")
    if report.author_id == current_user.id:
        abort(403)
    if report.claims.filter_by(claimant_id=current_user.id).first():
        flash("You have already submitted a claim for this item.", "warning")
        return redirect(url_for("reports.detail", report_id=report.id))
    if request.method == "POST":
        explanation = clean_text(request.form.get("explanation"), 3000, 20)
        if not explanation:
            flash("Describe how the item belongs to you (20–3000 characters).", "error")
        else:
            filename = save_image(request.files.get("evidence"), "evidence")
            claim = Claim(report=report, claimant_id=current_user.id, explanation=explanation,
                          evidence_filename=filename)
            db.session.add(claim)
            db.session.flush()
            sync_claimed_status(report, current_user.id)
            notify(report.author_id, "New ownership claim", f"A claim was submitted for '{report.title}'.",
                   url_for("claims.detail", claim_id=claim.id))
            db.session.commit()
            flash("Claim submitted for administrator review. You can contact the finder privately.", "success")
            return redirect(url_for("claims.detail", claim_id=claim.id))
    return render_template("claims/form.html", report=report)


@bp.get("/mine")
@verified_required
def mine():
    submitted = db.session.query(Claim).filter_by(claimant_id=current_user.id).order_by(Claim.created_at.desc()).all()
    received = db.session.query(Claim).join(Report).filter(Report.author_id == current_user.id).order_by(Claim.created_at.desc()).all()
    return render_template("claims/mine.html", submitted=submitted, received=received)


@bp.get("/<int:claim_id>")
@verified_required
def detail(claim_id):
    claim = db.get_or_404(Claim, claim_id)
    if not can_view(claim, current_user):
        abort(403)
    return render_template("claims/detail.html", claim=claim)


@bp.get("/<int:claim_id>/evidence")
@verified_required
def evidence(claim_id):
    claim = db.get_or_404(Claim, claim_id)
    if not can_view(claim, current_user):
        abort(403)
    if not claim.evidence_filename:
        abort(404)
    path = open_image("evidence", claim.evidence_filename)
    if path is None:
        abort(404)
    response = send_file(path, mimetype="image/webp", max_age=0)
    response.headers["Cache-Control"] = "private, no-store"
    return response

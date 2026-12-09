from datetime import date
from flask import Blueprint, abort, flash, redirect, render_template, request, send_file, url_for
from flask_login import current_user
from sqlalchemy import or_
from .extensions import db
from .models import Report, ReportFlag, StatusHistory, utcnow
from .matching import find_matches
from .security import clean_text, verified_required
from .services import set_report_status
from .uploads import save_image, open_image, delete_database_image

bp = Blueprint("reports", __name__)

CATEGORIES = (
    "Electronics", "ID & Cards", "Keys", "Bags", "Books & Notes",
    "Clothing", "Jewelry & Accessories", "Other",
)


def form_data(existing=None):
    kind = request.form.get("kind", existing.kind if existing else "")
    title = clean_text(request.form.get("title"), 120, 3)
    category = request.form.get("category")
    description = clean_text(request.form.get("description"), 2000, 10)
    location = clean_text(request.form.get("location"), 140, 2)
    try:
        item_date = date.fromisoformat(request.form.get("item_date", ""))
    except ValueError:
        item_date = None
    if kind not in {"lost", "found"}:
        return None, "Choose Lost or Found."
    if existing and kind != existing.kind:
        return None, "You cannot change the type of an existing report."
    if not title:
        return None, "Item name must be 3–120 characters."
    if category not in CATEGORIES:
        return None, "Select a valid category."
    if not description:
        return None, "Describe the item (10–2000 characters)."
    if not location:
        return None, "Enter a campus location (2–140 characters)."
    if not item_date or item_date > date.today() or item_date.year < 2000:
        return None, "Choose a valid date (not in the future)."
    return dict(kind=kind, title=title, category=category, description=description,
                location=location, item_date=item_date), None


@bp.get("/")
def home():
    recent = db.session.query(Report).filter(Report.status.in_(["open", "claimed"]))\
        .order_by(Report.created_at.desc()).limit(6).all()
    found_count = db.session.query(Report).filter_by(kind="found").count()
    lost_count = db.session.query(Report).filter_by(kind="lost").count()
    returned_count = db.session.query(Report).filter_by(status="returned").count()
    return render_template("home.html", recent=recent, found_count=found_count,
                           lost_count=lost_count, returned_count=returned_count)


@bp.get("/browse")
def browse():
    query = db.session.query(Report).filter(Report.status.in_(["open", "claimed", "returned"]))
    search = (request.args.get("q") or "").strip()[:100]
    kind = request.args.get("kind", "")
    category = request.args.get("category", "")
    location = (request.args.get("location") or "").strip()[:100]
    start = request.args.get("from", "")
    end = request.args.get("to", "")
    if search:
        pattern = f"%{search}%"
        query = query.filter(or_(Report.title.ilike(pattern), Report.description.ilike(pattern)))
    if kind in {"lost", "found"}:
        query = query.filter_by(kind=kind)
    if category in CATEGORIES:
        query = query.filter_by(category=category)
    if location:
        query = query.filter(Report.location.ilike(f"%{location}%"))
    try:
        if start:
            query = query.filter(Report.item_date >= date.fromisoformat(start))
        if end:
            query = query.filter(Report.item_date <= date.fromisoformat(end))
    except ValueError:
        flash("Date filter was invalid and has been ignored.", "warning")
    page = request.args.get("page", 1, type=int)
    page = min(max(page, 1), 10000)
    pagination = query.order_by(Report.created_at.desc()).paginate(page=page, per_page=12, error_out=False)
    return render_template("reports/browse.html", reports=pagination.items, pagination=pagination,
                           categories=CATEGORIES, params=request.args)


@bp.route("/reports/new", methods=["GET", "POST"])
@verified_required
def create():
    if request.method == "POST":
        details, error = form_data()
        if error:
            flash(error, "error")
        else:
            filename = save_image(request.files.get("photo"), "reports")
            report = Report(author_id=current_user.id, photo_filename=filename, **details)
            db.session.add(report)
            db.session.flush()
            db.session.add(StatusHistory(report_id=report.id, actor_id=current_user.id,
                                         old_status=None, new_status="open", note="Report created"))
            db.session.commit()
            flash("Your report has been published.", "success")
            return redirect(url_for("reports.detail", report_id=report.id))
    return render_template("reports/form.html", report=None, categories=CATEGORIES)


@bp.get("/reports/mine")
@verified_required
def mine():
    reports = db.session.query(Report).filter_by(author_id=current_user.id).order_by(Report.created_at.desc()).all()
    return render_template("reports/mine.html", reports=reports)


@bp.get("/reports/<int:report_id>")
def detail(report_id):
    report = db.get_or_404(Report, report_id)
    candidates = db.session.query(Report).filter(
        Report.id != report_id, Report.kind != report.kind, Report.category == report.category,
        Report.status.in_(["open", "claimed"])
    ).order_by(Report.created_at.desc()).limit(250).all()
    matches = find_matches(report, candidates)
    own_claim = None
    if current_user.is_authenticated:
        own_claim = report.claims.filter_by(claimant_id=current_user.id).first()
    history = report.history if current_user.is_authenticated and (
        current_user.id == report.author_id or current_user.is_admin
    ) else []
    return render_template("reports/detail.html", report=report, matches=matches,
                           own_claim=own_claim, history=history)


@bp.route("/reports/<int:report_id>/edit", methods=["GET", "POST"])
@verified_required
def edit(report_id):
    report = db.get_or_404(Report, report_id)
    if report.author_id != current_user.id:
        abort(403)
    if report.status in {"returned", "closed"}:
        abort(400, "Returned or closed reports cannot be edited.")
    if request.method == "POST":
        details, error = form_data(existing=report)
        if error:
            flash(error, "error")
        else:
            new_photo = save_image(request.files.get("photo"), "reports")
            for key, value in details.items():
                setattr(report, key, value)
            if new_photo:
                delete_database_image("reports", report.photo_filename)
                report.photo_filename = new_photo
            report.updated_at = utcnow()
            db.session.commit()
            flash("Report updated.", "success")
            return redirect(url_for("reports.detail", report_id=report.id))
    return render_template("reports/form.html", report=report, categories=CATEGORIES)


@bp.post("/reports/<int:report_id>/status")
@verified_required
def update_status(report_id):
    report = db.get_or_404(Report, report_id)
    if report.author_id != current_user.id:
        abort(403)
    action = request.form.get("action", "")
    if action == "close" and report.status == "open":
        set_report_status(report, "closed", current_user.id, "Closed by report owner")
    elif action == "reopen" and report.status == "closed":
        set_report_status(report, "open", current_user.id, "Reopened by report owner")
    else:
        abort(400, "Unable to change this report's status while claims are active or item is returned.")
    db.session.commit()
    flash("Report status updated.", "success")
    return redirect(url_for("reports.detail", report_id=report.id))


@bp.get("/reports/<int:report_id>/photo")
def public_photo(report_id):
    report = db.get_or_404(Report, report_id)
    if not report.photo_filename:
        abort(404)
    path = open_image("reports", report.photo_filename)
    if path is None:
        abort(404)
    return send_file(path, mimetype="image/webp", max_age=3600)


@bp.post("/reports/<int:report_id>/flag")
@verified_required
def flag(report_id):
    report = db.get_or_404(Report, report_id)
    if report.author_id == current_user.id:
        abort(403)
    existing = db.session.query(ReportFlag).filter_by(report_id=report.id, reporter_id=current_user.id).first()
    if existing:
        flash("You have already flagged this report for review.", "info")
        return redirect(url_for("reports.detail", report_id=report.id))
    reason = clean_text(request.form.get("reason"), 1000, 12)
    if not reason:
        flash("Please provide a reason of 12–1000 characters.", "error")
        return redirect(url_for("reports.detail", report_id=report.id))
    db.session.add(ReportFlag(report_id=report.id, reporter_id=current_user.id, reason=reason))
    db.session.commit()
    flash("Report flagged for administrator review.", "success")
    return redirect(url_for("reports.detail", report_id=report.id))

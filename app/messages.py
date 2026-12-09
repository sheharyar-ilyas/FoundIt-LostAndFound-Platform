from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user
from .extensions import db
from .models import Claim, Message
from .security import clean_text, verified_required
from .services import notify

bp = Blueprint("messages", __name__, url_prefix="/messages")


@bp.route("/claim/<int:claim_id>", methods=["GET", "POST"])
@verified_required
def thread(claim_id):
    claim = db.get_or_404(Claim, claim_id)
    # No administrator/everyone-wide access to conversations: only the finder and claimant.
    participants = {claim.claimant_id, claim.report.author_id}
    if current_user.id not in participants:
        abort(403)
    if request.method == "POST":
        if claim.status == "rejected":
            abort(400, "Messages are disabled for rejected claims.")
        body = clean_text(request.form.get("body"), 1500, 1)
        if not body:
            flash("Enter a message of up to 1500 characters.", "error")
        else:
            db.session.add(Message(claim_id=claim.id, sender_id=current_user.id, body=body))
            recipient = (participants - {current_user.id}).pop()
            notify(recipient, "New private message", f"New message regarding '{claim.report.title}'.",
                   url_for("messages.thread", claim_id=claim.id))
            db.session.commit()
            return redirect(url_for("messages.thread", claim_id=claim.id))
    return render_template("messages/thread.html", claim=claim)

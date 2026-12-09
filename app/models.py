from datetime import datetime, timezone
from flask_login import UserMixin
from sqlalchemy.dialects.mysql import MEDIUMBLOB
from werkzeug.security import generate_password_hash, check_password_hash
from .extensions import db


def utcnow():
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(UserMixin, db.Model):
    __tablename__ = "users"
    id = db.Column(db.Integer, primary_key=True)
    name = db.Column(db.String(90), nullable=False)
    email = db.Column(db.String(254), nullable=False, unique=True, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    is_verified = db.Column(db.Boolean, nullable=False, default=False)
    is_admin = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, default=utcnow, nullable=False)
    reports = db.relationship("Report", back_populates="author", lazy="dynamic")
    claims = db.relationship("Claim", back_populates="claimant", lazy="dynamic", foreign_keys="Claim.claimant_id")

    def set_password(self, password):
        from flask import current_app
        method = current_app.config.get("PASSWORD_HASH_METHOD", "scrypt")
        self.password_hash = generate_password_hash(password, method=method)

    def check_password(self, password):
        return check_password_hash(self.password_hash, password)


class VerificationToken(db.Model):
    __tablename__ = "verification_tokens"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    token_hash = db.Column(db.String(64), nullable=False, unique=True)
    expires_at = db.Column(db.DateTime, nullable=False)
    used_at = db.Column(db.DateTime)
    user = db.relationship("User")


class Report(db.Model):
    __tablename__ = "reports"
    id = db.Column(db.Integer, primary_key=True)
    author_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    kind = db.Column(db.String(8), nullable=False)  # lost / found
    title = db.Column(db.String(120), nullable=False)
    category = db.Column(db.String(40), nullable=False, index=True)
    description = db.Column(db.Text, nullable=False)
    location = db.Column(db.String(140), nullable=False)
    item_date = db.Column(db.Date, nullable=False, index=True)
    photo_filename = db.Column(db.String(100))
    status = db.Column(db.String(12), nullable=False, default="open", index=True)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    updated_at = db.Column(db.DateTime, nullable=False, default=utcnow, onupdate=utcnow)
    author = db.relationship("User", back_populates="reports")
    claims = db.relationship("Claim", back_populates="report", lazy="dynamic")
    history = db.relationship("StatusHistory", back_populates="report", order_by="StatusHistory.created_at")
    __table_args__ = (
        db.CheckConstraint("kind IN ('lost','found')", name="ck_report_kind"),
        db.CheckConstraint("status IN ('open','claimed','returned','closed')", name="ck_report_status"),
    )


class Claim(db.Model):
    __tablename__ = "claims"
    id = db.Column(db.Integer, primary_key=True)
    report_id = db.Column(db.Integer, db.ForeignKey("reports.id"), nullable=False, index=True)
    claimant_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    explanation = db.Column(db.Text, nullable=False)
    evidence_filename = db.Column(db.String(100))
    status = db.Column(db.String(12), nullable=False, default="pending")
    admin_note = db.Column(db.Text)
    reviewed_by_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    reviewed_at = db.Column(db.DateTime)
    report = db.relationship("Report", back_populates="claims")
    claimant = db.relationship("User", foreign_keys=[claimant_id], back_populates="claims")
    reviewed_by = db.relationship("User", foreign_keys=[reviewed_by_id])
    messages = db.relationship("Message", back_populates="claim", order_by="Message.created_at")
    __table_args__ = (
        db.UniqueConstraint("report_id", "claimant_id", name="uq_claim_one_per_user_item"),
        db.CheckConstraint("status IN ('pending','approved','rejected')", name="ck_claim_status"),
    )


class Message(db.Model):
    __tablename__ = "messages"
    id = db.Column(db.Integer, primary_key=True)
    claim_id = db.Column(db.Integer, db.ForeignKey("claims.id"), nullable=False, index=True)
    sender_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    body = db.Column(db.Text, nullable=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    claim = db.relationship("Claim", back_populates="messages")
    sender = db.relationship("User")


class Notification(db.Model):
    __tablename__ = "notifications"
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    title = db.Column(db.String(140), nullable=False)
    body = db.Column(db.String(300), nullable=False)
    link = db.Column(db.String(300))
    is_read = db.Column(db.Boolean, nullable=False, default=False)
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    user = db.relationship("User")


class StatusHistory(db.Model):
    __tablename__ = "status_history"
    id = db.Column(db.Integer, primary_key=True)
    report_id = db.Column(db.Integer, db.ForeignKey("reports.id"), nullable=False, index=True)
    actor_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    old_status = db.Column(db.String(12))
    new_status = db.Column(db.String(12), nullable=False)
    note = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    report = db.relationship("Report", back_populates="history")
    actor = db.relationship("User")


class ReportFlag(db.Model):
    """Optional safety/moderation workflow for suspicious campus reports."""
    __tablename__ = "report_flags"
    id = db.Column(db.Integer, primary_key=True)
    report_id = db.Column(db.Integer, db.ForeignKey("reports.id"), nullable=False, index=True)
    reporter_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=False, index=True)
    reason = db.Column(db.Text, nullable=False)
    status = db.Column(db.String(12), nullable=False, default="pending")
    created_at = db.Column(db.DateTime, nullable=False, default=utcnow)
    resolved_by_id = db.Column(db.Integer, db.ForeignKey("users.id"))
    resolved_at = db.Column(db.DateTime)
    report = db.relationship("Report")
    reporter = db.relationship("User", foreign_keys=[reporter_id])
    resolved_by = db.relationship("User", foreign_keys=[resolved_by_id])
    __table_args__ = (db.UniqueConstraint("report_id", "reporter_id", name="uq_one_flag_per_user_report"),)


class StoredImage(db.Model):
    __tablename__ = "stored_images"
    filename = db.Column(db.String(100), primary_key=True)
    purpose = db.Column(db.String(12), nullable=False)
    content = db.Column(db.LargeBinary().with_variant(MEDIUMBLOB(), "mysql", "mariadb"), nullable=False)

"""
app/models/scout.py
----------------------
What Scout (the AI helper) knows about a student, and what it has prepared.

BragSheet: one per student. Built from an uploaded resume or pasted text:
the experiences Scout pulled out (items), its follow-up questions about
what the files miss, and the student's answers. Contact details (email,
phone, links) are stripped before anything is stored or sent to the AI.
It also caches Scout's last ranked "best fits" so the list doesn't cost an
AI call on every visit.

ApplicationKit: one per student per scholarship. Scout's prep for that
application: why the student fits, a step-by-step checklist, what to
attach, and questions it needs answered. Drafted answers go into the
existing Answer rows, where the student edits them.
"""

from datetime import datetime

from app.extensions import db


class BragSheet(db.Model):
    __tablename__ = "brag_sheets"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    # The uploaded/pasted text with contact details removed.
    source_text = db.Column(db.Text, nullable=False, default="")
    headline = db.Column(db.String(300), nullable=True)
    # [{category, title, detail}]
    items = db.Column(db.JSON, nullable=False, default=list)
    # [{question, why, answer}]
    questions = db.Column(db.JSON, nullable=False, default=list)
    # Cached best fits: [{id, reason}], and when they were picked.
    matches = db.Column(db.JSON, nullable=True)
    matches_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self) -> dict:
        return {
            "headline": self.headline,
            "items": self.items or [],
            "questions": self.questions or [],
            "has_source": bool(self.source_text),
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }


class ApplicationKit(db.Model):
    __tablename__ = "application_kits"

    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(
        db.Integer, db.ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True
    )
    scholarship_id = db.Column(
        db.Integer, db.ForeignKey("scholarships.id", ondelete="CASCADE"), nullable=False, index=True
    )
    # {fit, checklist: [str], attachments: [str], missing: [str], drafted: [key]}
    data = db.Column(db.JSON, nullable=False, default=dict)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        db.UniqueConstraint("user_id", "scholarship_id", name="uq_kit_user_scholarship"),
    )

    def to_dict(self) -> dict:
        return {
            "scholarship_id": self.scholarship_id,
            **(self.data or {}),
            "updated_at": self.updated_at.isoformat() if self.updated_at else None,
        }

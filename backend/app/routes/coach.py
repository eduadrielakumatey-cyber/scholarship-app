"""
app/routes/coach.py
----------------------
AI essay feedback (see app/services/coach.py).

  GET  /api/coach/status    -> {enabled, remaining_today, daily_limit, unlimited,
                                draft_remaining_today, draft_daily_limit, draft_unlimited}
  POST /api/coach/feedback  -> {text, question?, word_limit?, scholarship_id?}
                               => {feedback, remaining_today}
  POST /api/coach/draft     -> {answers, question?, word_limit?, scholarship_id?}
                               => {draft, remaining_today}  (see app/services/draft.py)
"""

from datetime import datetime, timedelta

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.extensions import db
from app.models import CoachUse, Scholarship, User
from app.services.coach import CoachError, get_feedback
from app.services.draft import get_draft

coach_bp = Blueprint("coach", __name__, url_prefix="/api/coach")


# Scout's kinds ("brag", "match", "kit"; see app/routes/scout.py) have no
# limit of their own, only the fair-use cap.
LIMITS = {"feedback": "COACH_DAILY_LIMIT", "draft": "DRAFT_DAILY_LIMIT"}


def _limit(kind="feedback") -> int:
    """The per-24-hours limit; 0 in config = unlimited (the fair-use cap)."""
    configured = current_app.config[LIMITS[kind]] if kind in LIMITS else 0
    return configured or current_app.config.get("AI_FAIR_USE_CAP", 100)


def _unlimited(kind="feedback") -> bool:
    return not (current_app.config[LIMITS[kind]] if kind in LIMITS else 0)


def _remaining(user_id, kind="feedback") -> int:
    limit = _limit(kind)
    since = datetime.utcnow() - timedelta(days=1)
    used = CoachUse.query.filter(
        CoachUse.user_id == user_id, CoachUse.kind == kind, CoachUse.created_at >= since
    ).count()
    return max(0, limit - used)


def _scholarship_name(data):
    if isinstance(data.get("scholarship_id"), int):
        s = db.session.get(Scholarship, data["scholarship_id"])
        return f"{s.title} ({s.organization})" if s else None
    return None


def _word_limit(data):
    limit = data.get("word_limit")
    return limit if isinstance(limit, int) and 10 <= limit <= 5000 else None


def _run_counted(user, kind, call):
    """Count the request before calling, so retries can't exceed the limit;
    a request that never reached the model gives its use back."""
    use = CoachUse(user_id=user.id, kind=kind)
    db.session.add(use)
    db.session.commit()
    try:
        return call(), None
    except CoachError as exc:
        db.session.delete(use)
        db.session.commit()
        return None, (jsonify({"error": str(exc)}), 400)


def _enabled() -> bool:
    return bool(current_app.config.get("ANTHROPIC_API_KEY"))


@coach_bp.get("/status")
@jwt_required()
def status():
    user = User.query.get_or_404(get_jwt_identity())
    return jsonify({
        "enabled": _enabled(),
        "remaining_today": _remaining(user.id) if _enabled() else 0,
        "daily_limit": _limit(),
        "unlimited": _unlimited(),
        "draft_remaining_today": _remaining(user.id, "draft") if _enabled() else 0,
        "draft_daily_limit": _limit("draft"),
        "draft_unlimited": _unlimited("draft"),
    })


@coach_bp.post("/feedback")
@jwt_required()
def feedback():
    user = User.query.get_or_404(get_jwt_identity())
    if not _enabled():
        return jsonify({"error": "AI feedback isn't turned on yet."}), 503
    if _remaining(user.id) <= 0:
        msg = ("You've asked for a lot of feedback today. Take a break and try again tomorrow."
               if _unlimited() else "You've used today's AI feedback. It resets 24 hours after your first request.")
        return jsonify({"error": msg}), 429

    data = request.get_json(silent=True) or {}
    text = str(data.get("text") or "")
    question = str(data.get("question") or "")[:2000] or None
    result, err = _run_counted(user, "feedback", lambda: get_feedback(
        text, question, _word_limit(data), _scholarship_name(data),
        api_key=current_app.config["ANTHROPIC_API_KEY"],
        model=current_app.config["COACH_MODEL"],
    ))
    if err:
        return err
    return jsonify({"feedback": result, "remaining_today": _remaining(user.id)})


@coach_bp.post("/draft")
@jwt_required()
def draft():
    user = User.query.get_or_404(get_jwt_identity())
    if not _enabled():
        return jsonify({"error": "The in-app draft writer isn't turned on yet. Use a free chat button."}), 503
    if _remaining(user.id, "draft") <= 0:
        msg = ("You've written a lot of drafts today. Use a free chat button, or try again tomorrow."
               if _unlimited("draft") else "You've used today's in-app drafts. Use a free chat button, or try again tomorrow.")
        return jsonify({"error": msg}), 429

    data = request.get_json(silent=True) or {}
    question = str(data.get("question") or "")[:2000] or None
    result, err = _run_counted(user, "draft", lambda: get_draft(
        data.get("answers"), question, _word_limit(data), _scholarship_name(data),
        api_key=current_app.config["ANTHROPIC_API_KEY"],
        model=current_app.config["DRAFT_MODEL"],
    ))
    if err:
        return err
    return jsonify({"draft": result, "remaining_today": _remaining(user.id, "draft")})

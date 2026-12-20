"""
app/routes/profile.py
------------------------
Lets a logged-in student fill in / update the data the matching engine
needs: GPA, grade level, state, demographics, interests, major.

  GET  /api/profile    -> current profile
  PUT  /api/profile     -> update one or more profile fields
"""

from datetime import datetime

from flask import current_app, Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity

from app.extensions import db
from app.models import User
from app.utils.validators import is_valid_county, is_valid_grade_level, is_valid_state, normalize_interests

profile_bp = Blueprint("profile", __name__, url_prefix="/api/profile")

# Only these fields can be mass-updated from the request body. Whitelisting
# protects against someone trying to PUT {"id": 999} and hijacking a
# different row, or PUT {"password_hash": "..."} to bypass the auth flow.
#
# full_name is deliberately not here: the matcher never uses it, so we
# don't collect it (data minimization).
MAX_SCHOOLS = 12

ALLOWED_FIELDS = {
    "gpa",
    "grade_level",
    "state",
    "demographics",
    "interests",
    "major",
    "schools",
    "county",
}


@profile_bp.get("")
@jwt_required()
def get_profile():
    user = User.query.get_or_404(get_jwt_identity())
    return jsonify(user.to_dict())


@profile_bp.put("")
@jwt_required()
def update_profile():
    user = User.query.get_or_404(get_jwt_identity())
    data = request.get_json(silent=True) or {}

    if "grade_level" in data and data["grade_level"] is not None and not is_valid_grade_level(data["grade_level"]):
        return jsonify({
            "error": "grade_level must be one of: 12, college_1, college_2, college_3, college_4, college_5plus"
        }), 400

    if "state" in data and data["state"] and not is_valid_state(data["state"]):
        return jsonify({"error": "state must be a valid two-letter US state code"}), 400
    focus = current_app.config.get("FOCUS_STATES") or []
    if focus and "state" in data and data["state"] and data["state"].strip().upper() not in focus:
        return jsonify({"error": f"ScholarMatch is only for students in {', '.join(focus)} right now"}), 400

    # Home county (Maryland): unlocks awards limited to one county's
    # students. null = not answered, so county-only awards stay hidden.
    if "county" in data and data["county"] is not None and not is_valid_county(data["county"]):
        return jsonify({"error": "county must be a Maryland county or Baltimore City"}), 400

    # Colleges the student attends or is considering: null = "not sure yet"
    # (nothing hidden), otherwise a list of names from the school picker.
    # The picker lists every US college, including ones with no awards here
    # yet (picking one just means only any-college awards show), so any
    # reasonable name is accepted.
    if "schools" in data and data["schools"] is not None:
        picked = data["schools"]
        if not isinstance(picked, list) or not all(isinstance(s, str) for s in picked):
            return jsonify({"error": "schools must be a list of college names"}), 400
        picked = [" ".join(s.split()) for s in picked]
        if len(picked) > MAX_SCHOOLS or any(not s or len(s) > 160 for s in picked):
            return jsonify({"error": f"pick up to {MAX_SCHOOLS} colleges"}), 400
        data["schools"] = sorted(set(picked))

    # Demographics are sensitive, so they're only stored with an explicit
    # opt-in. Withdrawing consent erases whatever was saved.
    if "demographics_consent" in data:
        if data["demographics_consent"] is True:
            if user.demographics_consent_at is None:
                user.demographics_consent_at = datetime.utcnow()
        else:
            user.demographics_consent_at = None
            user.demographics = []
    if data.get("demographics") and user.demographics_consent_at is None:
        return jsonify({"error": "please confirm you agree to share demographic information"}), 400

    for field in ALLOWED_FIELDS:
        if field == "demographics" and user.demographics_consent_at is None:
            continue
        if field in data:
            setattr(user, field, data[field])

    # Normalize after the generic assignment above so the whitelisted/typed
    # value always wins over this cleanup, never the other way around.
    if "interests" in data:
        user.interests = normalize_interests(data["interests"])

    if "gpa" in data and data["gpa"] is not None:
        try:
            gpa = float(data["gpa"])
        except (TypeError, ValueError):
            return jsonify({"error": "gpa must be a number"}), 400
        if not (0.0 <= gpa <= 5.0):
            return jsonify({"error": "gpa must be between 0.0 and 5.0"}), 400
        user.gpa = gpa

    if "state" in data and data["state"]:
        user.state = data["state"].strip().upper()[:2]
    # Counties are Maryland's; a student outside Maryland has none.
    if user.state and user.state != "MD":
        user.county = None

    db.session.commit()
    return jsonify(user.to_dict())

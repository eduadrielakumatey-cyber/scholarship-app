"""
app/routes/scout.py
----------------------
Scout's 5-step flow (see app/services/scout.py).

  GET    /api/scout                  -> {enabled, sheet, kits}
  POST   /api/scout/brag             -> multipart file, or {text}: build the brag sheet
  PUT    /api/scout/brag             -> {items?, questions?, add_answers?}: edit it (no AI)
  DELETE /api/scout/brag             -> delete it
  GET    /api/scout/matches          -> best fits with reasons (cached for a day; ?refresh=1
                                        re-picks; ?cached=1 never calls the AI)
  GET    /api/scout/kit/<id>         -> the application kit, or {kit: null}
  POST   /api/scout/kit/<id>         -> build (or rebuild) it; drafts go into empty answers
"""

from datetime import datetime, timedelta

from flask import Blueprint, current_app, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.extensions import db
from app.models import Answer, ApplicationKit, BragSheet, Interaction, Scholarship, User
from app.routes.apply import _mark
from app.routes.coach import _enabled, _remaining, _run_counted, _unlimited
from app.services import scout
from app.services.coach import CoachError
from app.services.matching import get_swipe_deck, score_single
from app.services.questions import with_essay_slot

scout_bp = Blueprint("scout", __name__, url_prefix="/api/scout")

MATCH_TTL = timedelta(hours=24)


def _me():
    return User.query.get_or_404(get_jwt_identity())


def _model():
    cfg = current_app.config
    return cfg.get("SCOUT_MODEL") or cfg["DRAFT_MODEL"]


def _sheet(user):
    return BragSheet.query.filter_by(user_id=user.id).first()


def _guard(user, kind):
    """An error response when AI can't run right now, else None."""
    if not _enabled():
        return jsonify({"error": "Scout's AI isn't turned on yet."}), 503
    if _remaining(user.id, kind) <= 0:
        msg = ("Scout has done a lot for you today. Take a break and try again tomorrow."
               if _unlimited(kind) else "You've used today's Scout requests. Try again tomorrow.")
        return jsonify({"error": msg}), 429
    return None


def _ai(user, kind, call):
    return _run_counted(user, kind, lambda: call(current_app.config["ANTHROPIC_API_KEY"], _model()))


@scout_bp.get("")
@jwt_required()
def overview():
    user = _me()
    sheet = _sheet(user)
    kits = ApplicationKit.query.filter_by(user_id=user.id).order_by(ApplicationKit.updated_at.desc()).all()
    kit_rows = []
    for k in kits:
        s = db.session.get(Scholarship, k.scholarship_id)
        if s:
            kit_rows.append({"scholarship_id": s.id, "title": s.title, "organization": s.organization,
                             "deadline": s.deadline.isoformat() if s.deadline else None,
                             "updated_at": k.updated_at.isoformat() if k.updated_at else None})
    return jsonify({"enabled": _enabled(), "sheet": sheet.to_dict() if sheet else None, "kits": kit_rows})


# --- Step 2: brag sheet ---------------------------------------------------------------

@scout_bp.post("/brag")
@jwt_required()
def build_brag():
    user = _me()
    blocked = _guard(user, "brag")
    if blocked:
        return blocked
    try:
        if "file" in request.files:
            f = request.files["file"]
            raw = scout.extract_text(f.filename, f.read(scout.MAX_UPLOAD_BYTES + 1))
            extra = request.form.get("text") or ""
        else:
            data = request.get_json(silent=True) or {}
            raw, extra = str(data.get("text") or ""), ""
        source = scout.scrub("\n\n".join(t for t in (raw, extra) if t.strip()))
    except CoachError as exc:
        return jsonify({"error": str(exc)}), 400

    result, err = _ai(user, "brag", lambda key, model: scout.build_brag_sheet(source, user, key, model))
    if err:
        return err

    sheet = _sheet(user) or BragSheet(user_id=user.id)
    # Answers the student already gave stay; new questions are added after them.
    kept = [q for q in (sheet.questions or []) if q.get("answer")]
    asked = {q["question"].lower() for q in kept}
    fresh = [q for q in result["questions"] if q["question"].lower() not in asked]
    sheet.source_text = source
    sheet.headline = result["headline"]
    sheet.items = result["items"]
    sheet.questions = kept + fresh
    sheet.matches, sheet.matches_at = None, None
    db.session.add(sheet)
    db.session.commit()
    return jsonify(sheet.to_dict())


@scout_bp.put("/brag")
@jwt_required()
def edit_brag():
    user = _me()
    data = request.get_json(silent=True) or {}
    sheet = _sheet(user) or BragSheet(user_id=user.id, items=[], questions=[])
    try:
        if "items" in data:
            sheet.items = scout.clean_items(data["items"])
        if "questions" in data:
            sheet.questions = scout.clean_questions(data["questions"])
        if "add_answers" in data:
            # Answers to a kit's "Scout needs to know" questions join the sheet,
            # so every later kit can use them too.
            added = scout.clean_questions([{**q, "why": "Asked while preparing an application"}
                                           for q in data["add_answers"] if isinstance(q, dict)])
            by_q = {q["question"].lower(): q for q in sheet.questions or []}
            for q in added:
                if q["answer"]:
                    by_q[q["question"].lower()] = q
            sheet.questions = list(by_q.values())[-scout.MAX_QUESTIONS * 3:]
    except CoachError as exc:
        return jsonify({"error": str(exc)}), 400
    sheet.matches, sheet.matches_at = None, None
    db.session.add(sheet)
    db.session.commit()
    return jsonify(sheet.to_dict())


@scout_bp.delete("/brag")
@jwt_required()
def delete_brag():
    user = _me()
    sheet = _sheet(user)
    if sheet:
        db.session.delete(sheet)
        db.session.commit()
    return "", 204


# --- Step 3: best fits ----------------------------------------------------------------

@scout_bp.get("/matches")
@jwt_required()
def matches():
    user = _me()
    sheet = _sheet(user)
    if not scout.has_content(sheet):
        return jsonify({"error": "Tell Scout about yourself first."}), 400

    cards = get_swipe_deck(user, limit=scout.CANDIDATES)
    by_id = {c["id"]: c for c in cards}
    fresh = sheet.matches is not None and sheet.matches_at and datetime.utcnow() - sheet.matches_at < MATCH_TTL
    if not fresh and request.args.get("cached"):
        return jsonify({"results": None, "picked_at": None, "considered": len(cards)})
    if not fresh or request.args.get("refresh"):
        blocked = _guard(user, "match")
        if blocked:
            return blocked
        picks, err = _ai(user, "match", lambda key, model: scout.rank_matches(sheet, cards, key, model))
        if err:
            return err
        sheet.matches, sheet.matches_at = picks, datetime.utcnow()
        db.session.commit()

    # Picks the student has since saved or passed on drop out of the deck.
    results = [{**by_id[p["id"]], "fit_reason": p["reason"]} for p in sheet.matches or [] if p["id"] in by_id]
    return jsonify({"results": results, "picked_at": sheet.matches_at.isoformat() if sheet.matches_at else None,
                    "considered": len(cards)})


# --- Step 4: application kit ------------------------------------------------------------

def _questions(s):
    return with_essay_slot(s.questions, s.essay_required)


@scout_bp.get("/kit/<int:scholarship_id>")
@jwt_required()
def get_kit(scholarship_id):
    user = _me()
    kit = ApplicationKit.query.filter_by(user_id=user.id, scholarship_id=scholarship_id).first()
    return jsonify({"kit": kit.to_dict() if kit else None})


@scout_bp.post("/kit/<int:scholarship_id>")
@jwt_required()
def build_kit(scholarship_id):
    user = _me()
    s = Scholarship.query.get_or_404(scholarship_id)
    sheet = _sheet(user)
    if not scout.has_content(sheet):
        return jsonify({"error": "Tell Scout about yourself first, so the kit is about you."}), 400
    blocked = _guard(user, "kit")
    if blocked:
        return blocked

    questions = _questions(s)
    result, err = _ai(user, "kit", lambda key, model: scout.build_kit(sheet, s, questions, key, model))
    if err:
        return err

    # Drafts fill only empty answers: never overwrite what the student wrote.
    existing = {a.question_key: a for a in Answer.query.filter_by(user_id=user.id, scholarship_id=s.id)}
    drafted = []
    for key, text in result.pop("answers").items():
        row = existing.get(key)
        if row and row.body.strip():
            continue
        if row is None:
            row = Answer(user_id=user.id, scholarship_id=s.id, question_key=key)
            db.session.add(row)
        row.body = text
        drafted.append(key)

    kit = ApplicationKit.query.filter_by(user_id=user.id, scholarship_id=s.id).first()
    if kit is None:
        kit = ApplicationKit(user_id=user.id, scholarship_id=s.id)
        db.session.add(kit)
    eligible = score_single(user, s).get("eligible")
    # Remember every answer Scout drafted, so the page can label them.
    drafted = sorted(set(drafted) | set((kit.data or {}).get("drafted") or []))
    kit.data = {**result, "drafted": drafted, "eligible": eligible}
    kit.updated_at = datetime.utcnow()
    # Puts it on the Saved list as In Progress, unless it's already further along.
    interaction = Interaction.query.filter_by(user_id=user.id, scholarship_id=s.id).first()
    if interaction is None or interaction.action != "save" or (interaction.app_status or "saved") in ("saved", "planning"):
        _mark(user, s.id, "in_progress")
    db.session.commit()
    return jsonify({"kit": kit.to_dict()})

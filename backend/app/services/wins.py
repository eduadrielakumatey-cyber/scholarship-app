"""
app/services/wins.py
--------------------
Student-reported wins. A win counts toward the public total only when the
student marked the application "won" AND typed the amount they received.
Listed award amounts are never used as a stand-in, so the total is exactly
"what students told us they won" and nothing more.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation

from sqlalchemy import func

from app.extensions import db

MAX_WIN = Decimal("500000")


class WinAmountError(ValueError):
    pass


def parse_won_amount(raw) -> Decimal | None:
    """None/blank -> None (amount not given). Otherwise a positive dollar
    amount up to MAX_WIN, rounded to cents. Accepts "1,500" or "$1500"."""
    if raw is None:
        return None
    if isinstance(raw, bool):
        raise WinAmountError("Enter the amount as a number.")
    text = str(raw).strip().replace(",", "").lstrip("$").strip()
    if not text:
        return None
    try:
        value = Decimal(text)
    except InvalidOperation:
        raise WinAmountError("Enter the amount as a number, like 1000.")
    if not value.is_finite() or value <= 0:
        raise WinAmountError("The amount has to be more than $0.")
    if value > MAX_WIN:
        raise WinAmountError("That's more than we can record for one award. Double-check the amount.")
    return value.quantize(Decimal("0.01"))


def reported_totals() -> dict:
    from app.models import Interaction

    wins, students, total = (
        db.session.query(
            func.count(Interaction.id),
            func.count(func.distinct(Interaction.user_id)),
            func.coalesce(func.sum(Interaction.won_amount), 0),
        )
        .filter(Interaction.app_status == "won", Interaction.won_amount.isnot(None))
        .one()
    )
    return {"wins": int(wins), "students": int(students), "total_reported": float(total)}

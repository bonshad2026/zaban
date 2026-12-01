# Plan tokens and dates during a lesson (docs/partner/conversation-partner.md, section 13.7).
from datetime import datetime

from sqlalchemy.orm import Session as DBSession

from backend.database.models import Guardian
from backend.services.billing.payments import extra_tokens_left, plan_tokens_left
from backend.services.partner.partner_settings import partner_value


def tokens_left(owner: Guardian) -> int:
    # Everything the adult can still spend: the plan's own tokens, then the tokens bought separately.
    return plan_tokens_left(owner) + extra_tokens_left(owner)


def reserve_reached(db: DBSession, owner: Guardian | None) -> bool:
    # The reserve is kept for the end-of-lesson routine. When the rest of the plan reaches it, the lesson closes.
    if owner is None:
        return False
    return tokens_left(owner) <= int(partner_value(db, "partner_token_reserve"))


def remaining_percent(owner: Guardian) -> int:
    # The tokens of this period plus the bought tokens that are still there, against everything bought.
    total = (owner.plan_token_allowance or 0) + (owner.extra_tokens_remaining or 0) + (owner.extra_tokens_used or 0)
    if total <= 0:
        return 100
    return max(0, round(tokens_left(owner) * 100 / total))


def warnings(db: DBSession, owner: Guardian | None, now: datetime) -> list[dict]:
    # Shown to the learner: a token warning when the tokens left reach a threshold set by the administrator,
    # and a warning close to the plan's end date.
    if owner is None:
        return []
    out = []
    if (owner.plan_token_allowance or 0) + (owner.extra_tokens_remaining or 0) > 0:
        left = remaining_percent(owner)
        thresholds = [int(p) for p in partner_value(db, "partner_token_warn_remaining").split(",") if p.strip()]
        reached = [p for p in thresholds if left <= p]
        if reached:
            out.append({"kind": "tokens", "remaining_percent": left, "threshold": min(reached)})
    if owner.plan_expires_at is not None:
        remaining = (owner.plan_expires_at - now).total_seconds()
        if 0 < remaining <= int(partner_value(db, "partner_expiry_warn_days")) * 86400:
            out.append({"kind": "expiry", "days_left": int(remaining // 86400)})
    return out


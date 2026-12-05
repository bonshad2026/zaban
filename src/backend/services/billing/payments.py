import math
from datetime import datetime, timedelta
from typing import Protocol

import httpx
from fastapi import HTTPException
from sqlalchemy.orm import Session as DBSession

from backend.config import settings
from backend.database.models import BillingPlan, Guardian, Payment, PlanReservation, utcnow


class PaymentGateway(Protocol):
    name: str

    def start(self, payment: Payment) -> str:
        """Create the payment at the gateway and return the address the buyer is sent to."""
        ...


class FakeGateway:
    # Development only. The buyer sees a local page with "pay" and "fail" buttons instead of a bank page.
    name = "fake"

    def start(self, payment: Payment) -> str:
        return f"/dev/pay/{payment.id}"


ZARINPAL_REQUEST_URL = "https://payment.zarinpal.com/pg/v4/payment/request.json"
ZARINPAL_VERIFY_URL = "https://payment.zarinpal.com/pg/v4/payment/verify.json"
ZARINPAL_PAY_URL = "https://payment.zarinpal.com/pg/StartPay/{authority}"


class ZarinPalGateway:
    # ZarinPal v4 REST API. The merchant ID comes from the environment; the server asks ZarinPal to verify every payment.
    name = "zarinpal"

    def __init__(self, merchant_id: str | None, callback_url: str) -> None:
        self.merchant_id = merchant_id
        self.callback_url = callback_url

    def start(self, payment: Payment) -> str:
        if not self.merchant_id:
            raise HTTPException(status_code=503, detail="The payment gateway is not ready yet")
        response = httpx.post(
            ZARINPAL_REQUEST_URL,
            json={
                "merchant_id": self.merchant_id,
                "amount": payment.amount_toman * 10,  # ZarinPal takes rials; prices are stored in toman
                "callback_url": f"{self.callback_url}?payment_id={payment.id}",
                "description": "zaban subscription",
            },
            timeout=15,
        )
        data = (response.json() or {}).get("data") or {}
        if response.status_code != 200 or data.get("code") != 100:
            raise HTTPException(status_code=502, detail="The payment gateway did not accept the request")
        payment.gateway_ref = data["authority"]
        return ZARINPAL_PAY_URL.format(authority=data["authority"])

    def verify(self, payment: Payment, authority: str) -> bool:
        # Only ZarinPal can say a payment succeeded. The return address alone is never trusted.
        if not self.merchant_id:
            return False
        response = httpx.post(
            ZARINPAL_VERIFY_URL,
            json={"merchant_id": self.merchant_id, "amount": payment.amount_toman * 10, "authority": authority},
            timeout=15,
        )
        data = (response.json() or {}).get("data") or {}
        return response.status_code == 200 and data.get("code") in (100, 101)


def get_gateway(provider: str, merchant_id: str | None = None) -> PaymentGateway:
    # The provider and the merchant ID are set in the admin panel. The site address comes from BASE_URL.
    if provider == "zarinpal":
        # The address comes from BASE_URL in the environment, so the return link always matches the site's path.
        site = settings.public_base_url
        return ZarinPalGateway(merchant_id or None, f"{site}/v1/web/billing/zarinpal/callback")
    if settings.environment == "production":
        raise HTTPException(status_code=503, detail="The payment gateway is not ready yet")
    return FakeGateway()


def mark_failed(db: DBSession, payment: Payment, reason: str) -> None:
    # The buyer sees the reason in the payments list. The plan does not change.
    if payment.status in ("pending", "paid"):
        payment.status = "failed"
        payment.failure_reason = reason
        db.commit()


def mark_paid(db: DBSession, payment: Payment) -> None:
    # The buyer says they paid. The plan waits for an administrator to confirm it, so nothing is extended yet.
    if payment.status == "pending":
        payment.status = "paid"
        db.commit()


# The plan of a person, the token packages they bought, and the plan they booked for the next period.
# Rules, in the order the administrator asked for them:
#   - A plan runs for its own number of days (30 by default), counted from the moment it starts.
#   - The plan's own tokens are used first. When they run out, the tokens bought separately are used.
#     Those bought tokens do not expire, so they are still there at the next period.
#   - Nothing carries over from one plan period to the next. The period's leftover tokens are lost at its end.
#   - A plan bought while a period is running waits; it starts the moment the running period ends.


def period_is_open(guardian: Guardian | None) -> bool:
    # The paid period is running while its end date has not passed. Tokens do not end the period.
    return guardian is not None and guardian.plan_expires_at is not None and guardian.plan_expires_at > utcnow()


def plan_tokens_left(guardian: Guardian | None) -> int:
    if guardian is None:
        return 0
    return max(0, (guardian.plan_token_allowance or 0) - (guardian.plan_tokens_used or 0))


def extra_tokens_left(guardian: Guardian | None) -> int:
    if guardian is None:
        return 0
    return max(0, guardian.extra_tokens_remaining or 0)


def tokens_left(guardian: Guardian | None) -> int:
    return plan_tokens_left(guardian) + extra_tokens_left(guardian)


def has_active_plan(guardian: Guardian | None) -> bool:
    # The person can use the service while the paid period is running and there is any token left to spend.
    return period_is_open(guardian) and tokens_left(guardian) > 0


def plan_days_left(guardian: Guardian | None) -> int:
    # Whole days the paid period still has; zero once the period has ended.
    if not period_is_open(guardian):
        return 0
    return max(0, math.ceil((guardian.plan_expires_at - utcnow()).total_seconds() / 86400))


def last_confirmed_payment(db: DBSession, guardian: Guardian | None) -> Payment | None:
    if guardian is None:
        return None
    return (
        db.query(Payment)
        .filter(Payment.guardian_id == guardian.id, Payment.status == "confirmed")
        .order_by(Payment.confirmed_at.desc())
        .first()
    )


def plan_of_payment(db: DBSession, payment: Payment | None) -> BillingPlan | None:
    # The plan behind a payment. A token package is not a plan.
    plan = db.get(BillingPlan, payment.plan_id) if payment else None
    return plan if plan is not None and plan.kind == "plan" else None


def start_plan(guardian: Guardian, plan: BillingPlan, start: datetime) -> None:
    # A period keeps its own allowance. The previous period is forgotten, so its leftover tokens are gone.
    guardian.plan_started_at = start
    guardian.plan_expires_at = start + timedelta(days=plan.days)
    guardian.plan_token_allowance = plan.token_allowance
    guardian.plan_tokens_used = 0


def activate_due_reservations(db: DBSession, guardian: Guardian | None) -> None:
    # A booked plan starts when the running period ends, never earlier. Periods run back to back, so an
    # adult who booked several months in advance gets them in order without losing the days in between.
    if guardian is None:
        return
    changed = False
    while not period_is_open(guardian):
        reservation = (
            db.query(PlanReservation)
            .filter(PlanReservation.guardian_id == guardian.id, PlanReservation.status == "queued")
            .order_by(PlanReservation.created_at)
            .first()
        )
        if reservation is None:
            break
        plan = db.get(BillingPlan, reservation.plan_id)
        if plan is None or plan.kind != "plan":
            reservation.status = "cancelled"
            changed = True
            continue
        # The next period starts the moment the previous one ended, or now when there was no period.
        start = guardian.plan_expires_at or utcnow()
        start_plan(guardian, plan, start)
        reservation.status = "activated"
        reservation.activated_at = utcnow()
        changed = True
    if changed:
        db.commit()


def queued_plan_count(db: DBSession, guardian: Guardian | None) -> int:
    if guardian is None:
        return 0
    return db.query(PlanReservation).filter(PlanReservation.guardian_id == guardian.id, PlanReservation.status == "queued").count()


def confirm_payment(db: DBSession, payment: Payment, ok: bool) -> None:
    # Only the server decides this. A confirmed plan payment opens a period, or books the next one.
    if payment.status not in ("pending", "paid"):
        return
    if not ok:
        payment.status = "failed"
        db.commit()
        return

    plan = db.get(BillingPlan, payment.plan_id)
    guardian = db.get(Guardian, payment.guardian_id)
    now = utcnow()
    if plan is not None and plan.kind == "topup":
        # A bought token package only adds tokens. It never touches the period and never expires.
        guardian.extra_tokens_remaining = (guardian.extra_tokens_remaining or 0) + plan.token_allowance
    elif period_is_open(guardian):
        # The running period keeps its days and its tokens; the paid plan waits for its end.
        db.add(
            PlanReservation(
                guardian_id=guardian.id,
                plan_id=payment.plan_id,
                payment_id=payment.id,
                status="queued",
                created_at=now,
            )
        )
    else:
        start_plan(guardian, plan, now)
    payment.status = "confirmed"
    payment.confirmed_at = now
    db.commit()


def charge_plan_tokens(db: DBSession, guardian: Guardian, tokens: int) -> None:
    # Every lesson reply is charged to the adult who pays for the learner. The plan's own tokens go first;
    # only what is left over is taken from the tokens they bought separately.
    tokens = max(0, int(tokens))
    from_plan = min(plan_tokens_left(guardian), tokens)
    guardian.plan_tokens_used = (guardian.plan_tokens_used or 0) + from_plan
    rest = tokens - from_plan
    if rest:
        guardian.extra_tokens_used = (guardian.extra_tokens_used or 0) + rest
        guardian.extra_tokens_remaining = max(0, (guardian.extra_tokens_remaining or 0) - rest)
    db.commit()


def require_plan(guardian: Guardian | None) -> None:
    # Adults without a running period cannot use the service. They must choose and pay for a plan first.
    if not period_is_open(guardian):
        raise HTTPException(status_code=402, detail="Choose a plan first to use the service")
    if tokens_left(guardian) <= 0:
        raise HTTPException(status_code=402, detail="Your tokens are used up. Buy more tokens to continue")


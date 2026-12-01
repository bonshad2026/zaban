import math

from fastapi import APIRouter, Cookie, Depends, HTTPException, Response
from fastapi.responses import RedirectResponse
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session as DBSession

from backend.config import settings
from backend.database.connection import get_db
from backend.database.models import BillingPlan, Payment, PlanReservation, utcnow
from backend.services.billing.payments import (
    activate_due_reservations,
    confirm_payment,
    extra_tokens_left,
    get_gateway,
    has_active_plan,
    mark_failed,
    mark_paid,
    period_is_open,
    plan_tokens_left,
    queued_plan_count,
    tokens_left,
)
from backend.base import with_base
from backend.services.settings.settings_store import DEFAULT_PAYMENT_PROVIDER, PAYMENT_PROVIDER_KEY, ZARINPAL_MERCHANT_KEY, get_setting
from backend.routes.accounts.web import _guardian_from_cookie

# Plans, checkout and payment status for adult accounts. The browser never decides that a payment succeeded.
router = APIRouter(prefix="/web/billing")


class CheckoutCreate(BaseModel):
    plan_id: str = Field(min_length=1, max_length=32)


class FakeConfirm(BaseModel):
    payment_id: str = Field(min_length=1, max_length=32)
    ok: bool


def _plan_out(plan: BillingPlan) -> dict:
    return {
        "id": plan.id,
        "kind": plan.kind,
        "name": plan.name,
        "description": plan.description,
        "price_toman": plan.price_toman,
        "days": plan.days,
        "token_allowance": plan.token_allowance,
    }


def _payment_out(payment: Payment, plan: BillingPlan | None) -> dict:
    return {
        "id": payment.id,
        "kind": plan.kind if plan else "plan",
        "plan_name": plan.name if plan else "",
        "amount_toman": payment.amount_toman,
        "status": payment.status,
        "created_at": payment.created_at.isoformat(),
        "confirmed_at": payment.confirmed_at.isoformat() if payment.confirmed_at else None,
        "failure_reason": payment.failure_reason or "",
    }


@router.get("/plans")
def list_plans(db: DBSession = Depends(get_db)) -> list[dict]:
    # Only monthly plans. Token packages have their own list, and the two never mix.
    plans = (
        db.query(BillingPlan)
        .filter(BillingPlan.active.is_(True), BillingPlan.kind == "plan")
        .order_by(BillingPlan.price_toman)
        .all()
    )
    return [_plan_out(p) for p in plans]


@router.get("/packages")
def list_packages(db: DBSession = Depends(get_db)) -> list[dict]:
    # Token packages the adult can buy on top of a plan. They never expire.
    packages = (
        db.query(BillingPlan)
        .filter(BillingPlan.active.is_(True), BillingPlan.kind == "topup")
        .order_by(BillingPlan.token_allowance)
        .all()
    )
    return [_plan_out(p) for p in packages]


@router.get("/plan")
def current_plan(zaban_student: str | None = Cookie(default=None), db: DBSession = Depends(get_db)) -> dict:
    # The plan the adult is on: its name (from the last confirmed payment), when the paid period began, and when it ends.
    guardian = _guardian_from_cookie(db, zaban_student)
    # A plan that was paid for while another one was running starts here, the moment its turn comes.
    activate_due_reservations(db, guardian)
    last = (
        db.query(Payment)
        .filter(Payment.guardian_id == guardian.id, Payment.status == "confirmed")
        .order_by(Payment.confirmed_at.desc())
        .first()
    )
    plan = db.get(BillingPlan, last.plan_id) if last else None
    if plan is not None and plan.kind != "plan":
        plan = None
    active = has_active_plan(guardian)
    expires = guardian.plan_expires_at
    days_left = max(0, math.ceil((expires - utcnow()).total_seconds() / 86400)) if active else 0
    started = guardian.plan_started_at or (last.confirmed_at if last else None)
    allowance = guardian.plan_token_allowance or 0
    used = guardian.plan_tokens_used or 0
    extra_remaining = extra_tokens_left(guardian)
    extra_used = guardian.extra_tokens_used or 0
    reserved = queued_plan_count(db, guardian)
    return {
        "has_active_plan": active,
        # A period can be running while every token is spent; the page needs both facts separately.
        "period_open": period_is_open(guardian),
        "plan_name": plan.name if plan else None,
        "plan_name_en": (plan.name_en or plan.name) if plan else None,
        "plan_started_at": started.isoformat() if started else None,
        "plan_expires_at": expires.isoformat() if expires else None,
        "days_left": days_left,
        "token_allowance": allowance,
        "tokens_used": used,
        "tokens_percent": min(100, round(used * 100 / allowance)) if allowance else 0,
        "plan_tokens_left": plan_tokens_left(guardian),
        "extra_tokens_remaining": extra_remaining,
        "extra_tokens_used": extra_used,
        "extra_tokens_total": extra_remaining + extra_used,
        "tokens_left": tokens_left(guardian),
        "reserved_plans": reserved,
    }


@router.get("/payments")
def my_payments(zaban_student: str | None = Cookie(default=None), db: DBSession = Depends(get_db)) -> list[dict]:
    # Every payment the adult has made, newest first.
    guardian = _guardian_from_cookie(db, zaban_student)
    rows = db.query(Payment).filter(Payment.guardian_id == guardian.id).order_by(Payment.created_at.desc()).all()
    return [_payment_out(p, db.get(BillingPlan, p.plan_id)) for p in rows]


@router.get("/status")
def billing_status(zaban_student: str | None = Cookie(default=None), db: DBSession = Depends(get_db)) -> dict:
    guardian = _guardian_from_cookie(db, zaban_student)
    payments = (
        db.query(Payment)
        .filter(Payment.guardian_id == guardian.id)
        .order_by(Payment.created_at.desc())
        .limit(10)
        .all()
    )
    return {
        "has_active_plan": has_active_plan(guardian),
        "plan_expires_at": guardian.plan_expires_at.isoformat() if guardian.plan_expires_at else None,
        "payments": [_payment_out(p, db.get(BillingPlan, p.plan_id)) for p in payments],
    }


@router.post("/checkout", status_code=201)
def checkout(
    body: CheckoutCreate,
    zaban_student: str | None = Cookie(default=None),
    db: DBSession = Depends(get_db),
) -> dict:
    guardian = _guardian_from_cookie(db, zaban_student)
    plan = db.get(BillingPlan, body.plan_id)
    if plan is None or not plan.active or plan.kind != "plan":
        raise HTTPException(status_code=404, detail="This plan is not available")

    gateway = get_gateway(
        get_setting(db, PAYMENT_PROVIDER_KEY, DEFAULT_PAYMENT_PROVIDER),
        get_setting(db, ZARINPAL_MERCHANT_KEY),
    )
    # A plan bought while a period is still running is not refused: it waits for the period to end.
    # Nothing is taken from the running period, and its days and tokens are not lost.
    payment = Payment(
        guardian_id=guardian.id,
        plan_id=plan.id,
        amount_toman=plan.price_toman,
        gateway=gateway.name,
        created_at=utcnow(),
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)
    try:
        redirect = gateway.start(payment)
    except HTTPException:
        mark_failed(db, payment, "درگاه پرداخت در دسترس نیست. دوباره تلاش کنید.")
        raise
    db.commit()
    return {"payment_id": payment.id, "redirect": with_base(redirect), "reserved": period_is_open(guardian)}


class TopUpCreate(BaseModel):
    package_id: str = Field(min_length=1, max_length=32)


@router.post("/topup/checkout", status_code=201)
def topup_checkout(
    body: TopUpCreate,
    zaban_student: str | None = Cookie(default=None),
    db: DBSession = Depends(get_db),
) -> dict:
    # Buying tokens separately. The package never expires and is only used after the plan's own tokens.
    guardian = _guardian_from_cookie(db, zaban_student)
    package = db.get(BillingPlan, body.package_id)
    if package is None or not package.active or package.kind != "topup":
        raise HTTPException(status_code=404, detail="This token package is not available")
    gateway = get_gateway(
        get_setting(db, PAYMENT_PROVIDER_KEY, DEFAULT_PAYMENT_PROVIDER),
        get_setting(db, ZARINPAL_MERCHANT_KEY),
    )
    payment = Payment(
        guardian_id=guardian.id,
        plan_id=package.id,
        amount_toman=package.price_toman,
        gateway=gateway.name,
        created_at=utcnow(),
    )
    db.add(payment)
    db.commit()
    db.refresh(payment)
    try:
        redirect = gateway.start(payment)
    except HTTPException:
        mark_failed(db, payment, "درگاه پرداخت در دسترس نیست. دوباره تلاش کنید.")
        raise
    db.commit()
    return {"payment_id": payment.id, "redirect": with_base(redirect)}


@router.get("/usage")
def my_usage(zaban_student: str | None = Cookie(default=None), db: DBSession = Depends(get_db)) -> dict:
    # The adult's own token report: what the current period gave, what was spent, and what is left of the
    # tokens bought separately. Every adult sees only their own numbers.
    guardian = _guardian_from_cookie(db, zaban_student)
    activate_due_reservations(db, guardian)
    allowance = guardian.plan_token_allowance or 0
    plan_used = guardian.plan_tokens_used or 0
    extra_remaining = extra_tokens_left(guardian)
    extra_used = guardian.extra_tokens_used or 0
    reserved = (
        db.query(PlanReservation)
        .filter(PlanReservation.guardian_id == guardian.id, PlanReservation.status == "queued")
        .order_by(PlanReservation.created_at)
        .all()
    )
    history = []
    for p in (
        db.query(Payment)
        .filter(Payment.guardian_id == guardian.id, Payment.status == "confirmed")
        .order_by(Payment.confirmed_at.desc())
        .limit(50)
        .all()
    ):
        plan = db.get(BillingPlan, p.plan_id)
        history.append(
            {
                "id": p.id,
                "kind": plan.kind if plan else "plan",
                "name": plan.name if plan else "",
                "name_en": (plan.name_en or plan.name) if plan else None,
                "tokens": plan.token_allowance if plan else 0,
                "days": plan.days if plan else 0,
                "amount_toman": p.amount_toman,
                "confirmed_at": p.confirmed_at.isoformat() if p.confirmed_at else None,
            }
        )
    return {
        "plan": {
            "allowance": allowance,
            "used": plan_used,
            "left": plan_tokens_left(guardian),
            "started_at": guardian.plan_started_at.isoformat() if guardian.plan_started_at else None,
            "expires_at": guardian.plan_expires_at.isoformat() if guardian.plan_expires_at else None,
        },
        "extra": {"remaining": extra_remaining, "used": extra_used, "total": extra_remaining + extra_used},
        "reserved_plans": [
            {
                "id": r.id,
                "plan_name": (db.get(BillingPlan, r.plan_id).name if db.get(BillingPlan, r.plan_id) else ""),
                "created_at": r.created_at.isoformat(),
            }
            for r in reserved
        ],
        "history": history,
    }


@router.get("/zarinpal/callback")
def zarinpal_callback(
    payment_id: str,
    Authority: str = "",
    Status: str = "",
    db: DBSession = Depends(get_db),
) -> Response:
    # The buyer comes back here from ZarinPal. The payment is marked paid only after ZarinPal verifies it.
    payment = db.get(Payment, payment_id)
    if payment is None or payment.gateway != "zarinpal" or payment.gateway_ref != Authority:
        return RedirectResponse(url=with_base("/plan?payment=failed"), status_code=303)
    if Status != "OK":
        mark_failed(db, payment, "پرداخت در درگاه لغو شد یا انجام نشد.")
        return RedirectResponse(url=with_base("/plan?payment=failed"), status_code=303)
    merchant = get_setting(db, ZARINPAL_MERCHANT_KEY)
    if get_gateway("zarinpal", merchant).verify(payment, Authority):
        # The gateway confirmed the money, so the plan starts now.
        confirm_payment(db, payment, True)
        return RedirectResponse(url=with_base("/plan?payment=paid"), status_code=303)
    mark_failed(db, payment, "تأیید پرداخت از سوی درگاه انجام نشد.")
    return RedirectResponse(url=with_base("/plan?payment=failed"), status_code=303)


@router.post("/fake/confirm")
def fake_confirm(
    body: FakeConfirm,
    zaban_student: str | None = Cookie(default=None),
    db: DBSession = Depends(get_db),
) -> dict:
    # Development only. It stands in for the gateway's callback, so the flow can be tested without a merchant account.
    if settings.environment == "production":
        raise HTTPException(status_code=404, detail="Not found")
    guardian = _guardian_from_cookie(db, zaban_student)
    payment = db.get(Payment, body.payment_id)
    if payment is None or payment.guardian_id != guardian.id or payment.gateway != "fake":
        raise HTTPException(status_code=404, detail="Payment not found")
    if body.ok:
        confirm_payment(db, payment, True)
    else:
        mark_failed(db, payment, "پرداخت آزمایشی ناموفق بود.")
    return {"status": payment.status}


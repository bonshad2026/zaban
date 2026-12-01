from datetime import timedelta

from fastapi.testclient import TestClient

from backend.database.connection import SessionLocal
from backend.main import app
from backend.database.models import BillingPlan, Guardian, OtpCode, Payment, PlanReservation, Tenant, utcnow
from backend.services.billing.payments import charge_plan_tokens, confirm_payment
from backend.services.integrations.sms import dev_outbox


def _adult(phone: str) -> TestClient:
    adult = TestClient(app)
    adult.post("/v1/web/user/otp/request", json={"phone": phone, "purpose": "signup"})
    code = [c for n, c in dev_outbox() if n == phone][-1]
    created = adult.post(
        "/v1/web/user/signup",
        json={"phone": phone, "code": code, "full_name": "Plan Adult", "password": "plan-pass-1"},
    )
    assert created.status_code == 201, created.text
    # The code is spent. Its rows are removed so this file does not use up the per-address limit other tests rely on.
    with SessionLocal() as db:
        db.query(OtpCode).filter(OtpCode.phone == phone).delete(synchronize_session=False)
        db.commit()
    return adult


def _confirm(payment_id: str) -> None:
    # Stands in for the gateway's callback: only a confirmed payment changes the plan.
    with SessionLocal() as db:
        confirm_payment(db, db.get(Payment, payment_id), True)


def _package(tokens: int = 500_000, price: int = 200_000) -> str:
    # Token packages are added by the administrator, so the test adds one the same way.
    with SessionLocal() as db:
        package = BillingPlan(
            kind="topup",
            name="بسته‌ی توکن آزمون",
            description="test",
            price_toman=price,
            days=0,
            token_allowance=tokens,
        )
        db.add(package)
        db.commit()
        return package.id


def test_plan_is_empty_before_a_payment_and_shows_the_plan_after_one(client):
    adult = _adult("09121230301")
    before = adult.get("/v1/web/billing/plan").json()
    assert before["has_active_plan"] is False
    assert before["plan_name"] is None and before["plan_expires_at"] is None and before["days_left"] == 0

    plan = adult.get("/v1/web/billing/plans").json()[0]
    paid = adult.post("/v1/web/billing/checkout", json={"plan_id": plan["id"]}).json()
    _confirm(paid["payment_id"])

    after = adult.get("/v1/web/billing/plan").json()
    assert after["has_active_plan"] is True
    assert after["plan_name"] == plan["name"]
    assert after["plan_started_at"] is not None and after["plan_expires_at"] is not None
    assert after["days_left"] == plan["days"]
    assert after["period_open"] is True and after["reserved_plans"] == 0


def test_gender_offers_only_female_and_male(client):
    adult = _adult("09121230302")
    assert adult.put("/v1/web/user/profile", json={"gender": "female"}).status_code == 200
    assert adult.put("/v1/web/user/profile", json={"gender": "male"}).status_code == 200
    assert adult.put("/v1/web/user/profile", json={"gender": "other"}).status_code == 422


def test_payments_list_shows_every_payment_newest_first(client):
    adult = _adult("09121230303")
    plan = adult.get("/v1/web/billing/plans").json()[0]
    assert adult.get("/v1/web/billing/payments").json() == []

    first = adult.post("/v1/web/billing/checkout", json={"plan_id": plan["id"]}).json()
    second = adult.post("/v1/web/billing/checkout", json={"plan_id": plan["id"]}).json()
    rows = adult.get("/v1/web/billing/payments").json()
    assert [r["id"] for r in rows] == [second["payment_id"], first["payment_id"]]
    assert rows[0]["plan_name"] == plan["name"] and rows[0]["status"] == "pending"
    assert rows[0]["amount_toman"] == plan["price_toman"]
    assert rows[0]["kind"] == "plan"


def test_a_plan_bought_while_one_is_running_is_booked_for_the_next_period(client):
    adult = _adult("09121230304")
    plan = adult.get("/v1/web/billing/plans").json()[0]
    paid = adult.post("/v1/web/billing/checkout", json={"plan_id": plan["id"]}).json()
    _confirm(paid["payment_id"])
    running = adult.get("/v1/web/billing/plan").json()

    # A plan bought while the running one still has days is not refused and is not started: it waits its turn.
    again = adult.post("/v1/web/billing/checkout", json={"plan_id": plan["id"]})
    assert again.status_code == 201, again.text
    assert again.json()["reserved"] is True
    _confirm(again.json()["payment_id"])

    after = adult.get("/v1/web/billing/plan").json()
    assert after["reserved_plans"] == 1
    # The running period keeps its own end date, so no day is lost by buying early.
    assert after["plan_expires_at"] == running["plan_expires_at"]
    assert after["plan_tokens_left"] == running["plan_tokens_left"]


def test_a_booked_plan_starts_the_moment_the_running_period_ends(client):
    adult = _adult("09121230305")
    plan = adult.get("/v1/web/billing/plans").json()[0]
    first = adult.post("/v1/web/billing/checkout", json={"plan_id": plan["id"]}).json()
    _confirm(first["payment_id"])
    second = adult.post("/v1/web/billing/checkout", json={"plan_id": plan["id"]}).json()
    _confirm(second["payment_id"])
    running = adult.get("/v1/web/billing/plan").json()

    # The first period runs out on its date, with tokens still left over. Nothing carries into the next period.
    ended = utcnow() - timedelta(minutes=1)
    with SessionLocal() as db:
        guardian = db.query(Guardian).filter(Guardian.phone == "09121230305").one()
        guardian.plan_tokens_used = 100
        guardian.plan_expires_at = ended
        db.commit()

    after = adult.get("/v1/web/billing/plan").json()
    assert after["has_active_plan"] is True
    assert after["reserved_plans"] == 0
    assert after["plan_tokens_left"] == plan["token_allowance"]
    # The new period starts the moment the old one ended, so the adult loses no days by paying in advance.
    assert after["plan_started_at"].startswith(ended.isoformat()[:19])
    # A full period of its own, counted from the moment the old one ended.
    assert after["plan_expires_at"].startswith((ended + timedelta(days=plan["days"])).isoformat()[:19])
    assert running["plan_expires_at"] != after["plan_expires_at"]

    with SessionLocal() as db:
        guardian = db.query(Guardian).filter(Guardian.phone == "09121230305").one()
        queued = db.query(PlanReservation).filter(PlanReservation.guardian_id == guardian.id, PlanReservation.status == "queued").all()
        activated = db.query(PlanReservation).filter(PlanReservation.guardian_id == guardian.id, PlanReservation.status == "activated").all()
        assert queued == [] and len(activated) == 1 and activated[0].activated_at is not None


def test_bought_tokens_do_not_expire_and_are_spent_after_the_plan(client):
    adult = _adult("09121230306")
    plan = adult.get("/v1/web/billing/plans").json()[0]
    paid = adult.post("/v1/web/billing/checkout", json={"plan_id": plan["id"]}).json()
    _confirm(paid["payment_id"])

    package_id = _package()
    packages = adult.get("/v1/web/billing/packages").json()
    assert [p["id"] for p in packages] == [package_id]
    assert packages[0]["kind"] == "topup" and packages[0]["token_allowance"] == 500_000
    # A monthly plan is not listed among the packages, and a package is not listed among the plans.
    assert package_id not in [p["id"] for p in adult.get("/v1/web/billing/plans").json()]

    bought = adult.post("/v1/web/billing/topup/checkout", json={"package_id": package_id}).json()
    _confirm(bought["payment_id"])
    assert adult.get("/v1/web/billing/plan").json()["extra_tokens_remaining"] == 500_000

    # A small plan allowance makes the order of spending visible: the plan first, then the bought tokens.
    with SessionLocal() as db:
        guardian = db.query(Guardian).filter(Guardian.phone == "09121230306").one()
        guardian.plan_token_allowance = 10
        guardian.plan_tokens_used = 0
        db.commit()
        charge_plan_tokens(db, db.get(Guardian, guardian.id), 15)

    usage = adult.get("/v1/web/billing/usage").json()
    assert usage["plan"]["allowance"] == 10 and usage["plan"]["used"] == 10 and usage["plan"]["left"] == 0
    assert usage["extra"] == {"remaining": 499_995, "used": 5, "total": 500_000}

    # The next period forgets the plan's own leftover tokens. The bought tokens are still there.
    with SessionLocal() as db:
        guardian = db.query(Guardian).filter(Guardian.phone == "09121230306").one()
        guardian.plan_expires_at = utcnow() - timedelta(minutes=1)
        guardian.plan_tokens_used = 3
        db.commit()
    fresh = adult.post("/v1/web/billing/checkout", json={"plan_id": plan["id"]}).json()
    _confirm(fresh["payment_id"])
    after = adult.get("/v1/web/billing/plan").json()
    assert after["plan_started_at"] is not None
    assert after["tokens_used"] == 0 and after["plan_tokens_left"] == plan["token_allowance"]
    assert after["extra_tokens_remaining"] == 499_995 and after["extra_tokens_used"] == 5


def test_signup_uses_the_websites_own_account_and_not_a_customer(client):
    # The tests seed a demo customer. A sign-up must not borrow it, so the platform account is created once.
    with SessionLocal() as db:
        assert db.query(Tenant).filter(Tenant.kind == "customer").count() >= 1

    adult = _adult("09121230307")
    with SessionLocal() as db:
        guardian = db.query(Guardian).filter(Guardian.phone == "09121230307").one()
        tenant = db.get(Tenant, guardian.tenant_id)
        assert tenant.kind == "platform"
        # It holds no usable API key, so no customer request can ever reach it.
        assert db.query(Tenant).filter(Tenant.kind == "platform").count() == 1
    assert adult.get("/v1/web/me").json()["has_active_plan"] is False


def test_every_adult_has_their_own_token_numbers(client):
    # Two adults on the same site. One person's spending never changes the other person's numbers.
    first = _adult("09121230308")
    second = _adult("09121230309")
    plan = first.get("/v1/web/billing/plans").json()[0]
    for adult in (first, second):
        paid = adult.post("/v1/web/billing/checkout", json={"plan_id": plan["id"]}).json()
        _confirm(paid["payment_id"])

    with SessionLocal() as db:
        guardian = db.query(Guardian).filter(Guardian.phone == "09121230308").one()
        charge_plan_tokens(db, guardian, 400_000)

    mine = first.get("/v1/web/billing/usage").json()
    theirs = second.get("/v1/web/billing/usage").json()
    assert mine["plan"]["used"] == 400_000 and mine["plan"]["left"] == plan["token_allowance"] - 400_000
    assert theirs["plan"]["used"] == 0 and theirs["plan"]["left"] == plan["token_allowance"]


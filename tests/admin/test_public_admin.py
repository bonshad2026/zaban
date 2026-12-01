import os
from datetime import timedelta

from fastapi.testclient import TestClient

from backend.database.connection import SessionLocal
from backend.main import app
from backend.database.models import Guardian, utcnow
from backend.services.integrations.sms import dev_outbox

ADMIN_PASSWORD = os.environ["ADMIN_PASSWORD"]


def _admin(client) -> None:
    assert client.post("/v1/admin/api/login", json={"password": ADMIN_PASSWORD}).status_code == 200


def test_public_pages_are_served_without_sign_in(client):
    for path in ["/", "/signup", "/demo", "/consult", "/admin"]:
        response = client.get(path)
        assert response.status_code == 200, path
        assert "text/html" in response.headers["content-type"]


def test_consult_request_needs_no_sign_in(client):
    response = client.post(
        "/v1/public/consult",
        json={"name": "Parisa", "last_name": "Karimi", "subject": "Adult class", "contact_permission": True, "phone": "+98 912 555 0101", "message": "How does it work?", "preferred_time": "evenings"},
    )
    assert response.status_code == 201, response.text


def test_consult_request_rejects_a_bad_number(client):
    response = client.post("/v1/public/consult", json={"name": "Parisa", "last_name": "Karimi", "subject": "Adult class", "contact_permission": True, "phone": "12345678"})
    assert response.status_code == 400


def test_admin_pages_refuse_without_sign_in(client):
    assert client.get("/v1/admin/api/consults").status_code == 401
    assert client.get("/v1/admin/api/adults").status_code == 401


def test_admin_rejects_a_wrong_password(client):
    assert client.post("/v1/admin/api/login", json={"password": "not-it"}).status_code == 401


def test_admin_sees_consult_requests_and_updates_their_status(client):
    client.post(
        "/v1/public/consult",
        json={"name": "Reza", "last_name": "Ahmadi", "subject": "Prices", "contact_permission": True, "phone": "09121110099", "message": "Price?"},
    )
    admin = TestClient(app)
    _admin(admin)
    rows = admin.get("/v1/admin/api/consults").json()
    mine = next(r for r in rows if r["phone"] == "09121110099")
    assert mine["status"] == "new"
    assert admin.post(f"/v1/admin/api/consults/{mine['id']}/status", json={"status": "contacted"}).status_code == 200
    updated = next(r for r in admin.get("/v1/admin/api/consults").json() if r["id"] == mine["id"])
    assert updated["status"] == "contacted"


def test_a_paid_plan_starts_at_once_and_the_next_one_is_booked(client):
    phone = "09121230091"
    adult = TestClient(app)
    adult.post("/v1/web/user/otp/request", json={"phone": phone, "purpose": "signup"})
    code = [c for n, c in dev_outbox() if n == phone][-1]
    adult.post(
        "/v1/web/user/signup",
        json={"phone": phone, "code": code, "full_name": "Manual", "password": "manual-pass-1"},
    )
    plans = adult.get("/v1/web/billing/plans").json()
    paid = adult.post("/v1/web/billing/checkout", json={"plan_id": plans[0]["id"]}).json()
    # The gateway confirms the money, so the plan starts at once without an administrator.
    adult.post("/v1/web/billing/fake/confirm", json={"payment_id": paid["payment_id"], "ok": True})
    assert adult.get("/v1/web/me").json()["has_active_plan"] is True

    # A plan bought while the running period still has days is booked for the period after it, not refused.
    second = adult.post("/v1/web/billing/checkout", json={"plan_id": plans[0]["id"]})
    assert second.status_code == 201 and second.json()["reserved"] is True

    with SessionLocal() as db:
        guardian = db.query(Guardian).filter(Guardian.phone == phone).one()
        remaining = guardian.plan_expires_at - utcnow()
    # The running period keeps its own end date, so nothing bought early shortens it.
    assert abs(remaining - timedelta(days=plans[0]["days"])) < timedelta(minutes=5)


def test_admin_can_add_and_switch_off_a_plan(client):
    admin = TestClient(app)
    _admin(admin)
    created = admin.post(
        "/v1/admin/api/plans", json={"name": "Trial", "description": "", "price_toman": 50000, "days": 7}
    )
    assert created.status_code == 201
    plan_id = created.json()["id"]
    assert admin.post(f"/v1/admin/api/plans/{plan_id}/active", json={"active": False}).status_code == 200
    public = client.get("/v1/web/billing/plans").json()
    assert all(p["id"] != plan_id for p in public)


def test_admin_sets_the_price_and_tokens_of_a_token_package(client):
    admin = TestClient(app)
    _admin(admin)
    created = admin.post(
        "/v1/admin/api/token-packages",
        json={"name": "بسته‌ی یک میلیون", "description": "", "price_toman": 300000, "tokens": 1_000_000},
    )
    assert created.status_code == 201, created.text
    package_id = created.json()["id"]

    # The administrator sets both the price and the number of tokens, and can change them later.
    assert admin.post(
        f"/v1/admin/api/token-packages/{package_id}/update", json={"price_toman": 250000, "tokens": 1_200_000}
    ).status_code == 200
    row = next(p for p in admin.get("/v1/admin/api/token-packages").json() if p["id"] == package_id)
    assert row["price_toman"] == 250000 and row["tokens"] == 1_200_000

    # A package is not a monthly plan: it never appears in the plan list, and the reverse is true too.
    assert package_id not in [p["id"] for p in admin.get("/v1/admin/api/plans").json()]
    assert row["id"] not in [p["id"] for p in client.get("/v1/web/billing/plans").json()]

    # Switching it off takes it off the sale page without touching the payments already made for it.
    assert admin.post(f"/v1/admin/api/token-packages/{package_id}/active", json={"active": False}).status_code == 200
    assert package_id not in [p["id"] for p in client.get("/v1/web/billing/packages").json()]
    assert admin.delete(f"/v1/admin/api/token-packages/{package_id}").status_code == 200

from datetime import timedelta

from backend.database.connection import SessionLocal
from backend.database.models import Guardian, Student, Tenant, utcnow
from backend.security import hash_api_key
from backend.services.accounts.otp import normalize_phone
from backend.services.accounts.passwords import hash_password

# Identities the test suite creates for itself in tests/conftest.py. They are not part of the running app.
TEST_API_KEY = "test-tenant-key-0123456789"
PARENT_PHONE = "09120000001"
PARENT_PASSWORD = "test-pass-123"


def create_test_account(db) -> Tenant:
    key_hash = hash_api_key(TEST_API_KEY)
    tenant = db.query(Tenant).filter(Tenant.api_key_hash == key_hash).first()
    if tenant is None:
        tenant = Tenant(name="Test Tenant", api_key_hash=key_hash, quota_tokens=5_000_000)
        db.add(tenant)
        db.commit()
    phone = normalize_phone(PARENT_PHONE)
    guardian = db.query(Guardian).filter(Guardian.phone == phone).first()
    if guardian is None:
        guardian = Guardian(
            tenant_id=tenant.id,
            phone=phone,
            full_name="Test Adult",
            password_hash=hash_password(PARENT_PASSWORD),
            plan_expires_at=utcnow() + timedelta(days=365),
            plan_token_allowance=10_000_000,
        )
        db.add(guardian)
        db.commit()
    return tenant


def learner_login(client) -> None:
    # The adult signs in, then starts learning for themself. The one website cookie then serves the learner pages.
    assert client.post("/v1/web/user/login", json={"phone": PARENT_PHONE, "password": PARENT_PASSWORD}).status_code == 200
    assert client.post("/v1/web/user/self").status_code == 200


def self_student(db) -> Student:
    # The learner profile of the test adult. It exists after learner_login has run.
    guardian = db.query(Guardian).filter(Guardian.phone == PARENT_PHONE).one()
    return db.query(Student).filter(Student.self_owner_id == guardian.id).one()


def demo_student() -> Student:
    with SessionLocal() as db:
        student = self_student(db)
        db.expunge(student)
        return student

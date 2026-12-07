from backend.database.connection import Base
from tests.helpers_learner import TEST_API_KEY

DEMO = {"X-API-Key": TEST_API_KEY}


def test_legacy_accent_and_voice_sample_routes_are_removed(client):
    for method, path in (
        ("get", "/v1/web/student/accent"),
        ("post", "/v1/web/student/accent"),
        ("get", "/v1/web/student/voice-samples"),
        ("get", "/v1/web/student/voice-samples/old/audio"),
        ("get", "/v1/admin/api/voice-samples"),
        ("post", "/v1/admin/api/voice-samples"),
        ("delete", "/v1/admin/api/voice-samples/old"),
    ):
        assert getattr(client, method)(path).status_code == 404
    assert "learner_preferences" not in Base.metadata.tables
    assert "voice_samples" not in Base.metadata.tables


def test_legacy_accent_placeholder_is_empty():
    from backend.services.learning.prompt_template import render

    rendered, unknown = render("Accent: {{learner.accent}}", {"learner.accent": ""})
    assert rendered == ""
    assert unknown == []


def test_partner_prompt_does_not_include_account_accent(client):
    from fastapi.testclient import TestClient

    from backend.database.connection import SessionLocal
    from backend.database.models import Student
    from backend.main import app
    from backend.services.partner.partner_prompt import build_prompt
    from tests.helpers_learner import learner_login

    learner = TestClient(app)
    learner_login(learner)
    student_id = learner.get("/v1/web/me").json()["id"]
    with SessionLocal() as db:
        prompt = build_prompt(db, db.get(Student, student_id))
    assert "Spelling and accent:" not in prompt


def test_learner_username_accepts_persian_digits(client):
    created = client.post(
        "/v1/students",
        headers=DEMO,
        json={"age_band": "adult", "display_name": "Digit Learner", "username": "digit-۱۲۳", "password": "5555"},
    )
    assert created.status_code == 201, created.text
    assert created.json()["username"] == "digit-123"

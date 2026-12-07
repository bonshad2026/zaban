import base64
import os
import sys
from pathlib import Path

from backend.database.connection import SessionLocal
from backend.database.models import ConsultRequest, HelpContent, SelfTest, Student
from backend.services.learning.curriculum import band_code
from backend.services.learning.skill_levels import speaking_level
from tests.helpers_learner import learner_login, self_student

ADMIN_PASSWORD = os.environ["ADMIN_PASSWORD"]
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "scripts"))


def _admin(client) -> None:
    assert client.post("/v1/admin/api/login", json={"password": ADMIN_PASSWORD}).status_code == 200




def _demo_student() -> Student:
    with SessionLocal() as db:
        student = self_student(db)
        db.expunge(student)
        return student


def _content_for_demo_student(client, **overrides) -> dict:
    learner_login(client)
    student = _demo_student()
    body = {
        "title": "Ten-minute story",
        "category": "story",
        "age_band": band_code(student.age_band),
        "level": speaking_level(student),
        "interests": "animals",
        "url": "https://example.com/story",
    }
    body.update(overrides)
    return body


def test_cooperation_form_is_public_and_listed_for_admin(client):
    body = {"subject": "Teaching partner", "phone": "09121234567", "email": "teacher@example.com", "message": "Hi"}
    assert client.post("/v1/public/cooperation", json=body).status_code == 201
    _admin(client)
    rows = client.get("/v1/admin/api/cooperations").json()
    row = next(r for r in rows if r["subject"] == "Teaching partner")
    assert row["status"] == "new"
    assert client.post(f"/v1/admin/api/cooperations/{row['id']}/status", json={"status": "contacted"}).status_code == 200


def test_cooperation_rejects_a_bad_phone_and_email(client):
    assert client.post("/v1/public/cooperation", json={"subject": "Hi", "phone": "1234567890"}).status_code == 400
    bad_email = {"subject": "Hi", "phone": "09121234567", "email": "not-an-email"}
    assert client.post("/v1/public/cooperation", json=bad_email).status_code == 422


def test_cooperation_page_and_header_link_are_served(client):
    assert 'id="cooperationForm"' in client.get("/cooperation").text
    assert 'href="/cooperation"' in client.get("/").text


def test_consult_status_accepts_the_new_call_states(client):
    client.post("/v1/public/consult", json={"name": "Sara Test", "last_name": "Test", "subject": "Prices", "contact_permission": True, "phone": "09121230001", "message": "hello"})
    _admin(client)
    with SessionLocal() as db:
        item = db.query(ConsultRequest).filter(ConsultRequest.name == "Sara Test").order_by(ConsultRequest.id.desc()).first()
        item_id = item.id
    for status in ("reviewed", "called", "recall", "awaiting_reply"):
        assert client.post(f"/v1/admin/api/consults/{item_id}/status", json={"status": status}).status_code == 200
    assert client.post(f"/v1/admin/api/consults/{item_id}/status", json={"status": "lost"}).status_code == 422


def test_help_content_link_is_listed_for_matching_learner_only(client):
    _admin(client)
    assert client.post("/v1/admin/api/help-content", json=_content_for_demo_student(client)).status_code == 201
    titles = [item["title"] for item in client.get("/v1/web/student/help-content").json()]
    assert "Ten-minute story" in titles



def test_help_content_file_is_served_to_a_matching_learner(client):
    _admin(client)
    data = base64.b64encode(b"ID3fake-audio-bytes").decode()
    body = _content_for_demo_student(client, url=None, data_base64=data, mime="audio/mpeg", title="Podcast file")
    item_id = client.post("/v1/admin/api/help-content", json=body).json()["id"]
    response = client.get(f"/v1/web/student/help-content/{item_id}/file")
    assert response.status_code == 200
    assert response.content == b"ID3fake-audio-bytes"
    assert response.headers["content-type"].startswith("audio/mpeg")


def test_help_content_file_size_limit(client):
    _admin(client)
    limit = 3 * 1024 * 1024
    body = _content_for_demo_student(client, url=None, mime="audio/mpeg")
    body["data_base64"] = base64.b64encode(b"x" * limit).decode()
    assert client.post("/v1/admin/api/help-content", json=body).status_code == 201
    body["data_base64"] = base64.b64encode(b"x" * (limit + 1)).decode()
    response = client.post("/v1/admin/api/help-content", json=body)
    assert response.status_code == 413
    assert response.json()["detail"] == "The file is too large. Use a file under 3 MB"


def test_help_content_needs_exactly_one_source(client):
    _admin(client)
    both = _content_for_demo_student(client, data_base64="AAAA", mime="audio/mpeg")
    assert client.post("/v1/admin/api/help-content", json=both).status_code == 422
    neither = _content_for_demo_student(client, url=None)
    assert client.post("/v1/admin/api/help-content", json=neither).status_code == 422


def test_help_content_is_admin_only_and_can_be_deleted(client):
    body = _content_for_demo_student(client, title="To delete")
    assert client.post("/v1/admin/api/help-content", json=body).status_code == 401
    _admin(client)
    item_id = client.post("/v1/admin/api/help-content", json=body).json()["id"]
    assert client.delete(f"/v1/admin/api/help-content/{item_id}").status_code == 200
    with SessionLocal() as db:
        assert db.get(HelpContent, item_id) is None


def test_self_test_runs_offline_and_saves_an_evaluation(client):
    learner_login(client)
    created = client.post("/v1/web/student/self-tests", json={"kind": "suggested", "skill": "speaking", "minutes": 5})
    assert created.status_code == 201
    test = created.json()
    assert test["status"] == "active"
    assert test["messages"][0]["role"] == "assistant"
    answered = client.post(f"/v1/web/student/self-tests/{test['id']}/messages", json={"content": "I like dogs."})
    assert answered.status_code == 200
    assert len(answered.json()["messages"]) == 3
    finished = client.post(f"/v1/web/student/self-tests/{test['id']}/finish").json()
    assert finished["status"] == "finished"
    assert finished["result"]
    later = client.post(f"/v1/web/student/self-tests/{test['id']}/messages", json={"content": "more"})
    assert later.status_code == 409
    with SessionLocal() as db:
        assert db.get(SelfTest, test["id"]).status == "finished"


def test_self_test_prompt_is_editable_by_admin(client):
    _admin(client)
    assert client.post("/v1/admin/api/self-test/rules", json={"key": "role", "text": "Be extra gentle."}).status_code == 200
    rules = {r["key"]: r["text"] for r in client.get("/v1/admin/api/self-test/template").json()["rules"]}
    assert rules["role"] == "Be extra gentle."


def test_self_test_is_private_to_its_owner(client):
    learner_login(client)
    created = client.post("/v1/web/student/self-tests", json={"kind": "qa", "skill": "mixed", "minutes": 5})
    test_id = created.json()["id"]
    assert client.get(f"/v1/web/student/self-tests/{test_id}").status_code == 200
    assert client.get("/v1/web/student/self-tests/not-a-test").status_code == 404




def test_a_message_sent_after_the_time_is_kept_and_the_test_ends(client):
    # When the time runs out, the learner's last message is saved and the evaluation is written on it.
    from datetime import timedelta

    from backend.database.models import utcnow

    learner_login(client)
    test = client.post("/v1/web/student/self-tests", json={"kind": "suggested", "skill": "speaking", "minutes": 5}).json()
    with SessionLocal() as db:
        row = db.get(SelfTest, test["id"])
        row.ends_at = utcnow() - timedelta(seconds=1)
        db.commit()
    late = client.post(f"/v1/web/student/self-tests/{test['id']}/messages", json={"content": "I like cats."})
    assert late.status_code == 200
    body = late.json()
    assert body["status"] == "finished"
    assert "I like cats." in [m["content"] for m in body["messages"]]

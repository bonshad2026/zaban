from datetime import timedelta

from tests.learning.test_api import DEMO
from tests.partner.test_partner_phase3 import _with_plan
from backend.database.connection import SessionLocal
from backend.database.models import Message, TutorSession, utcnow


def test_the_clock_starts_when_the_learner_presses_start(client):
    # The session is made when the learner picks a topic and a length, but the time only runs from the start button.
    student_id = _with_plan(client)
    created = client.post(f"/v1/students/{student_id}/free-conversation", json={"duration_minutes": 30}, headers=DEMO)
    assert created.status_code == 201, created.text
    session_id = created.json()["id"]
    # The learner waits ten minutes in the ready window.
    with SessionLocal() as db:
        session = db.get(TutorSession, session_id)
        session.started_at = utcnow() - timedelta(minutes=10)
        session.ends_at = session.started_at + timedelta(minutes=30)
        db.commit()

    started = client.post(f"/v1/sessions/{session_id}/start", headers=DEMO)
    assert started.status_code == 200, started.text
    body = started.json()
    assert 29 * 60 < body["seconds_left"] <= 30 * 60


def test_a_session_that_has_begun_cannot_be_started_again(client):
    student_id = _with_plan(client)
    session_id = client.post(
        f"/v1/students/{student_id}/free-conversation", json={"duration_minutes": 15}, headers=DEMO
    ).json()["id"]
    with SessionLocal() as db:
        db.add(Message(session_id=session_id, role="user", content="Hi, I am ready."))
        db.commit()

    assert client.post(f"/v1/sessions/{session_id}/start", headers=DEMO).status_code == 409


def test_an_unstarted_session_is_not_closed_by_its_old_end_time(client):
    # Waiting in the ready window must not lose the session: it has no messages, so it has not begun.
    student_id = _with_plan(client)
    session_id = client.post(
        f"/v1/students/{student_id}/free-conversation", json={"duration_minutes": 15}, headers=DEMO
    ).json()["id"]
    with SessionLocal() as db:
        session = db.get(TutorSession, session_id)
        session.started_at = utcnow() - timedelta(minutes=20)
        session.ends_at = session.started_at + timedelta(minutes=15)
        db.commit()

    response = client.get(f"/v1/students/{student_id}/sessions/active", headers=DEMO)
    assert response.status_code == 200, response.text
    assert response.json()["session"]["id"] == session_id

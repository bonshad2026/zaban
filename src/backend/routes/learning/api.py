import json
import logging
from datetime import timedelta

from pydantic import BaseModel, Field

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Response
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session as DBSession

from backend.config import settings
from backend.database.connection import SessionLocal, get_db
from backend.database.models import Consent, Guardian, Message, Plan, Student, StudentGoal, Tenant, TutorSession, new_id, utcnow
from backend.schemas import (
    ConsentCreate,
    MessageCreate,
    PasswordSet,
    PlanCreate,
    FreeConversationCreate,
    SessionCreate,
    StudentCreate,
    StudentTokenRequest,
    StudentUpdate,
)
from backend.security import Auth, get_auth, get_student_for_auth, issue_student_token, require_manager
from backend.services.integrations.ai import tutor_reply
from backend.services.integrations.ai_gateway import current_config, stream_complete
from backend.services.partner.partner_output import ReplyExtractor, parse_output, shown_text
from backend.services.partner.partner_shadowing import compare
from backend.services.partner.partner_prompt import build_prompt, mode_part, sentence_seconds, turn_block
from backend.services.partner.partner_rhythm import move as move_rhythm, segment_state, set_rhythm, start_rhythm
from backend.services.partner.partner_turns import apply_turn
from backend.services.partner.partner_budget import reserve_reached, warnings as budget_warnings
from backend.services.learning.free_topics import suggest_topic
from backend.services.partner.partner_end import finish_partner_session, retry_pending
from backend.database.models import LearnerDetails, PhraseItem, SessionLogEntry
from backend.services.learning.learner_details import save_details
from backend.services.learning.curriculum import choose_topic, record_lesson_topic
from backend.services.learning.learner import set_learner_profile
from backend.services.billing.metering import ensure_quota, record_usage
from backend.services.billing.payments import (
    activate_due_reservations,
    charge_plan_tokens,
    has_active_plan,
    require_plan,
)
from backend.services.learning.sessions import finish_session
from backend.services.accounts.passwords import hash_password
from backend.services.learning.progress import build_milestones
from backend.services.learning.skill_levels import levels_out
from backend.services.learning.sessions import current_block, finish_if_due, finish_session, guard_message

# Shown to the learner when the adult's plan has no tokens left. The lesson closes after it.
PLAN_USED_NOTICE = "توکن‌های پلن شما تمام شده و این کلاس همین‌جا بسته می‌شود. برای ادامه، پلن جدید تهیه کنید."

router = APIRouter()

GUARD_REPLY = "Let's keep our lesson on English. Can you say that in a different way?"
# Shown when the model sends no text at all (for example, it ran out of room). The learner can send again.
EMPTY_REPLY_NOTICE = "معلم این بار پاسخی نفرستاد. لطفاً جمله‌ات را دوباره بفرست."
logger = logging.getLogger(__name__)


def _retry_pending_background(student_id: str) -> None:
    # Runs after the start response has been sent, with its own database session.
    with SessionLocal() as db:
        retry_pending(db, student_id)


def _require_student_plan(db: DBSession, student: Student) -> None:
    # Adults who learn for themself need their own plan. Students created through a customer's API key are billed to that customer.
    owner_id = student.self_owner_id
    if owner_id:
        owner = db.get(Guardian, owner_id)
        # A plan that was booked for this moment starts before the check, so a renewal is not missed by a minute.
        activate_due_reservations(db, owner)
        require_plan(owner)


def _require_complete_profile(db: DBSession, student: Student) -> None:
    # A lesson needs the level and the basic facts (age and gender) first, so the prompt is never built from guesses.
    details = db.get(LearnerDetails, student.id)
    if student.self_owner_id and (details is None or not details.age or not details.gender):
        # An adult who learns for themself enters age and gender in the account. Copy them to the learner details once,
        # so the lesson prompt sees them too. Without this, a complete account still could not start a lesson.
        adult = db.get(Guardian, student.self_owner_id)
        values = {}
        if adult and adult.age and (details is None or not details.age):
            values["age"] = adult.age
        if adult and adult.gender and (details is None or not details.gender):
            values["gender"] = adult.gender
        if values:
            details = save_details(db, student.id, values)
            db.commit()
    # Every learner starts with the beginner level in each skill, so no level has to be chosen before a lesson.
    missing = []
    if details is None or not details.age:
        missing.append("age")
    if details is None or not details.gender:
        missing.append("gender")
    if missing:
        raise HTTPException(status_code=409, detail="Complete the profile before starting a lesson: " + ", ".join(missing))


def _student_out(student: Student) -> dict:
    return {
        "id": student.id,
        "external_user_id": student.external_user_id,
        "display_name": student.display_name,
        "username": student.username,
        "age_band": student.age_band,
        "levels": levels_out(student),
        "has_login": student.password_hash is not None,
    }


def _plan_out(plan: Plan) -> dict:
    return {
        "id": plan.id,
        "goal": plan.goal,
        "months": plan.months,
        "sessions_per_week": plan.sessions_per_week,
        "minutes_per_session": plan.minutes_per_session,
        "start_date": plan.start_date.isoformat(),
        "end_date": plan.end_date.isoformat(),
        "status": plan.status,
        "milestones": plan.milestones,
    }


def _seconds_left(session: TutorSession, now) -> int | None:
    # A talk without a time limit has no countdown: a free talk made without a length, or a lesson the
    # learner chose to go on with after its time ran out (its end time is then only a placeholder).
    if not session.duration_minutes or session.ends_at - session.started_at > timedelta(minutes=session.duration_minutes):
        return None
    return max(0, int((session.ends_at - now).total_seconds()))


def _keep_the_talk_open(session: TutorSession, now) -> None:
    # The time running out never closes the session by itself (section 13.3): the learner is asked whether
    # to go on. A message sent instead of an answer means the talk goes on without a time limit.
    if session.status == "active" and now >= session.ends_at:
        session.ended_at = None
        session.ends_at = now + timedelta(hours=24)


def _session_out(session: TutorSession, now) -> dict:
    is_active = session.status == "active"
    seconds_left = _seconds_left(session, now) if is_active else 0
    return {
        "id": session.id,
        "status": session.status,
        "duration_minutes": session.duration_minutes,
        "started_at": session.started_at.isoformat(),
        "ends_at": session.ends_at.isoformat(),
        "seconds_left": seconds_left,
        "block": current_block(session.started_at, session.ends_at, now) if is_active else "closed",
        "score": session.score,
        "free": session.session_kind == "free",
        "messages": [{"role": m.role, "content": shown_text(m.content) if m.role == "assistant" else m.content} for m in session.messages],
    }


def _active_plan(db: DBSession, student: Student) -> Plan | None:
    return (
        db.query(Plan)
        .filter(Plan.student_id == student.id, Plan.status == "active")
        .order_by(Plan.start_date.desc())
        .first()
    )


def _has_consent(db: DBSession, student: Student) -> bool:
    return (
        db.query(Consent)
        .filter(Consent.student_id == student.id, Consent.withdrawn_at.is_(None))
        .first()
        is not None
    )


def _require_consent(db: DBSession, student: Student) -> None:
    if not _has_consent(db, student):
        raise HTTPException(status_code=403, detail="Consent is required first")


def _get_session_for_auth(db: DBSession, auth: Auth, session_id: str) -> TutorSession:
    session = db.get(TutorSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Session not found")
    get_student_for_auth(db, auth, session.student_id)
    return session


# ---------- Students ----------


@router.post("/students", status_code=201)
def create_student(
    body: StudentCreate,
    auth: Auth = Depends(require_manager),
    db: DBSession = Depends(get_db),
) -> dict:
    external_id = body.external_user_id or f"web-{new_id()}"
    existing = (
        db.query(Student)
        .filter(Student.tenant_id == auth.tenant.id, Student.external_user_id == external_id)
        .first()
    )
    if existing:
        return _student_out(existing)

    username = None
    password_hash = None
    if body.username:
        if not body.password:
            raise HTTPException(status_code=400, detail="A password is needed with a username")
        username = body.username.lower()
        if db.query(Student).filter(Student.username == username).first():
            raise HTTPException(status_code=409, detail="This username is already taken")
        password_hash = hash_password(body.password)

    student = Student(
        tenant_id=auth.tenant.id,
        external_user_id=external_id,
        display_name=body.display_name.strip(),
        username=username,
        password_hash=password_hash,
        age_band=body.age_band,
    )
    db.add(student)
    db.commit()
    db.refresh(student)
    if body.interests is not None or body.motivation is not None:
        set_learner_profile(db, student.id, interests=body.interests, motivation=body.motivation)
        db.commit()
    if body.goal:
        db.add(StudentGoal(student_id=student.id, goal=body.goal))
        db.commit()
    return _student_out(student)


@router.get("/students")
def list_students(auth: Auth = Depends(require_manager), db: DBSession = Depends(get_db)) -> list[dict]:
    query = db.query(Student).filter(Student.tenant_id == auth.tenant.id)
    return [_student_out(s) for s in query.order_by(Student.created_at).all()]


@router.get("/students/{student_id}")
def get_student(student_id: str, auth: Auth = Depends(get_auth), db: DBSession = Depends(get_db)) -> dict:
    student = get_student_for_auth(db, auth, student_id)
    plan = _active_plan(db, student)
    out = _student_out(student)
    out["has_consent"] = _has_consent(db, student)
    out["active_plan"] = None if plan is None else {"goal": plan.goal, "end_date": plan.end_date.isoformat()}
    return out


@router.patch("/students/{student_id}")
def update_student(
    student_id: str,
    body: StudentUpdate,
    auth: Auth = Depends(require_manager),
    db: DBSession = Depends(get_db),
) -> dict:
    student = get_student_for_auth(db, auth, student_id)
    if body.display_name is not None:
        student.display_name = body.display_name.strip()
    if body.age_band is not None:
        student.age_band = body.age_band
    db.commit()
    return _student_out(student)


@router.post("/students/{student_id}/password")
def set_student_password(
    student_id: str,
    body: PasswordSet,
    auth: Auth = Depends(require_manager),
    db: DBSession = Depends(get_db),
) -> dict:
    student = get_student_for_auth(db, auth, student_id)
    if not student.username:
        raise HTTPException(status_code=400, detail="This student has no login")
    student.password_hash = hash_password(body.password)
    # A new password ends old learner sessions and clears any lock from wrong attempts.
    student.session_version += 1
    student.failed_logins = 0
    student.locked_until = None
    db.commit()
    return {"ok": True}


@router.delete("/students/{student_id}", status_code=204)
def delete_student(
    student_id: str,
    auth: Auth = Depends(require_manager),
    db: DBSession = Depends(get_db),
) -> Response:
    student = get_student_for_auth(db, auth, student_id)
    db.delete(student)
    db.commit()
    return Response(status_code=204)


@router.post("/auth/student-token")
def create_student_token(
    body: StudentTokenRequest,
    auth: Auth = Depends(require_manager),
    db: DBSession = Depends(get_db),
) -> dict:
    student = get_student_for_auth(db, auth, body.student_id)
    return {"token": issue_student_token(student), "expires_in": settings.session_token_ttl_seconds}


@router.post("/students/{student_id}/consent", status_code=201)
def give_consent(
    student_id: str,
    body: ConsentCreate,
    auth: Auth = Depends(require_manager),
    db: DBSession = Depends(get_db),
) -> dict:
    student = get_student_for_auth(db, auth, student_id)
    if not body.accepted:
        raise HTTPException(status_code=400, detail="Consent must be accepted")
    consent = Consent(student_id=student.id, text_version=body.text_version)
    db.add(consent)
    db.commit()
    return {"id": consent.id, "accepted_at": consent.accepted_at.isoformat()}


@router.post("/students/{student_id}/plans", status_code=201)
def create_plan(
    student_id: str,
    body: PlanCreate,
    auth: Auth = Depends(require_manager),
    db: DBSession = Depends(get_db),
) -> dict:
    student = get_student_for_auth(db, auth, student_id)
    _require_consent(db, student)
    for old in db.query(Plan).filter(Plan.student_id == student.id, Plan.status == "active"):
        old.status = "replaced"
    start = utcnow()
    plan = Plan(
        student_id=student.id,
        goal=body.goal,
        months=body.months,
        sessions_per_week=body.sessions_per_week,
        minutes_per_session=body.minutes_per_session,
        start_date=start,
        end_date=start + timedelta(days=30 * body.months),
        milestones=build_milestones(body.months),
    )
    db.add(plan)
    db.commit()
    db.refresh(plan)
    return _plan_out(plan)


@router.get("/students/{student_id}/usage")
def student_usage(student_id: str, auth: Auth = Depends(get_auth), db: DBSession = Depends(get_db)) -> dict:
    student = get_student_for_auth(db, auth, student_id)
    sessions = db.query(TutorSession).filter(TutorSession.student_id == student.id).all()
    for session in sessions:
        finish_if_due(session, utcnow())
    db.commit()
    finished = [s for s in sessions if s.status == "completed"]
    last = max((s.started_at for s in sessions), default=None)
    plan = _active_plan(db, student)
    return {
        "lessons_completed": len(finished),
        "minutes_used": sum(s.duration_minutes for s in finished),
        "last_lesson_at": last.isoformat() if last else None,
        "plan_end_date": plan.end_date.isoformat() if plan else None,
    }


# ---------- Sessions ----------


@router.get("/students/{student_id}/sessions/active")
def active_session(student_id: str, auth: Auth = Depends(get_auth), db: DBSession = Depends(get_db)) -> dict:
    student = get_student_for_auth(db, auth, student_id)
    now = utcnow()
    session = (
        db.query(TutorSession)
        .filter(TutorSession.student_id == student.id, TutorSession.status == "active")
        .order_by(TutorSession.started_at.desc())
        .first()
    )
    if session is None:
        return {"session": None}
    # A session that has not begun has no clock yet: the learner can still start it from the ready window.
    if session.messages:
        finish_if_due(session, now)
    db.commit()
    if session.status != "active":
        return {"session": None}
    return {"session": _session_out(session, now)}


@router.post("/students/{student_id}/sessions", status_code=201)
def start_session(
    student_id: str,
    body: SessionCreate,
    background: BackgroundTasks,
    auth: Auth = Depends(get_auth),
    db: DBSession = Depends(get_db),
) -> dict:
    student = get_student_for_auth(db, auth, student_id)
    _require_consent(db, student)
    _require_student_plan(db, student)
    _require_complete_profile(db, student)
    ensure_quota(auth.tenant)

    now = utcnow()
    for old in db.query(TutorSession).filter(TutorSession.student_id == student.id, TutorSession.status == "active"):
        finish_if_due(old, now)
        if old.status == "active":
            raise HTTPException(status_code=409, detail="A lesson is already running")

    # A lesson that ended by time is evaluated in the background, so starting a new lesson is not held up by it.
    background.add_task(_retry_pending_background, student.id)

    plan = _active_plan(db, student)
    # The next topic of the lesson path decides the lesson, unless the learner asked to play a finished topic again.
    chosen = choose_topic(db, student, body.topic_id)
    if body.topic_id and chosen is None:
        raise HTTPException(status_code=400, detail="This topic does not exist")
    if chosen and student.repeat_topic_id:
        # The repeat request is used up by this lesson.
        student.repeat_topic_id = None
    session = TutorSession(
        student_id=student.id,
        plan_id=plan.id if plan else None,
        duration_minutes=body.duration_minutes,
        started_at=now,
        ends_at=now + timedelta(minutes=body.duration_minutes),
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    out = _session_out(session, now)
    out["topic"] = None
    out["program"] = None
    if chosen:
        topic, variant = chosen
        record_lesson_topic(db, session.id, topic, variant)
        db.commit()
        out["topic"] = {"id": topic.id, "title": topic.title, "variant": variant.id if variant else None}
    # The start prompt is composed once here and sent as the first input of every reply in this lesson.
    # The conversation partner builds its five-part prompt once, when the lesson starts (section 7.1).
    session.start_prompt = build_prompt(db, student)
    start_rhythm(db, session, now)
    db.commit()
    return out


@router.get("/sessions/{session_id}")
def get_session(session_id: str, auth: Auth = Depends(get_auth), db: DBSession = Depends(get_db)) -> dict:
    session = _get_session_for_auth(db, auth, session_id)
    now = utcnow()
    finish_if_due(session, now)
    db.commit()
    # The end routine waits for the learner's end or the next lesson, so a learner who is asked about the time can still continue.
    return _session_out(session, now)


def _event(data: dict) -> str:
    return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"


def _turn_context(db: DBSession, session: TutorSession, student: Student, text: str, now) -> tuple[dict | None, dict | None]:
    # Builds the prompt for this turn, or the short answer for a message that must not reach the model.
    # A lesson that goes on without a time limit keeps the block of its planned length, so extra time is wrap-up.
    planned_end = session.started_at + timedelta(minutes=session.duration_minutes) if session.duration_minutes else session.ends_at
    block = current_block(session.started_at, planned_end, now)
    reason = guard_message(text)
    if reason:
        # Off-topic or unsafe input never reaches the model. It is still stored so reports can show it.
        db.add(Message(session_id=session.id, role="user", content=text))
        db.add(Message(session_id=session.id, role="assistant", content=GUARD_REPLY))
        db.commit()
        return None, {"reply": GUARD_REPLY, "block": block, "guarded": reason, "mode": None, "seconds_left": None}

    # Blank messages from earlier turns are left out: an empty text is not a valid message for the model.
    history = [{"role": m.role, "content": m.content} for m in session.messages if m.content.strip()]
    history.append({"role": "user", "content": text})
    # The partner answers in JSON. Only a valid answer is shown as a reply and written to the learner's record.
    # Free conversation has no time and no rhythm. A lesson uses the part of its rhythm that is running now.
    free = session.session_kind == "free"
    rhythm = None if free else segment_state(session, now)
    mode = "conversation" if free else rhythm["mode"]
    seconds = None if free else rhythm["seconds_left"]
    sentence = sentence_seconds(db, student) if mode == "translation" else None
    prompt = session.start_prompt + "\n\n" + mode_part(db, mode, free, student).text + "\n\n" + turn_block(mode, block, seconds, sentence)
    # In shadowing, the learner's words are checked against the sentence the partner asked them to repeat.
    previous_target = None
    if mode == "shadowing":
        last = next((m for m in reversed(session.messages) if m.role == "assistant"), None)
        earlier = parse_output(last.content) if last is not None else None
        previous_target = earlier.target if earlier is not None and earlier.valid else None
    return {
        "prompt": prompt,
        "history": history,
        "block": block,
        "mode": mode,
        "rhythm": rhythm,
        "previous_target": previous_target,
    }, None


def _finish_reply(
    db: DBSession,
    session: TutorSession,
    student: Student,
    tenant: Tenant,
    owner: Guardian | None,
    text: str,
    raw_reply: str,
    usage: dict,
    ai_mode: str,
    context: dict,
) -> dict:
    # Saves one answer, applies its effect on the learner and returns the fields the page reads.
    now = utcnow()
    block, rhythm, mode = context["block"], context["rhythm"], context["mode"]
    raw = (raw_reply or "").strip()
    if not raw:
        logger.warning("Partner reply was empty (session %s)", session.id)
        db.add(Message(session_id=session.id, role="user", content=text))
        record_usage(db, tenant, session.id, usage.get("input_tokens", 0), usage.get("output_tokens", 0))
        db.commit()
        return {
            "reply": EMPTY_REPLY_NOTICE, "block": block, "guarded": None, "mode": ai_mode,
            "seconds_left": _seconds_left(session, now), "closed": False, "notice": None,
            "partner": {"valid": False, "feedback": None, "new_phrase": None, "next_action": "continue"},
            "shadowing": None, "warnings": [], "rhythm": _rhythm_out(rhythm) if rhythm else None,
        }
    turn = parse_output(raw)
    if turn.valid:
        apply_turn(db, student, session.id, turn, text, now)
    partner = {"valid": turn.valid, "feedback": turn.feedback, "new_phrase": turn.new_phrase, "next_action": turn.next_action}
    shadowing = None
    if mode == "shadowing":
        shadowing = {
            "target": turn.target if turn.valid else None,
            "check": compare(context["previous_target"], text) if context["previous_target"] else None,
        }

    db.add(Message(session_id=session.id, role="user", content=text))
    db.add(Message(session_id=session.id, role="assistant", content=raw))
    record_usage(db, tenant, session.id, usage.get("input_tokens", 0), usage.get("output_tokens", 0))
    closed = False
    if owner is not None:
        charge_plan_tokens(db, owner, usage.get("input_tokens", 0) + usage.get("output_tokens", 0))
        # When the last tokens are used, the lesson ends after this reply.
        closed = not has_active_plan(owner) or reserve_reached(db, owner)
    if closed:
        finish_session(session, now)
    db.commit()
    if closed:
        # The end routine runs now, with the tokens kept back for it (section 13.7).
        finish_partner_session(db, session)
    return {
        "reply": turn.reply,
        "block": block,
        "guarded": None,
        "mode": ai_mode,
        "seconds_left": _seconds_left(session, now),
        "closed": closed,
        "notice": PLAN_USED_NOTICE if closed else None,
        "partner": partner,
        "shadowing": shadowing,
        "warnings": budget_warnings(db, owner, now),
        "rhythm": _rhythm_out(rhythm) if rhythm else None,
    }


def _plan_closed(db: DBSession, session: TutorSession, now) -> dict:
    finish_session(session, now)
    db.commit()
    finish_partner_session(db, session)
    return {"reply": PLAN_USED_NOTICE, "block": None, "guarded": None, "mode": "closed", "seconds_left": 0,
            "closed": True, "notice": PLAN_USED_NOTICE, "warnings": []}


@router.post("/sessions/{session_id}/messages")
def send_message(
    session_id: str,
    body: MessageCreate,
    auth: Auth = Depends(get_auth),
    db: DBSession = Depends(get_db),
) -> dict:
    session = _get_session_for_auth(db, auth, session_id)
    student = get_student_for_auth(db, auth, session.student_id)
    now = utcnow()
    _keep_the_talk_open(session, now)
    if session.status != "active":
        db.commit()
        raise HTTPException(status_code=409, detail="This lesson is closed")
    ensure_quota(auth.tenant)
    # The adult who pays for this learner must still have a plan with tokens left. If not, the lesson closes here.
    owner_id = student.self_owner_id
    owner = db.get(Guardian, owner_id) if owner_id else None
    activate_due_reservations(db, owner)
    if owner is not None and (not has_active_plan(owner) or reserve_reached(db, owner)):
        return _plan_closed(db, session, now)

    text = body.content.strip()
    context, early = _turn_context(db, session, student, text, now)
    if early is not None:
        return early
    reply = tutor_reply(context["prompt"], context["history"])
    usage = {"input_tokens": reply.input_tokens, "output_tokens": reply.output_tokens}
    return _finish_reply(db, session, student, auth.tenant, owner, text, reply.text, usage, reply.mode, context)


def _stream_turn(session_id: str, student_id: str, tenant_id: str, text: str, context: dict, ai_mode: str):
    # Runs after the response has started, so it opens its own database session.
    db = SessionLocal()
    try:
        session = db.get(TutorSession, session_id)
        student = db.get(Student, student_id)
        tenant = db.get(Tenant, tenant_id)
        owner = db.get(Guardian, student.self_owner_id) if student.self_owner_id else None
        usage: dict = {}
        pieces: list[str] = []
        extractor = ReplyExtractor()
        for piece in stream_complete(context["prompt"], context["history"], usage, max_tokens=1200):
            pieces.append(piece)
            visible = extractor.feed(piece)
            if visible:
                yield _event({"delta": visible})
        payload = _finish_reply(db, session, student, tenant, owner, text, "".join(pieces), usage, ai_mode, context)
        yield _event({"done": True, **payload})
    except Exception:
        logger.exception("Streamed partner reply failed (session %s)", session_id)
        db.rollback()
        yield _event({"error": "The reply could not be finished. Please try again."})
    finally:
        db.close()


@router.post("/sessions/{session_id}/messages/stream")
def send_message_stream(
    session_id: str,
    body: MessageCreate,
    auth: Auth = Depends(get_auth),
    db: DBSession = Depends(get_db),
) -> StreamingResponse:
    # Same turn as send_message, but the reply text is sent in pieces so the page can show it at once.
    session = _get_session_for_auth(db, auth, session_id)
    student = get_student_for_auth(db, auth, session.student_id)
    now = utcnow()
    _keep_the_talk_open(session, now)
    if session.status != "active":
        db.commit()
        raise HTTPException(status_code=409, detail="This lesson is closed")
    ensure_quota(auth.tenant)
    owner_id = student.self_owner_id
    owner = db.get(Guardian, owner_id) if owner_id else None
    activate_due_reservations(db, owner)
    if owner is not None and (not has_active_plan(owner) or reserve_reached(db, owner)):
        early = _plan_closed(db, session, now)
        return StreamingResponse(iter([_event({"done": True, **early})]), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})

    text = body.content.strip()
    context, early = _turn_context(db, session, student, text, now)
    if early is not None:
        return StreamingResponse(iter([_event({"done": True, **early})]), media_type="text/event-stream",
                                 headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"})
    ai_mode = "live" if current_config().ready else "offline"
    return StreamingResponse(
        _stream_turn(session.id, student.id, auth.tenant.id, text, context, ai_mode),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


class RhythmPart(BaseModel):
    mode: str = Field(max_length=20)
    minutes: int


class RhythmUpdate(BaseModel):
    parts: list[RhythmPart] = Field(max_length=8)


class RhythmMove(BaseModel):
    # "current" starts this part again, "next" goes to the part after it, or a mode name jumps to that part.
    to: str = Field(min_length=1, max_length=20)


def _rhythm_out(state: dict) -> dict:
    return {
        "mode": state["mode"],
        "label": state["label"],
        "seconds_left": state["seconds_left"],
        "over": state["over"],
        "next_mode": state["next_mode"],
        "parts": state["parts"],
        "index": state.get("index", 0),
    }


@router.post("/students/{student_id}/free-conversation", status_code=201)
def start_free_conversation(
    student_id: str,
    body: FreeConversationCreate | None = None,
    auth: Auth = Depends(get_auth),
    db: DBSession = Depends(get_db),
) -> dict:
    # Free conversation (section 4.1): no rhythm and no step in the curriculum. It always uses the conversation partner.
    # The learner sets its length, or none: without a length the talk has no time limit and ends when the learner ends it.
    minutes = body.duration_minutes if body else None
    student = get_student_for_auth(db, auth, student_id)
    _require_consent(db, student)
    _require_student_plan(db, student)
    _require_complete_profile(db, student)
    ensure_quota(auth.tenant)
    now = utcnow()
    for old in db.query(TutorSession).filter(TutorSession.student_id == student.id, TutorSession.status == "active"):
        finish_if_due(old, now)
        if old.status == "active":
            raise HTTPException(status_code=409, detail="A lesson is already running")
    topic = ((body.topic or "").strip() if body else "") or suggest_topic(db, student)
    plan = _active_plan(db, student)
    session = TutorSession(
        student_id=student.id,
        plan_id=plan.id if plan else None,
        duration_minutes=minutes or 0,
        started_at=now,
        ends_at=now + timedelta(minutes=minutes) if minutes else now + timedelta(hours=24),
        session_kind="free",
        topic=topic,
    )
    db.add(session)
    db.commit()
    db.refresh(session)
    session.start_prompt = build_prompt(db, student, free_minutes=minutes)
    session.start_prompt += f"\n\nThe topic of this free talk is: {topic}. Start from it. If the learner wants another subject, follow them."
    db.commit()
    return _session_out(session, now)


@router.get("/sessions/{session_id}/rhythm")
def get_rhythm(session_id: str, auth: Auth = Depends(get_auth), db: DBSession = Depends(get_db)) -> dict:
    session = _get_session_for_auth(db, auth, session_id)
    if session.session_kind == "free":
        return {"rhythm": None}
    return _rhythm_out(segment_state(session, utcnow()))


@router.post("/sessions/{session_id}/rhythm/move")
def move_lesson_rhythm(
    session_id: str,
    body: RhythmMove,
    auth: Auth = Depends(get_auth),
    db: DBSession = Depends(get_db),
) -> dict:
    session = _get_session_for_auth(db, auth, session_id)
    now = utcnow()
    if session.status != "active" or session.session_kind == "free":
        raise HTTPException(status_code=409, detail="This lesson is closed or has no rhythm")
    try:
        move_rhythm(session, now, body.to)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    db.commit()
    return _rhythm_out(segment_state(session, now))


@router.put("/sessions/{session_id}/rhythm")
def set_lesson_rhythm(
    session_id: str,
    body: RhythmUpdate,
    auth: Auth = Depends(get_auth),
    db: DBSession = Depends(get_db),
) -> dict:
    session = _get_session_for_auth(db, auth, session_id)
    now = utcnow()
    if session.status != "active" or session.session_kind == "free":
        raise HTTPException(status_code=409, detail="This lesson is closed or has no rhythm")
    try:
        set_rhythm(session, now, [part.model_dump() for part in body.parts])
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    db.commit()
    return _rhythm_out(segment_state(session, now))


@router.post("/sessions/{session_id}/cancel")
def cancel_session(
    session_id: str,
    auth: Auth = Depends(get_auth),
    db: DBSession = Depends(get_db),
) -> dict:
    # The learner stops a lesson or a free talk before it ends. It is not counted, not evaluated and not kept in the reports.
    session = _get_session_for_auth(db, auth, session_id)
    get_student_for_auth(db, auth, session.student_id)
    finish_if_due(session, utcnow())
    if session.status != "active":
        db.commit()
        raise HTTPException(status_code=409, detail="This lesson is closed")
    session.status = "cancelled"
    session.ended_at = utcnow()
    session.end_status = "no_evaluation"
    db.commit()
    return {"status": "cancelled"}


@router.post("/sessions/{session_id}/start")
def start_session_clock(
    session_id: str,
    auth: Auth = Depends(get_auth),
    db: DBSession = Depends(get_db),
) -> dict:
    # The clock starts when the learner presses "شروع کنیم", not when the setup card made the session, so
    # waiting in the ready window costs no lesson time. Only a session that has not begun can be started.
    session = _get_session_for_auth(db, auth, session_id)
    get_student_for_auth(db, auth, session.student_id)
    if session.status != "active":
        raise HTTPException(status_code=409, detail="This lesson is closed")
    if session.messages:
        raise HTTPException(status_code=409, detail="This lesson has already started")
    now = utcnow()
    if session.duration_minutes:
        session.started_at = now
        session.ends_at = now + timedelta(minutes=session.duration_minutes)
    if session.session_kind != "free":
        start_rhythm(db, session, now)
    db.commit()
    return _session_out(session, now)


@router.get("/sessions/{session_id}/summary")
def lesson_summary(session_id: str, auth: Auth = Depends(get_auth), db: DBSession = Depends(get_db)) -> dict:
    # The end-of-lesson page (section 15.5): the summary, the five criteria and the phrases of this lesson.
    session = _get_session_for_auth(db, auth, session_id)
    if session.end_status != "evaluated":
        return {"end_status": session.end_status}
    logs = db.query(SessionLogEntry).filter(SessionLogEntry.session_id == session.id, SessionLogEntry.kind == "phrase").all()
    phrase_ids = [int(log.key) for log in logs]
    texts = {item.id: item.text for item in db.query(PhraseItem).filter(PhraseItem.id.in_(phrase_ids)).all()} if phrase_ids else {}
    return {
        "end_status": session.end_status,
        "summary": session.evaluation or "",
        "criteria": {
            "range": session.eval_range,
            "accuracy": session.eval_accuracy,
            "fluency": session.eval_fluency,
            "interaction": session.eval_interaction,
            "coherence": session.eval_coherence,
        },
        "phrases": [{"text": texts.get(int(log.key), ""), "status": log.detail} for log in logs if int(log.key) in texts],
    }


@router.post("/sessions/{session_id}/continue")
def continue_lesson(session_id: str, auth: Auth = Depends(get_auth), db: DBSession = Depends(get_db)) -> dict:
    # The time of a lesson ran out and the learner chose to go on without a time limit (section 15.5).
    session = _get_session_for_auth(db, auth, session_id)
    now = utcnow()
    # The page's countdown can reach zero before the server time does, so a running session is accepted too.
    # Only a session that was already evaluated cannot go on.
    if session.status not in ("active", "completed") or session.end_status in ("evaluated", "no_evaluation"):
        raise HTTPException(status_code=409, detail="This lesson cannot continue")
    student = db.get(Student, session.student_id)
    owner = db.get(Guardian, student.self_owner_id) if student.self_owner_id else None
    activate_due_reservations(db, owner)
    if owner is not None:
        require_plan(owner)
    session.status = "active"
    session.ended_at = None
    session.ends_at = now + timedelta(hours=24)
    db.commit()
    return _session_out(session, now)


@router.post("/sessions/{session_id}/end")
def end_session(session_id: str, auth: Auth = Depends(get_auth), db: DBSession = Depends(get_db)) -> dict:
    session = _get_session_for_auth(db, auth, session_id)
    now = utcnow()
    if session.status == "active":
        finish_session(session, now)
    db.commit()
    # Score the lesson now, so the learner sees it at once. If the model cannot be reached, the score is made later.
    try:
        finish_partner_session(db, session, force=True)
    except Exception:
        db.rollback()
    return _session_out(session, now)


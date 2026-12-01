import re
from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field
from sqlalchemy import func
from sqlalchemy.orm import Session as DBSession

from backend.services.learning.skill_levels import levels_out
from backend.routes.admin.admin import require_admin
from backend.config import settings
from backend.conversation.service import prompt_ttl_seconds
from backend.services.integrations.ai_models import CHAT_MODELS
from backend.database.connection import get_db
from backend.routes.learning.learning_aids import _progress_out
from backend.database.models import (
    ConsultRequest,
    PlacementQuestion,
    WebSession,
    CooperationRequest,
    Guardian,
    LearnerDetails,
    Payment,
    SelfTest,
    Student,
    Tenant,
    TutorSession,
    Usage,
    utcnow,
)
from backend.services.partner.partner_settings import partner_value, save_settings as save_partner_settings, settings_view
from backend.database.models import ContentItem, LearnerError, LearnerMemoryVersion, LearnerPhrase, PhraseItem, PhraseReview
from backend.services.learning.content_library import add_item as add_content_item
from backend.services.partner.partner_end import reprocess as reprocess_session_end
from backend.services.partner.partner_levels import CRITERION_COLUMNS
from backend.services.partner.partner_notebook import current_notebook, notebook_problems, save_notebook
from backend.services.partner.partner_output import REGISTERS
from backend.services.partner.partner_policy import LEVEL_CODES, policy_table
from backend.services.partner.partner_prompt import CORE_RULES
from backend.services.partner.phrase_library import add_phrase
from backend.services.partner.partner_selftest import reprocess_test
from backend.services.partner.partner_prompt import build_parts
from backend.services.learning.evaluation import past_evaluations
from backend.services.learning.learner_details import details_out
from backend.services.settings.settings_store import (
    AI_API_KEY_KEY,
    AI_BASE_URL_KEY,
    AI_MODEL_KEY,
    AI_PROVIDER_KEY,
    CONTACT_EMAIL_KEY,
    CONTACT_PHONE_KEY,
    DEFAULT_AI_BASE_URL,
    DEFAULT_AI_MODEL,
    DEFAULT_AI_PROVIDER,
    DEFAULT_PAYMENT_PROVIDER,
    DEFAULT_PRICE_INPUT,
    DEFAULT_PRICE_OUTPUT,
    DEFAULT_SMS_TEMPLATE,
    PAYMENT_PROVIDER_KEY,
    PRICE_INPUT_KEY,
    PRICE_OUTPUT_KEY,
    PROMPT_TOKEN_TTL_KEY,
    SMS_API_KEY_KEY,
    SMS_PROVIDER_KEY,
    SMS_TEMPLATE_KEY,
    ZARINPAL_MERCHANT_KEY,
    get_setting,
    set_setting,
)
from backend.services.integrations.sms import sms_provider_for
from backend.services.billing.metering import session_usage
from backend.services.billing.payments import has_active_plan

# Everything the operator panel needs that is not part of the lesson itself.
router = APIRouter(prefix="/admin/api", dependencies=[Depends(require_admin)])



@router.get("/overview")
def overview(db: DBSession = Depends(get_db)) -> dict:
    def count_by(column) -> dict:
        return {value: n for value, n in db.query(column, func.count()).group_by(column).all()}

    tenants = db.query(Tenant).all()
    return {
        "users": {"adults": db.query(Guardian).count(), "learners": db.query(Student).count()},
        "active_plans": sum(1 for g in db.query(Guardian).all() if has_active_plan(g)),
        "payments": count_by(Payment.status),
        "consults": count_by(ConsultRequest.status),
        "cooperations": count_by(CooperationRequest.status),
        "lessons": {"total": db.query(TutorSession).count(), "completed": db.query(TutorSession).filter(TutorSession.status == "completed").count()},
        "self_tests": db.query(SelfTest).count(),
        "tokens": [
            {
                "tenant": t.name,
                "quota": t.quota_tokens,
                "used": t.used_tokens,
                "remaining": max(0, t.quota_tokens - t.used_tokens),
                "percent_used": round(100 * t.used_tokens / t.quota_tokens, 1) if t.quota_tokens else 0.0,
                "expires_at": t.expires_at.isoformat() if t.expires_at else None,
            }
            for t in tenants
        ],
        "usage_rows": db.query(Usage).count(),
    }


@router.get("/settings")
def read_settings(db: DBSession = Depends(get_db)) -> dict:
    return {
        "conversation_prompt_ttl_seconds": prompt_ttl_seconds(db),
        "contact_phone": get_setting(db, CONTACT_PHONE_KEY),
        "contact_email": get_setting(db, CONTACT_EMAIL_KEY),
    }


class SettingsUpdate(BaseModel):
    conversation_prompt_ttl_seconds: int | None = Field(default=None, ge=60, le=86400)
    # None means "leave as it is". An empty string clears the value, so the details are hidden.
    contact_phone: str | None = Field(default=None, max_length=40)
    contact_email: str | None = Field(default=None, max_length=120)


@router.post("/settings")
def save_settings(body: SettingsUpdate, db: DBSession = Depends(get_db)) -> dict:
    if body.conversation_prompt_ttl_seconds is not None:
        set_setting(db, PROMPT_TOKEN_TTL_KEY, str(body.conversation_prompt_ttl_seconds))
    if body.contact_phone is not None:
        set_setting(db, CONTACT_PHONE_KEY, body.contact_phone.strip())
    if body.contact_email is not None:
        set_setting(db, CONTACT_EMAIL_KEY, body.contact_email.strip())
    db.commit()
    return {"ok": True}


def _mask(value: str) -> str:
    # Only the last four characters are shown, so the administrator can tell which key is stored.
    return f"••••{value[-4:]}" if len(value) > 4 else ("••••" if value else "")


@router.get("/connections")
def read_connections(db: DBSession = Depends(get_db)) -> dict:
    # Keys are returned masked. The panel never sends a full key back to the browser.
    sms_key = get_setting(db, SMS_API_KEY_KEY)
    merchant = get_setting(db, ZARINPAL_MERCHANT_KEY)
    ai_key = get_setting(db, AI_API_KEY_KEY)
    provider = get_setting(db, AI_PROVIDER_KEY, DEFAULT_AI_PROVIDER)
    # The site address is not editable here. It comes from BASE_URL in the environment, so every link and the payment return agree.
    site = settings.public_base_url
    return {
        "sms_provider": sms_provider_for(db),
        "sms_api_key_masked": _mask(sms_key),
        "sms_api_key_set": bool(sms_key),
        "sms_otp_template": get_setting(db, SMS_TEMPLATE_KEY, DEFAULT_SMS_TEMPLATE),
        "payment_provider": get_setting(db, PAYMENT_PROVIDER_KEY, DEFAULT_PAYMENT_PROVIDER),
        "zarinpal_merchant_masked": _mask(merchant),
        "zarinpal_merchant_set": bool(merchant),
        "site_address": site,
        "callback_url": f"{site}/v1/web/billing/zarinpal/callback",
        "ai_provider": provider,
        "ai_base_url": get_setting(db, AI_BASE_URL_KEY, DEFAULT_AI_BASE_URL),
        "ai_model": get_setting(db, AI_MODEL_KEY, DEFAULT_AI_MODEL if provider != "openai" else ""),
        "ai_model_catalog": CHAT_MODELS,
        "ai_api_key_set": bool(ai_key),
        "ai_api_key_masked": _mask(ai_key),
        "price_input_per_mtok": get_setting(db, PRICE_INPUT_KEY, DEFAULT_PRICE_INPUT),
        "price_output_per_mtok": get_setting(db, PRICE_OUTPUT_KEY, DEFAULT_PRICE_OUTPUT),
    }


class ConnectionsUpdate(BaseModel):
    # None means "leave as it is". An empty string clears a text value.
    sms_provider: str | None = Field(default=None, pattern=r"^(kavenegar|dev)$")
    sms_api_key: str | None = Field(default=None, max_length=200)
    sms_otp_template: str | None = Field(default=None, max_length=60)
    payment_provider: str | None = Field(default=None, pattern=r"^(fake|zarinpal)$")
    zarinpal_merchant_id: str | None = Field(default=None, max_length=100)
    ai_provider: str | None = Field(default=None, pattern=r"^(anthropic|openai)$")
    ai_base_url: str | None = Field(default=None, max_length=200)
    ai_model: str | None = Field(default=None, max_length=120)
    ai_api_key: str | None = Field(default=None, max_length=300)
    price_input_per_mtok: float | None = Field(default=None, ge=0, le=1000)
    price_output_per_mtok: float | None = Field(default=None, ge=0, le=1000)


@router.post("/connections")
def save_connections(body: ConnectionsUpdate, db: DBSession = Depends(get_db)) -> dict:
    if body.sms_provider == "dev" and settings.environment == "production":
        raise HTTPException(status_code=400, detail="The development SMS sender cannot be used in production")
    if body.sms_provider is not None:
        set_setting(db, SMS_PROVIDER_KEY, body.sms_provider)
    if body.sms_api_key is not None and body.sms_api_key.strip():
        set_setting(db, SMS_API_KEY_KEY, body.sms_api_key.strip())
    if body.sms_otp_template is not None:
        set_setting(db, SMS_TEMPLATE_KEY, body.sms_otp_template.strip())
    if body.payment_provider is not None:
        set_setting(db, PAYMENT_PROVIDER_KEY, body.payment_provider)
    if body.zarinpal_merchant_id is not None and body.zarinpal_merchant_id.strip():
        set_setting(db, ZARINPAL_MERCHANT_KEY, body.zarinpal_merchant_id.strip())
    if body.ai_provider is not None:
        set_setting(db, AI_PROVIDER_KEY, body.ai_provider)
    if body.ai_base_url is not None:
        base = body.ai_base_url.strip().rstrip("/")
        if base and not re.fullmatch(r"https?://[^\s]+", base):
            raise HTTPException(status_code=400, detail="The AI address must start with http:// or https://")
        set_setting(db, AI_BASE_URL_KEY, base)
    if body.ai_model is not None:
        set_setting(db, AI_MODEL_KEY, body.ai_model.strip())
    if body.ai_api_key is not None and body.ai_api_key.strip():
        set_setting(db, AI_API_KEY_KEY, body.ai_api_key.strip())
    if body.price_input_per_mtok is not None:
        set_setting(db, PRICE_INPUT_KEY, str(body.price_input_per_mtok))
    if body.price_output_per_mtok is not None:
        set_setting(db, PRICE_OUTPUT_KEY, str(body.price_output_per_mtok))
    db.commit()
    return {"ok": True}


class PartnerSettingsUpdate(BaseModel):
    # Only the keys sent are changed. Every value is checked before anything is saved.
    values: dict[str, str] = Field(default_factory=dict, max_length=40)


@router.get("/partner-settings")
def read_partner_settings(db: DBSession = Depends(get_db)) -> list[dict]:
    return settings_view(db)


@router.post("/partner-settings")
def save_partner_settings_api(body: PartnerSettingsUpdate, db: DBSession = Depends(get_db)) -> list[dict]:
    try:
        save_partner_settings(db, body.values)
    except ValueError as error:
        db.rollback()
        raise HTTPException(status_code=400, detail=str(error)) from error
    db.commit()
    return settings_view(db)


class PartnerCriteriaUpdate(BaseModel):
    # Keys are the summary names: range, accuracy, fluency, interaction, coherence.
    values: dict[str, str] = Field(default_factory=dict, max_length=5)


class PartnerNotebookUpdate(BaseModel):
    text: str = Field(min_length=1, max_length=20000)


class PartnerRevertUpdate(BaseModel):
    version_id: int


class PhraseReviewUpdate(BaseModel):
    action: str = Field(pattern=r"^(add|dismiss)$")
    level: str | None = Field(default=None, max_length=2)
    tone: str | None = Field(default=None, max_length=12)


def _learner_or_404(db: DBSession, student_id: str) -> Student:
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="Learner not found")
    return student


@router.get("/learners/{student_id}/partner")
def read_learner_partner(student_id: str, db: DBSession = Depends(get_db)) -> dict:
    # Everything the conversation partner knows about one learner: levels, notebook and its versions, lessons, phrases and errors.
    student = _learner_or_404(db, student_id)
    versions = db.query(LearnerMemoryVersion).filter(LearnerMemoryVersion.student_id == student.id).order_by(LearnerMemoryVersion.id.desc()).limit(20).all()
    lessons = db.query(TutorSession).filter(TutorSession.student_id == student.id).order_by(TutorSession.started_at.desc()).limit(20).all()
    phrases = (
        db.query(LearnerPhrase, PhraseItem)
        .join(PhraseItem, PhraseItem.id == LearnerPhrase.phrase_id)
        .filter(LearnerPhrase.student_id == student.id)
        .all()
    )
    errors = db.query(LearnerError).filter(LearnerError.student_id == student.id).all()
    return {
        "criteria": {key: getattr(student, column) for key, column in CRITERION_COLUMNS.items()},
        "notebook": current_notebook(db, student),
        "max_words": int(partner_value(db, "partner_memory_max_words")),
        "versions": [
            {"id": v.id, "event": v.event, "created_at": v.created_at.isoformat(), "text": v.text} for v in versions
        ],
        "sessions": [
            {
                "id": s.id,
                "started_at": s.started_at.isoformat(),
                "end_status": s.end_status,
                "end_attempts": s.end_attempts,
                "evaluation": s.evaluation or "",
            }
            for s in lessons
        ],
        "phrases": [{"text": item.text, "status": row.status, "clean_sessions": row.clean_sessions} for row, item in phrases],
        "errors": [{"error_type": e.error_type, "count": e.count} for e in errors],
    }


@router.post("/learners/{student_id}/partner/criteria")
def save_learner_criteria(student_id: str, body: PartnerCriteriaUpdate, db: DBSession = Depends(get_db)) -> dict:
    student = _learner_or_404(db, student_id)
    for key, value in body.values.items():
        if key not in CRITERION_COLUMNS or value not in LEVEL_CODES:
            raise HTTPException(status_code=400, detail="Each criterion needs a known name and a level from A1 to C2")
        setattr(student, CRITERION_COLUMNS[key], value)
    db.commit()
    return {"ok": True}


@router.post("/learners/{student_id}/partner/notebook")
def save_learner_notebook(student_id: str, body: PartnerNotebookUpdate, db: DBSession = Depends(get_db)) -> dict:
    student = _learner_or_404(db, student_id)
    text = body.text.strip()
    problems = notebook_problems(text, int(partner_value(db, "partner_memory_max_words")), student.display_name or "")
    if problems:
        raise HTTPException(status_code=400, detail="; ".join(problems))
    save_notebook(db, student, text, "admin_edit", utcnow())
    db.commit()
    return {"ok": True}


@router.post("/learners/{student_id}/partner/notebook/revert")
def revert_learner_notebook(student_id: str, body: PartnerRevertUpdate, db: DBSession = Depends(get_db)) -> dict:
    student = _learner_or_404(db, student_id)
    version = db.get(LearnerMemoryVersion, body.version_id)
    if version is None or version.student_id != student.id:
        raise HTTPException(status_code=404, detail="Version not found")
    save_notebook(db, student, version.text, "revert", utcnow())
    db.commit()
    return {"ok": True}


@router.post("/sessions/{session_id}/reprocess")
def reprocess_lesson(session_id: str, db: DBSession = Depends(get_db)) -> dict:
    session = db.get(TutorSession, session_id)
    if session is None:
        raise HTTPException(status_code=404, detail="Lesson not found")
    return {"end_status": reprocess_session_end(db, session)}


@router.post("/self-tests/{test_id}/reprocess")
def reprocess_self_test(test_id: str, db: DBSession = Depends(get_db)) -> dict:
    # Tries the notebook and level update of one self-test again, when it is waiting or was closed without one.
    test = db.get(SelfTest, test_id)
    if test is None:
        raise HTTPException(status_code=404, detail="Test not found")
    student = db.get(Student, test.student_id)
    return {"partner_status": reprocess_test(db, student, test)}


@router.get("/phrase-review")
def list_phrase_review(db: DBSession = Depends(get_db)) -> list[dict]:
    rows = db.query(PhraseReview).filter(PhraseReview.status == "pending").order_by(PhraseReview.id).all()
    return [
        {"id": r.id, "text": r.text, "situation": r.situation, "register": r.register, "student_id": r.student_id}
        for r in rows
    ]


@router.post("/phrase-review/{review_id}")
def decide_phrase_review(review_id: int, body: PhraseReviewUpdate, db: DBSession = Depends(get_db)) -> dict:
    row = db.get(PhraseReview, review_id)
    if row is None or row.status != "pending":
        raise HTTPException(status_code=404, detail="Phrase not waiting for review")
    if body.action == "dismiss":
        row.status = "dismissed"
    else:
        if body.level not in LEVEL_CODES:
            raise HTTPException(status_code=400, detail="Choose the level of the phrase")
        register = body.tone if body.tone in REGISTERS else row.register
        if add_phrase(db, row.text, body.level, situation=row.situation, register=register, source="review") is None:
            raise HTTPException(status_code=400, detail="This phrase is already in the library. Dismiss it instead.")
        row.status = "added"
    db.commit()
    return {"ok": True}


class ContentCreate(BaseModel):
    kind: str = Field(max_length=12)
    level: str = Field(max_length=4)
    title: str = Field(min_length=1, max_length=120)
    text: str = Field(min_length=1, max_length=6000)
    source: str = Field(min_length=1, max_length=200)
    licence: str = Field(min_length=1, max_length=120)


class ContentActive(BaseModel):
    active: bool


@router.get("/content")
def list_content(db: DBSession = Depends(get_db)) -> list[dict]:
    rows = db.query(ContentItem).order_by(ContentItem.id.desc()).all()
    return [
        {"id": r.id, "kind": r.kind, "level": r.level, "title": r.title, "source": r.source, "licence": r.licence, "active": r.active}
        for r in rows
    ]


@router.post("/content", status_code=201)
def add_content(body: ContentCreate, db: DBSession = Depends(get_db)) -> dict:
    try:
        item = add_content_item(db, body.kind, body.level, body.title, body.text, body.source, body.licence)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    db.commit()
    return {"id": item.id}


@router.post("/content/{item_id}/active")
def set_content_active(item_id: int, body: ContentActive, db: DBSession = Depends(get_db)) -> dict:
    item = db.get(ContentItem, item_id)
    if item is None:
        raise HTTPException(status_code=404, detail="Content not found")
    item.active = body.active
    db.commit()
    return {"ok": True}


@router.get("/partner-fixed-rules")
def read_partner_fixed_rules() -> dict:
    # The core rules are fixed in the code. The panel shows them and cannot change them (section 5.1).
    return {"text": CORE_RULES}


@router.get("/partner-policy")
def read_partner_policy(db: DBSession = Depends(get_db)) -> list[dict]:
    # The level policy as it is now: the defaults with the administrator's lines written over them.
    table = policy_table(partner_value(db, "partner_level_policy"))
    return [{"level": level, **table[level]} for level in LEVEL_CODES]


@router.get("/partner-prompt")
def preview_partner_prompt(student_id: str, mode: str = "conversation", db: DBSession = Depends(get_db)) -> dict:
    # Read only. Shows each part of the partner prompt for one learner, with where the part comes from.
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="Learner not found")
    try:
        parts = build_parts(db, student, mode)
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error)) from error
    return {"parts": [{"name": part.name, "source": part.source, "text": part.text} for part in parts]}


@router.get("/learners")
def list_learners(db: DBSession = Depends(get_db)) -> list[dict]:
    # Every learner, so the panel can pick any of them by name.
    students = db.query(Student).order_by(Student.display_name).all()
    guardians = {g.id: g.full_name for g in db.query(Guardian).all()}
    return [
        {
            "id": s.id,
            "name": s.display_name or s.username or "—",
            "parent": guardians.get(s.self_owner_id, ""),
        }
        for s in students
    ]


def _lesson_rows(db: DBSession, student: Student) -> list[dict]:
    # Each lesson with its score, and the tokens and cost its replies used.
    lessons = (
        db.query(TutorSession)
        .filter(TutorSession.student_id == student.id)
        .order_by(TutorSession.started_at.desc())
        .limit(20)
        .all()
    )
    return [
        {
            "id": s.id,
            "started_at": s.started_at.isoformat(),
            "status": s.status,
            "score": s.score,
            **session_usage(db, s.id),
        }
        for s in lessons
    ]


@router.get("/learners/{student_id}")
def learner_detail(student_id: str, db: DBSession = Depends(get_db)) -> dict:
    student = db.get(Student, student_id)
    if student is None:
        raise HTTPException(status_code=404, detail="Not found")
    tests = db.query(SelfTest).filter(SelfTest.student_id == student.id).order_by(SelfTest.created_at.desc()).limit(20).all()
    return {
        "id": student.id,
        "display_name": student.display_name,
        "username": student.username,
        "age_band": student.age_band,
        "levels": levels_out(student),
        "details": details_out(db.get(LearnerDetails, student.id)),
        "progress": _progress_out(db, student),
        "evaluations": past_evaluations(db, student.id, limit=10),
        "self_tests": [{"id": t.id, "kind": t.kind, "skill": t.skill, "status": t.status, "result": t.result} for t in tests],
        "sessions": _lesson_rows(db, student),
    }


@router.get("/sessions")
def active_sessions(db: DBSession = Depends(get_db)) -> list[dict]:
    # Sign-ins that are still valid, grouped by the person. Each person has one entry with the list of their sign-ins.
    cutoff = utcnow() - timedelta(seconds=settings.web_session_ttl_seconds)
    rows = (
        db.query(WebSession)
        .filter(WebSession.revoked_at.is_(None), WebSession.created_at >= cutoff)
        .order_by(WebSession.created_at.desc())
        .limit(2000)
        .all()
    )
    groups: dict[tuple[str, str], dict] = {}
    for row in rows:
        key = (row.role, row.subject_id)
        if key not in groups:
            if row.role == "guardian":
                person = db.get(Guardian, row.subject_id)
                name, contact = (person.full_name, person.phone) if person else ("", "")
            else:
                person = db.get(Student, row.subject_id)
                name, contact = (person.display_name, "پروفایل یادگیری خود بزرگسال") if person else ("", "")
            groups[key] = {"role": row.role, "subject_id": row.subject_id, "name": name, "contact": contact, "sessions": []}
        groups[key]["sessions"].append(
            {"id": row.id, "started_at": row.created_at.isoformat(), "user_agent": row.user_agent, "ip": row.ip}
        )
    return list(groups.values())


class SessionRevoke(BaseModel):
    ids: list[str] = Field(min_length=1, max_length=500)


@router.post("/sessions/revoke")
def revoke_sessions(body: SessionRevoke, db: DBSession = Depends(get_db)) -> dict:
    # Ends the chosen sign-ins. Those devices must sign in again.
    count = (
        db.query(WebSession)
        .filter(WebSession.id.in_(body.ids), WebSession.revoked_at.is_(None))
        .update({"revoked_at": utcnow()}, synchronize_session=False)
    )
    db.commit()
    return {"revoked": count}


class PlacementQuestionIn(BaseModel):
    skill: str = Field(pattern=r"^(reading|grammar|listening)$")
    level: str = Field(pattern=r"^(A1|A2|B1|B2|C1)$")
    text: str = Field(min_length=1, max_length=1000)
    options: list[str] = Field(min_length=2, max_length=6)
    answer: int = Field(ge=0, le=5)
    audio_text: str = Field(default="", max_length=1000)
    active: bool = True


def _question_out(q: PlacementQuestion) -> dict:
    import json as _json

    return {
        "id": q.id,
        "skill": q.skill,
        "level": q.level,
        "text": q.text,
        "options": _json.loads(q.options),
        "answer": q.answer,
        "audio_text": q.audio_text or "",
        "active": bool(q.active),
    }


@router.get("/placement-questions")
def list_placement_questions(db: DBSession = Depends(get_db)) -> list[dict]:
    rows = db.query(PlacementQuestion).order_by(PlacementQuestion.skill, PlacementQuestion.level, PlacementQuestion.id).all()
    return [_question_out(q) for q in rows]


@router.post("/placement-questions", status_code=201)
def add_placement_question(body: PlacementQuestionIn, db: DBSession = Depends(get_db)) -> dict:
    import json as _json

    if body.answer >= len(body.options):
        raise HTTPException(status_code=400, detail="The correct answer must be one of the options")
    q = PlacementQuestion(skill=body.skill, level=body.level, text=body.text.strip(), options=_json.dumps(body.options),
                          answer=body.answer, audio_text=body.audio_text.strip(), active=body.active)
    db.add(q)
    db.commit()
    return _question_out(q)


@router.post("/placement-questions/{question_id}")
def update_placement_question(question_id: int, body: PlacementQuestionIn, db: DBSession = Depends(get_db)) -> dict:
    import json as _json

    q = db.get(PlacementQuestion, question_id)
    if q is None:
        raise HTTPException(status_code=404, detail="Not found")
    if body.answer >= len(body.options):
        raise HTTPException(status_code=400, detail="The correct answer must be one of the options")
    q.skill, q.level, q.text = body.skill, body.level, body.text.strip()
    q.options, q.answer = _json.dumps(body.options), body.answer
    q.audio_text, q.active = body.audio_text.strip(), body.active
    db.commit()
    return _question_out(q)



from datetime import timedelta

from fastapi import APIRouter, Cookie, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session as DBSession

from backend.base import cookie_path
from backend.config import settings
from backend.database.connection import get_db
from backend.database.models import Consent, Guardian, Student, VoiceSample, WebSession, utcnow
from backend.schemas import AccentChoice, OtpLogin, OtpRequest, PasswordReset, SignUpCreate, UserLogin
from backend.security import WEB_COOKIE, read_web_session, session_is_current
from backend.services.accounts.web_sessions import start_web_session
from backend.services.learning.learner import get_accent, set_accent, set_learner_profile
from backend.services.accounts.otp import check_code, development_code, normalize_phone, request_code
from backend.services.accounts.passwords import hash_password, verify_password
from backend.services.accounts.referrals import new_code, referral_summary
from backend.services.partner.partner_budget import remaining_percent, warnings as budget_warnings
from backend.services.billing.payments import (
    activate_due_reservations,
    extra_tokens_left,
    has_active_plan,
    last_confirmed_payment,
    period_is_open,
    plan_days_left,
    plan_of_payment,
    plan_tokens_left,
    require_plan,
    tokens_left,
)
from backend.services.partner.partner_settings import partner_value
from backend.services.accounts.tenants import platform_tenant

# Sign-in endpoints for the website. They set an HttpOnly cookie, so the browser never holds an API key.
# Adults sign in with a mobile number and a password. Forgotten passwords are reset with an SMS code.
router = APIRouter(prefix="/web")

WRONG_LOGIN = "Wrong phone number or password"
# The same answer for a wrong code, an expired code and a number with no account, so the form reveals nothing.
WRONG_CODE = "Invalid or expired code. Request a new one"
MAX_PASSWORD_FAILURES = 5
PASSWORD_LOCK_MINUTES = 15


def _set_session_cookie(response: Response, token: str) -> None:
    response.set_cookie(
        WEB_COOKIE,
        token,
        max_age=settings.web_session_ttl_seconds,
        httponly=True,
        samesite="lax",
        secure=settings.environment == "production",
        path=cookie_path(),
    )


def _guardian_from_cookie(db: DBSession, token: str | None) -> Guardian:
    payload = read_web_session(token) if token else None
    guardian = db.get(Guardian, payload["sid"]) if payload and payload["role"] == "guardian" else None
    if not session_is_current(payload or {}, guardian, db):
        raise HTTPException(status_code=401, detail="Please sign in")
    return guardian


def _self_profile(db: DBSession, guardian: Guardian) -> Student | None:
    return db.query(Student).filter(Student.self_owner_id == guardian.id).first()


def _adult_out(guardian: Guardian) -> dict:
    return {"role": "student", "name": guardian.full_name}


def _set_adult_cookie(response: Response, guardian: Guardian, db: DBSession, request: Request) -> None:
    token = start_web_session(db, request, "guardian", guardian.id, guardian.tenant_id, guardian.session_version)
    _set_session_cookie(response, token)


@router.post("/user/otp/request")
def request_otp(body: OtpRequest, request: Request, db: DBSession = Depends(get_db)) -> dict:
    phone = normalize_phone(body.phone)
    if phone is None:
        raise HTTPException(status_code=400, detail="Enter a valid mobile number")
    exists = db.query(Guardian).filter(Guardian.phone == phone).first() is not None
    if body.purpose == "signup" and exists:
        raise HTTPException(status_code=409, detail="This number is already registered. Sign in instead")
    if body.purpose == "login" and not exists:
        # The sign-in form tells the visitor to sign up, so they know why no code arrived.
        raise HTTPException(status_code=404, detail="This number is not registered. Sign up first")
    if body.purpose == "reset" and not exists:
        # Same answer as a real code, so the reset form does not reveal which numbers have accounts.
        return {"ok": True, "resend_in_seconds": 60, "expires_in_seconds": settings.otp_ttl_seconds}
    ip = request.client.host if request.client else None
    code = request_code(db, phone, ip)
    return {
        "ok": True,
        "resend_in_seconds": 60,
        "expires_in_seconds": settings.otp_ttl_seconds,
        "dev_code": development_code(code, db),
    }


@router.post("/user/signup", status_code=201)
def sign_up(body: SignUpCreate, response: Response, request: Request, db: DBSession = Depends(get_db)) -> dict:
    # Open sign-up: anyone who can receive an SMS on this number can create the adult account. No approval step.
    phone = normalize_phone(body.phone)
    if phone is None:
        raise HTTPException(status_code=400, detail="Enter a valid mobile number")
    if db.query(Guardian).filter(Guardian.phone == phone).first():
        raise HTTPException(status_code=409, detail="This number is already registered. Sign in instead")
    # Adults who sign up here belong to the website's own account. They never borrow a customer's account,
    # so a sign-up does not depend on any customer existing.
    tenant = platform_tenant(db)
    check_code(db, phone, body.code)
    referrer = None
    if body.referral_code and body.referral_code.strip():
        referrer = db.query(Guardian).filter(Guardian.referral_code == body.referral_code.strip().upper()).first()
        if referrer is None:
            raise HTTPException(status_code=400, detail="This referral code is not valid")
    guardian = Guardian(
        tenant_id=tenant.id,
        phone=phone,
        full_name=body.full_name.strip()[:120],
        password_hash=hash_password(body.password),
        referral_code=new_code(db),
        referred_by_id=referrer.id if referrer else None,
    )
    db.add(guardian)
    db.commit()
    db.refresh(guardian)
    _set_adult_cookie(response, guardian, db, request)
    return _adult_out(guardian)


@router.get("/user/referrals")
def my_referrals(zaban_student: str | None = Cookie(default=None), db: DBSession = Depends(get_db)) -> dict:
    # The adult's own code, and who joined with it: names and counts only.
    guardian = _guardian_from_cookie(db, zaban_student)
    return referral_summary(db, guardian)


@router.post("/user/login")
def adult_login(body: UserLogin, response: Response, request: Request, db: DBSession = Depends(get_db)) -> dict:
    phone = normalize_phone(body.phone)
    guardian = db.query(Guardian).filter(Guardian.phone == phone).first() if phone else None
    if guardian is None or guardian.password_hash is None:
        raise HTTPException(status_code=401, detail=WRONG_LOGIN)

    now = utcnow()
    if guardian.suspended:
        raise HTTPException(status_code=403, detail="This account is suspended")
    if guardian.locked_until and guardian.locked_until > now:
        raise HTTPException(status_code=429, detail="Too many wrong passwords. Try again in 15 minutes")
    if not verify_password(body.password, guardian.password_hash):
        guardian.failed_logins += 1
        if guardian.failed_logins >= MAX_PASSWORD_FAILURES:
            guardian.failed_logins = 0
            guardian.locked_until = now + timedelta(minutes=PASSWORD_LOCK_MINUTES)
        db.commit()
        raise HTTPException(status_code=401, detail=WRONG_LOGIN)

    guardian.failed_logins = 0
    guardian.locked_until = None
    return _start_adult_sign_in(response, request, guardian, db)


@router.post("/user/otp/login")
def adult_login_with_code(body: OtpLogin, response: Response, request: Request, db: DBSession = Depends(get_db)) -> dict:
    # Sign-in with the one-time code sent to the adult's mobile. The code is single-use and expires in OTP_TTL_SECONDS.
    phone = normalize_phone(body.phone)
    if phone is None:
        raise HTTPException(status_code=400, detail="Enter a valid mobile number")
    guardian = db.query(Guardian).filter(Guardian.phone == phone).first()
    if guardian is None:
        raise HTTPException(status_code=401, detail=WRONG_CODE)

    check_code(db, phone, body.code)
    if guardian.suspended:
        raise HTTPException(status_code=403, detail="This account is suspended")
    guardian.failed_logins = 0
    guardian.locked_until = None
    return _start_adult_sign_in(response, request, guardian, db)


def _start_adult_sign_in(response: Response, request: Request, guardian: Guardian, db: DBSession) -> dict:
    # One sign-in per account: a new sign-in ends the older ones on other devices, the adult's and their own learning.
    guardian.session_version += 1
    self_profile = _self_profile(db, guardian)
    if self_profile:
        self_profile.session_version += 1
    # Every recorded sign-in of this adult and of their learner profile ends too.
    subject_ids = [guardian.id] + ([self_profile.id] if self_profile else [])
    db.query(WebSession).filter(WebSession.subject_id.in_(subject_ids), WebSession.revoked_at.is_(None)).update(
        {"revoked_at": utcnow()}, synchronize_session=False
    )
    db.commit()
    _set_adult_cookie(response, guardian, db, request)
    return _adult_out(guardian)


@router.post("/user/password/reset")
def reset_password(body: PasswordReset, db: DBSession = Depends(get_db)) -> dict:
    phone = normalize_phone(body.phone)
    guardian = db.query(Guardian).filter(Guardian.phone == phone).first() if phone else None
    if guardian is None:
        raise HTTPException(status_code=401, detail="Invalid or expired code. Request a new one")
    check_code(db, phone, body.code)
    guardian.password_hash = hash_password(body.password)
    # A new password ends every older sign-in for this adult, and clears any lock.
    guardian.session_version += 1
    guardian.failed_logins = 0
    guardian.locked_until = None
    db.commit()
    return {"ok": True}


@router.post("/user/self")
def start_own_learning(
    zaban_student: str | None = Cookie(default=None),
    db: DBSession = Depends(get_db),
) -> dict:
    # An adult who wants to learn for themself gets one learner profile. Only that adult can see its reports.
    guardian = _guardian_from_cookie(db, zaban_student)
    require_plan(guardian)
    student = _self_profile(db, guardian)
    if student is None:
        student = Student(
            tenant_id=guardian.tenant_id,
            external_user_id=f"self-{guardian.id}",
            display_name=guardian.full_name,
            self_owner_id=guardian.id,
            age_band="adult",
        )
        db.add(student)
        db.commit()
        db.refresh(student)
        # The adult agrees to their own lessons when the profile is created, so no parent consent is needed.
        db.add(Consent(student_id=student.id, text_version="self-v1"))
        # The goal the adult chose at sign-up becomes the learner's motivation for lessons.
        set_learner_profile(db, student.id, motivation=guardian.goal or "")
        db.commit()

    return {"role": "student", "name": student.display_name, "id": student.id}


@router.post("/user/logout-all")
def logout_everywhere(
    response: Response,
    zaban_student: str | None = Cookie(default=None),
    db: DBSession = Depends(get_db),
) -> dict:
    # Invalidates every sign-in for this adult and for their own learner profile.
    guardian = _guardian_from_cookie(db, zaban_student)
    guardian.session_version += 1
    self_profile = _self_profile(db, guardian)
    if self_profile:
        self_profile.session_version += 1
    # Every recorded sign-in of this adult and of their learner profile ends too.
    subject_ids = [guardian.id] + ([self_profile.id] if self_profile else [])
    db.query(WebSession).filter(WebSession.subject_id.in_(subject_ids), WebSession.revoked_at.is_(None)).update(
        {"revoked_at": utcnow()}, synchronize_session=False
    )
    db.commit()
    response.delete_cookie(WEB_COOKIE, path=cookie_path())
    return {"ok": True}


@router.post("/logout")
def logout(
    response: Response,
    zaban_student: str | None = Cookie(default=None),
    db: DBSession = Depends(get_db),
) -> dict:
    # Ends this device's sign-in, so the same cookie cannot be used again.
    payload = read_web_session(zaban_student) if zaban_student else None
    row = db.get(WebSession, payload.get("j") or "") if payload else None
    if row is not None and row.revoked_at is None:
        row.revoked_at = utcnow()
        db.commit()
    response.delete_cookie(WEB_COOKIE, path=cookie_path())
    return {"ok": True}


def _student_from_cookie(db: DBSession, token: str | None) -> Student:
    # The learner is the signed-in adult's own learning profile. It is created by POST /web/user/self.
    guardian = _guardian_from_cookie(db, token)
    student = _self_profile(db, guardian)
    if student is None:
        raise HTTPException(status_code=404, detail="Start your own learning first")
    return student


@router.get("/student/voice-samples")
def list_voice_samples(zaban_student: str | None = Cookie(default=None), db: DBSession = Depends(get_db)) -> list[dict]:
    _student_from_cookie(db, zaban_student)
    rows = db.query(VoiceSample).order_by(VoiceSample.created_at.desc()).all()
    return [{"id": s.id, "name": s.name, "accent": s.accent} for s in rows]


@router.get("/student/voice-samples/{sample_id}/audio")
def voice_sample_audio(
    sample_id: str,
    zaban_student: str | None = Cookie(default=None),
    db: DBSession = Depends(get_db),
) -> Response:
    _student_from_cookie(db, zaban_student)
    sample = db.get(VoiceSample, sample_id)
    if sample is None:
        raise HTTPException(status_code=404, detail="Not found")
    return Response(content=sample.data, media_type=sample.mime, headers={"Cache-Control": "private, max-age=3600"})


@router.get("/student/accent")
def read_accent(zaban_student: str | None = Cookie(default=None), db: DBSession = Depends(get_db)) -> dict:
    student = _student_from_cookie(db, zaban_student)
    return {"accent": get_accent(db, student.id)}


@router.post("/student/accent")
def choose_accent(
    body: AccentChoice,
    zaban_student: str | None = Cookie(default=None),
    db: DBSession = Depends(get_db),
) -> dict:
    student = _student_from_cookie(db, zaban_student)
    set_accent(db, student.id, body.accent)
    db.commit()
    return {"accent": body.accent}


@router.get("/student/plan-status")
def plan_status(
    zaban_student: str | None = Cookie(default=None),
    db: DBSession = Depends(get_db),
) -> dict:
    # What the learner sees at the top of the learner page: no plan, a plan that ended, tokens used up,
    # tokens left below an administrator's threshold, or a plan close to its end date.
    guardian = _guardian_from_cookie(db, zaban_student)
    activate_due_reservations(db, guardian)
    now = utcnow()
    active = has_active_plan(guardian)
    alerts = []
    if not active:
        if period_is_open(guardian):
            # The period is still running but every token is spent; bought tokens are the way to go on.
            alerts.append({"kind": "tokens_used"})
        elif guardian.plan_expires_at is not None:
            alerts.append({"kind": "expired"})
        else:
            alerts.append({"kind": "no_plan"})
    else:
        alerts = budget_warnings(db, guardian, now)
    return {
        "has_active_plan": active,
        "tokens_remaining_percent": remaining_percent(guardian) if tokens_left(guardian) > 0 or guardian.plan_token_allowance else None,
        "plan_tokens_left": plan_tokens_left(guardian),
        "extra_tokens_left": extra_tokens_left(guardian),
        "expires_at": guardian.plan_expires_at.isoformat() if guardian.plan_expires_at else None,
        "alerts": alerts,
    }


@router.get("/me")
def me(
    zaban_student: str | None = Cookie(default=None),
    db: DBSession = Depends(get_db),
) -> dict:
    guardian = _guardian_from_cookie(db, zaban_student)
    activate_due_reservations(db, guardian)
    self_profile = _self_profile(db, guardian)
    plan = plan_of_payment(db, last_confirmed_payment(db, guardian))
    # The badge uses the administrator's own warning window, so the panel stays the one place that sets it.
    try:
        plan_warn_days = max(0, int(partner_value(db, "partner_expiry_warn_days")))
    except ValueError:
        plan_warn_days = 0
    return {
        "role": "student",
        "name": guardian.full_name,
        "id": self_profile.id if self_profile else None,
        "has_own_learning": self_profile is not None,
        "has_active_plan": has_active_plan(guardian),
        # The header badge and its dialog read these: the period, the days left, and the plan the adult is on.
        "period_open": period_is_open(guardian),
        "plan_expires_at": guardian.plan_expires_at.isoformat() if guardian.plan_expires_at else None,
        "days_left": plan_days_left(guardian),
        "plan_warn_days": plan_warn_days,
        "plan_name": plan.name if plan else None,
        "plan_name_en": (plan.name_en or plan.name) if plan else None,
        "plan_tokens_left": plan_tokens_left(guardian),
        "extra_tokens_left": extra_tokens_left(guardian),
        # How many adults chose this adult as their teacher. The header shows "My students" from one.
        "students": db.query(Guardian).filter(Guardian.teacher_id == guardian.id).count(),
    }


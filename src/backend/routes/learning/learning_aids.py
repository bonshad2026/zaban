from fastapi import APIRouter, Cookie, Depends, HTTPException, Query, Response
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session as DBSession

from backend.database.connection import get_db
from backend.database.models import (
    BillingPlan,
    HelpContent,
    LearnerDetails,
    Payment,
    Plan,
    SelfTest,
    SelfTestMessage,
    Student,
    TutorSession,
)
from backend.schemas import DetailsUpdate, SelfTestAnswer, SelfTestCreate
from backend.services.learning.skill_levels import levels_out, speaking_level
from backend.services.learning.learner_details import details_out, save_details
from backend.services.learning.curriculum import band_code
from backend.services.learning.help_content import GENDERS, LEVELS, facet_tree, tags_by_content
from backend.services.learning.self_test import answer_test, finish_test, owned_test, start_test
from backend.services.learning.curriculum import covered_topic_ids, path_topics
from backend.database.models import LearnerPhrase, LessonTopic, PhraseItem, TutorSession, utcnow
from backend.services.learning.free_topics import suggest_topic
from backend.services.learning.learner_analysis import ensure_analysis
from backend.routes.accounts.web import _student_from_cookie
from backend.routes.learning.reports import _test_item

# Learner-facing learning aids: the help content library and the self-test ("خودت رو محک بزن").
router = APIRouter(prefix="/web/student")


def _matches(item: HelpContent, student: Student) -> bool:
    # Same rule as the list: the age band must match, and the level too once the learner has one.
    if item.age_band != band_code(student.age_band):
        return False
    return item.level == speaking_level(student)


def _visible_query(db: DBSession, student: Student, category: str | None):
    # What the learner may see: their age band, their level once they have one, and the chosen category.
    query = db.query(HelpContent).filter(HelpContent.age_band == band_code(student.age_band))
    query = query.filter(HelpContent.level == speaking_level(student))
    if category:
        query = query.filter(HelpContent.category == category)
    return query


def _filtered(items: list[HelpContent], tags: dict[str, list], level: str | None, gender: str | None, tag_ids: list[str], needle: str) -> list[HelpContent]:
    # Each chosen filter must match. Content for everyone (no gender) matches every gender filter.
    out = []
    for item in items:
        item_tag_ids = {t.id for t in tags.get(item.id, [])}
        if level and item.level != level:
            continue
        if gender and item.gender not in (None, gender):
            continue
        if any(tag_id not in item_tag_ids for tag_id in tag_ids):
            continue
        if needle and needle not in item.title.lower() and not any(needle in t.label.lower() for t in tags.get(item.id, [])):
            continue
        out.append(item)
    return out


@router.get("/help-content")
def list_help_content(
    category: str | None = None,
    q: str | None = None,
    level: str | None = None,
    gender: str | None = None,
    tag: list[str] = Query(default=[]),
    zaban_student: str | None = Cookie(default=None),
    db: DBSession = Depends(get_db),
) -> list[dict]:
    student = _student_from_cookie(db, zaban_student)
    rows = _visible_query(db, student, category).order_by(HelpContent.created_at.desc()).limit(200).all()
    tags = tags_by_content(db, [item.id for item in rows])
    needle = (q or "").strip().lower()
    out = []
    for item in _filtered(rows, tags, level, gender, tag, needle):
        out.append(
            {
                "id": item.id,
                "title": item.title,
                "category": item.category,
                "level": item.level,
                "tags": [t.label for t in tags.get(item.id, [])],
                "stage": item.stage,
                "url": item.url,
                "mime": item.mime,
                "has_file": item.data is not None,
            }
        )
    return out


@router.get("/help-content/filters")
def help_content_filters(
    category: str | None = None,
    zaban_student: str | None = Cookie(default=None),
    db: DBSession = Depends(get_db),
) -> dict:
    # The choices for the learner's filter dialog. Only values that some visible item has are listed, with the count.
    student = _student_from_cookie(db, zaban_student)
    rows = _visible_query(db, student, category).all()
    tags = tags_by_content(db, [item.id for item in rows])

    def options(pairs: list[tuple[str, str, int]]) -> list[dict]:
        return [{"value": v, "label": label, "count": n} for v, label, n in pairs if n]

    levels = [(lv, lv, sum(1 for i in rows if i.level == lv)) for lv in LEVELS]
    genders = [(g, label, sum(1 for i in rows if i.gender == g)) for g, label in GENDERS.items()]
    counts = {}
    for item_tags in tags.values():
        for t in item_tags:
            counts[t.id] = counts.get(t.id, 0) + 1
    facets = []
    for facet in facet_tree(db):
        pairs = [(t["id"], t["label"], counts.get(t["id"], 0)) for t in facet["tags"]]
        facets.append({"key": f"tag:{facet['id']}", "label": facet["name"], "options": options(pairs)})
    return {
        "level": {"label": "سطح", "options": options(levels)},
        "gender": {"label": "جنسیت", "options": options(genders)},
        "facets": [f for f in facets if f["options"]],
    }


@router.get("/help-content/{item_id}/file")
def help_content_file(
    item_id: str,
    zaban_student: str | None = Cookie(default=None),
    db: DBSession = Depends(get_db),
) -> Response:
    student = _student_from_cookie(db, zaban_student)
    item = db.get(HelpContent, item_id)
    if item is None or item.data is None or not _matches(item, student):
        raise HTTPException(status_code=404, detail="Not found")
    # Served inline for viewing or listening; the browser download button adds the attachment header.
    return Response(content=item.data, media_type=item.mime, headers={"Cache-Control": "private, max-age=3600"})


def _test_out(test: SelfTest, db: DBSession) -> dict:
    messages = (
        db.query(SelfTestMessage).filter(SelfTestMessage.test_id == test.id).order_by(SelfTestMessage.id).all()
    )
    return {
        "id": test.id,
        "kind": test.kind,
        "skill": test.skill,
        "minutes": test.minutes,
        "level": test.level_used,
        "status": test.status,
        "ends_at": test.ends_at.isoformat(),
        "score": test.score,
        "result": test.result,
        # Seconds left for a running test, so the page can count down and close it when the time is up.
        "seconds_left": max(0, int((test.ends_at - utcnow()).total_seconds())) if test.status == "active" else 0,
        "messages": [{"role": m.role, "content": m.content} for m in messages],
    }


@router.get("/self-tests")
def list_self_tests(
    zaban_student: str | None = Cookie(default=None),
    db: DBSession = Depends(get_db),
) -> list[dict]:
    # The learner's earlier tests, newest first, with the evaluation written at the end of each.
    student = _student_from_cookie(db, zaban_student)
    rows = (
        db.query(SelfTest)
        .filter(SelfTest.student_id == student.id, SelfTest.status != "cancelled")
        .order_by(SelfTest.created_at.desc())
        .limit(30)
        .all()
    )
    return [
        {
            "id": t.id,
            "kind": t.kind,
            "skill": t.skill,
            "minutes": t.minutes,
            "level": t.level_used,
            "status": t.status,
            "created_at": t.created_at.isoformat(),
            "score": t.score,
            "result": t.result,
        }
        for t in rows
    ]


@router.post("/self-tests", status_code=201)
def create_self_test(
    body: SelfTestCreate,
    zaban_student: str | None = Cookie(default=None),
    db: DBSession = Depends(get_db),
) -> dict:
    student = _student_from_cookie(db, zaban_student)
    test = start_test(db, student, body.kind, body.skill, body.minutes)
    return _test_out(test, db)


@router.get("/self-tests/{test_id}")
def read_self_test(
    test_id: str,
    zaban_student: str | None = Cookie(default=None),
    db: DBSession = Depends(get_db),
) -> dict:
    student = _student_from_cookie(db, zaban_student)
    return _test_out(owned_test(db, student, test_id), db)


@router.post("/self-tests/{test_id}/messages")
def answer_self_test(
    test_id: str,
    body: SelfTestAnswer,
    zaban_student: str | None = Cookie(default=None),
    db: DBSession = Depends(get_db),
) -> dict:
    student = _student_from_cookie(db, zaban_student)
    test = answer_test(db, student, owned_test(db, student, test_id), body.content)
    return _test_out(test, db)


@router.post("/self-tests/{test_id}/cancel")
def cancel_self_test(
    test_id: str,
    zaban_student: str | None = Cookie(default=None),
    db: DBSession = Depends(get_db),
) -> dict:
    # The learner stops a test before it ends. It is not evaluated and not kept in the list or the reports.
    student = _student_from_cookie(db, zaban_student)
    test = owned_test(db, student, test_id)
    if test.status != "active":
        raise HTTPException(status_code=409, detail="This test is closed")
    test.status = "cancelled"
    test.partner_status = "no_evaluation"
    db.commit()
    return {"status": "cancelled"}


@router.post("/self-tests/{test_id}/finish")
def end_self_test(
    test_id: str,
    zaban_student: str | None = Cookie(default=None),
    db: DBSession = Depends(get_db),
) -> dict:
    student = _student_from_cookie(db, zaban_student)
    test = finish_test(db, student, owned_test(db, student, test_id))
    return _test_out(test, db)


@router.get("/self-tests/{test_id}/report")
def self_test_report(
    test_id: str,
    zaban_student: str | None = Cookie(default=None),
    db: DBSession = Depends(get_db),
) -> dict:
    # The same report item the report list uses, so the page can open the report dialog after the test ends.
    student = _student_from_cookie(db, zaban_student)
    return _test_item(owned_test(db, student, test_id))


# ----- Learner details, level, progress and payments -----

def _minutes_taken(session: TutorSession) -> float | None:
    # How long the lesson really took, in minutes. None while the lesson is still open.
    if session.ended_at is None or session.started_at is None:
        return None
    return round((session.ended_at - session.started_at).total_seconds() / 60, 1)


def _mean(values: list[float]) -> float | None:
    return round(sum(values) / len(values), 1) if values else None


def _progress_out(db: DBSession, student: Student) -> dict:
    # The learner's place in the lesson path. Every lesson is one step. A finished lesson keeps every attempt,
    # so its score and duration are averages over all attempts. Repeating a finished lesson changes those averages
    # and the overall percent, but not the current step.
    completed = (
        db.query(TutorSession)
        .filter(TutorSession.student_id == student.id, TutorSession.status == "completed")
        .order_by(TutorSession.started_at.desc())
        .all()
    )
    scores = [s.score for s in completed if s.score is not None]
    path = path_topics(db, student)
    attempts: dict[str, list[TutorSession]] = {}
    for session in completed:
        record = db.get(LessonTopic, session.id)
        if record is None:
            continue
        attempts.setdefault(record.topic_id, []).append(session)

    lessons = []
    current_found = False
    for index, topic in enumerate(path):
        runs = attempts.get(topic.id, [])
        if runs:
            status = "done"
        elif not current_found:
            status = "current"
            current_found = True
        else:
            status = "upcoming"
        scored = [s.score for s in runs if s.score is not None]
        minutes = [m for m in (_minutes_taken(s) for s in runs) if m is not None]
        lessons.append(
            {
                "item_id": topic.id,
                "position": index,
                "number": index + 1,
                "title": topic.title,
                "goal": topic.goal,
                "image_data": topic.image_data,
                "stage": "برنامه‌ی آموزشی",
                "visits": len(runs),
                "average": _mean(scored),
                "average_minutes": _mean(minutes),
                "done": bool(runs),
                "status": status,
                "repeat": student.repeat_topic_id == topic.id,
                "attempts": [
                    {
                        "id": s.id,
                        "started_at": s.started_at.isoformat(),
                        "minutes": _minutes_taken(s),
                        "score": s.score,
                        "evaluation": s.evaluation,
                    }
                    for s in runs
                ],
            }
        )
    done_count = sum(1 for lesson in lessons if lesson["done"])
    total = len(lessons)
    # Overall percent: each finished lesson counts its average score, each lesson not finished yet counts zero.
    progress_points = sum((lesson["average"] or 0) for lesson in lessons if lesson["done"])
    current = next((lesson["number"] for lesson in lessons if lesson["status"] == "current"), total)
    return {
        "program": {"name": "برنامه‌ی آموزشی", "duration_months": None, "status": "active"} if lessons else None,
        "stages": [],
        "lessons": lessons,
        "revisit_item_id": student.repeat_topic_id,
        "average_score": _mean(scores),
        "position": done_count,
        "current": current,
        "total": total,
        "percent": round(progress_points / total, 1) if total else 0.0,
        "session_number": len(completed) + 1,
        "pace": {"sessions_per_week": None, "expected_week": None},
        "sessions": [
            {"id": s.id, "started_at": s.started_at.isoformat(), "score": s.score, "evaluation": s.evaluation}
            for s in completed[:20]
        ],
    }


class LessonRepeat(BaseModel):
    # One finished topic to play again in the next lesson. None cancels the request.
    item_id: str | None = None


@router.post("/progress/repeat")
def request_repeat(body: LessonRepeat, zaban_student: str | None = Cookie(default=None), db: DBSession = Depends(get_db)) -> dict:
    # The learner can ask to play a finished topic again. Their place in the lesson path does not change.
    student = _student_from_cookie(db, zaban_student)
    if body.item_id is not None and body.item_id not in covered_topic_ids(db, student.id):
        raise HTTPException(status_code=409, detail="Only a finished lesson can be played again")
    student.repeat_topic_id = body.item_id
    db.commit()
    return {"revisit_item_id": student.repeat_topic_id}


@router.get("/details")
def read_details(zaban_student: str | None = Cookie(default=None), db: DBSession = Depends(get_db)) -> dict:
    student = _student_from_cookie(db, zaban_student)
    from backend.services.learning.placement_test import skill_levels

    # The speaking level stays as it is once the first lesson has happened (see set_skill_levels).
    has_lesson = db.query(TutorSession.id).filter(TutorSession.student_id == student.id).first() is not None
    return {
        "details": details_out(db.get(LearnerDetails, student.id)),
        "skill_levels": skill_levels(student),
        "speaking_locked": has_lesson,
    }


class SkillLevelsUpdate(BaseModel):
    # Each skill is optional. Only the skills that are sent change.
    listening: str | None = Field(default=None, pattern=r"^(A1|A2|B1|B2|C1)$")
    reading: str | None = Field(default=None, pattern=r"^(A1|A2|B1|B2|C1)$")
    grammar: str | None = Field(default=None, pattern=r"^(A1|A2|B1|B2|C1)$")
    writing: str | None = Field(default=None, pattern=r"^(A1|A2|B1|B2|C1)$")
    # Speaking is the lowest of the five criteria. Setting it before the first lesson sets all five to the same level.
    speaking: str | None = Field(default=None, pattern=r"^(A1|A2|B1|B2|C1)$")


@router.put("/skill-levels")
def set_skill_levels(
    body: SkillLevelsUpdate,
    zaban_student: str | None = Cookie(default=None),
    db: DBSession = Depends(get_db),
) -> dict:
    from backend.services.learning.placement_test import skill_levels

    student = _student_from_cookie(db, zaban_student)
    columns = {
        "listening": "level_listening",
        "reading": "level_reading",
        "grammar": "level_grammar",
        "writing": "level_writing",
    }
    changes = {key: value for key, value in body.model_dump(exclude_unset=True).items() if value is not None}
    if "speaking" in changes or "writing" in changes:
        # Speaking and writing are chosen once, before the first lesson. After that they change only by tests or the system rule.
        has_lesson = db.query(TutorSession.id).filter(TutorSession.student_id == student.id).first() is not None
        if has_lesson:
            raise HTTPException(status_code=409, detail="The speaking and writing levels can only be chosen before the first lesson")
    if "speaking" in changes:
        # Before the first lesson the five criteria start at the chosen level (section 13.6).
        for criterion in ("level_range", "level_accuracy", "level_fluency", "level_interaction", "level_coherence"):
            setattr(student, criterion, changes["speaking"])
    for key, value in changes.items():
        if key in columns:
            setattr(student, columns[key], value)
    db.commit()
    return {"skill_levels": skill_levels(student)}


@router.put("/details")
def save_my_details(
    body: DetailsUpdate,
    zaban_student: str | None = Cookie(default=None),
    db: DBSession = Depends(get_db),
) -> dict:
    student = _student_from_cookie(db, zaban_student)
    save_details(db, student.id, body.model_dump(exclude_unset=True))
    db.commit()
    return {"details": details_out(db.get(LearnerDetails, student.id))}


def partner_out(db: DBSession, student: Student) -> dict:
    # What the learner sees of the conversation partner: the five speaking criteria (view only) and the phrases with their status.
    rows = (
        db.query(LearnerPhrase, PhraseItem)
        .join(PhraseItem, PhraseItem.id == LearnerPhrase.phrase_id)
        .filter(LearnerPhrase.student_id == student.id)
        .order_by(LearnerPhrase.id)
        .all()
    )
    return {
        # The five skill levels. Speaking is the lowest of its criteria, which are listed in criteria.
        "levels": levels_out(student),
        "criteria": {
            "range": student.level_range,
            "accuracy": student.level_accuracy,
            "fluency": student.level_fluency,
            "interaction": student.level_interaction,
            "coherence": student.level_coherence,
        },
        "phrases": [{"text": item.text, "status": row.status} for row, item in rows],
    }


@router.get("/partner")
def my_partner_progress(zaban_student: str | None = Cookie(default=None), db: DBSession = Depends(get_db)) -> dict:
    student = _student_from_cookie(db, zaban_student)
    return partner_out(db, student)


@router.get("/free-topic")
def free_topic_suggestion(zaban_student: str | None = Cookie(default=None), db: DBSession = Depends(get_db)) -> dict:
    student = _student_from_cookie(db, zaban_student)
    return {"suggestion": suggest_topic(db, student)}


@router.get("/analysis")
def my_analysis(zaban_student: str | None = Cookie(default=None), db: DBSession = Depends(get_db)) -> dict:
    # The newest status analysis of the learner. Earlier versions are kept but not shown yet.
    student = _student_from_cookie(db, zaban_student)
    row = ensure_analysis(db, student)
    return {"text": row.text if row else None, "created_at": row.created_at.isoformat() if row else None}


@router.get("/progress")
def my_progress(zaban_student: str | None = Cookie(default=None), db: DBSession = Depends(get_db)) -> dict:
    student = _student_from_cookie(db, zaban_student)
    return _progress_out(db, student)


@router.get("/payments")
def my_payments(zaban_student: str | None = Cookie(default=None), db: DBSession = Depends(get_db)) -> list[dict]:
    student = _student_from_cookie(db, zaban_student)
    owner = student.self_owner_id
    if owner is None:
        return []
    rows = db.query(Payment).filter(Payment.guardian_id == owner).order_by(Payment.created_at.desc()).all()
    out = []
    for p in rows:
        plan = db.get(BillingPlan, p.plan_id)
        out.append(
            {
                "id": p.id,
                "kind": plan.kind if plan else "plan",
                "plan_name": plan.name if plan else "",
                "plan_name_en": plan.name_en if plan else None,
                "amount_toman": p.amount_toman,
                "status": p.status,
                "created_at": p.created_at.isoformat(),
                "confirmed_at": p.confirmed_at.isoformat() if p.confirmed_at else None,
            }
        )
    return out




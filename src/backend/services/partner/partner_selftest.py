# The conversation partner's part of «خودت رو محک بزن» (docs/partner/conversation-partner.md, sections 4.14, 14.3 and 14.6).
# Every finished test updates the notebook. Speaking and mixed tests also give the five criteria, which take part in the level rule.
# The report and score stay as they are; what is written here is all-or-nothing, like a lesson.
import logging
from datetime import datetime

from sqlalchemy.orm import Session as DBSession

from backend.database.models import Guardian, SelfTest, Student, Tenant, utcnow
from backend.services.partner.partner_end import (
    MAX_ATTEMPTS,
    Calls,
    read_summary_with_retry,
    transcript,
    write_notebook,
)
from backend.services.learning.evaluations import record_evaluation
from backend.services.learning.skill_levels import apply_scored_skill
from backend.services.partner.partner_levels import apply_criteria, recent_evaluations
from backend.services.learning.learner_analysis import update_analysis
from backend.services.partner.partner_notebook import save_notebook
from backend.services.partner.partner_settings import partner_value

CRITERIA_SKILLS = ("speaking", "mixed")
logger = logging.getLogger(__name__)


def _event(test: SelfTest, criteria: dict | None, changes: dict) -> str:
    lines = [f"Self-test on {test.created_at:%Y-%m-%d}, {test.minutes} minutes, kind {test.kind}, skill {test.skill}."]
    if criteria is not None:
        lines.append("Criteria in this test: " + ", ".join(f"{key} {value}" for key, value in criteria.items()) + ".")
        lines.append("Level changes: " + (", ".join(f"{key} {old} to {new}" for key, (old, new) in changes.items()) or "none") + ".")
    lines.append("Score: " + (f"{test.score:.0f}" if test.score is not None else "none"))
    lines.append(f"Report: {test.result or 'none'}")
    return "\n".join(lines)


def run_test_update(db: DBSession, student: Student, test: SelfTest, now: datetime) -> str:
    # Returns the new partner status. A failed run saves nothing and is tried again later, or stops at no_evaluation.
    if test.partner_status == "evaluated":
        return test.partner_status
    attempts = test.partner_attempts + 1
    try:
        owner = db.get(Guardian, student.self_owner_id) if student.self_owner_id else None
        calls = Calls(db, db.get(Tenant, student.tenant_id), test.id)
        criteria = None
        changes: dict = {}
        if test.skill in CRITERIA_SKILLS:
            criteria = read_summary_with_retry(calls, partner_value(db, "partner_evaluation_rules"), transcript(test.messages))["criteria"]
            window = max(int(partner_value(db, "partner_level_up_sessions")), int(partner_value(db, "partner_level_down_sessions")))
            history = recent_evaluations(db, student.id, test.id, window)
            changes = apply_criteria(db, student, test, criteria, history)
        # Listening and writing tests move their own skill level by the score (stage 2).
        changes = {**changes, **apply_scored_skill(db, student, test.skill, test.score, test.id)}
        record_evaluation(db, student.id, "self_test", test.id, test.skill, test.result, test.score, changes)
        max_words = int(partner_value(db, "partner_memory_max_words"))
        notebook = write_notebook(calls, student, db, _event(test, criteria, changes), max_words)
        save_notebook(db, student, notebook, "self_test", now)
        update_analysis(db, student, "test", now)
        if owner is not None:
            owner.plan_tokens_used += calls.used
        test.partner_attempts = attempts
        test.partner_status = "evaluated"
        db.commit()
    except Exception:
        logger.exception("Self-test evaluation failed (test %s)", test.id)
        db.rollback()
        test.partner_attempts = attempts
        test.partner_status = "pending" if attempts < MAX_ATTEMPTS else "no_evaluation"
        db.commit()
    return test.partner_status


def finish_partner_test(db: DBSession, student: Student, test: SelfTest) -> str:
    return run_test_update(db, student, test, utcnow())


def reprocess_test(db: DBSession, student: Student, test: SelfTest) -> str:
    # The administrator asks for another try. Only tests that are waiting or closed without an update can be tried again.
    if test.partner_status in ("pending", "no_evaluation"):
        test.partner_status = "pending"
        test.partner_attempts = 0
        db.commit()
        return run_test_update(db, student, test, utcnow())
    return test.partner_status


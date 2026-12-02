from sqlalchemy.orm import Session

from backend.database.models import BillingPlan

# The one plan the service sells for now. Monthly, with a fixed price and a token allowance.
DEFAULT_PLAN_NAME = "پلن ماهانه"
DEFAULT_PLAN_PRICE_TOMAN = 1_000_000
DEFAULT_PLAN_DAYS = 30
DEFAULT_PLAN_TOKENS = 1_000_000


def ensure_default_plan(db: Session) -> None:
    """Create the monthly plan once. While it is the only plan, every other monthly plan is switched off."""
    plan = db.query(BillingPlan).filter(BillingPlan.name == DEFAULT_PLAN_NAME, BillingPlan.kind == "plan").first()
    if plan is None:
        plan = BillingPlan(
            kind="plan",
            name=DEFAULT_PLAN_NAME,
            name_en="Monthly plan",
            description="اعتبار یک ماهه با سقف توکن مشخص",
            price_toman=DEFAULT_PLAN_PRICE_TOMAN,
            days=DEFAULT_PLAN_DAYS,
            token_allowance=DEFAULT_PLAN_TOKENS,
        )
        db.add(plan)
        db.flush()
        # Only monthly plans. A token package the administrator added is not a plan, so it stays as it is.
        db.query(BillingPlan).filter(BillingPlan.id != plan.id, BillingPlan.kind == "plan").update({"active": False})
        db.commit()

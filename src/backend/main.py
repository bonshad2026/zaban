from contextlib import asynccontextmanager
from html import escape

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse

from backend.base import prefix_html
from fastapi.staticfiles import StaticFiles
from frontend import STATIC_DIR

from backend.database import models  # noqa: F401  (registers tables before create_all)
from backend.routes.learning.api import router as api_router
from backend.routes.admin.admin import router as admin_router
from backend.routes.billing.billing import router as billing_router
from backend.config import settings
from backend.conversation import models as conversation_models  # noqa: F401  (registers the conversation tables)
from backend.conversation.api import router as conversation_router
from backend.database.connection import Base, SessionLocal, add_missing_columns, engine
from backend.routes.learning.reports import router as reports_router
from backend.seed import ensure_default_plan, seed_demo_accounts, seed_demo_plans, seed_demo_tenant
from backend.routes.learning.placement_web import router as placement_router
from backend.services.learning.placement_test import ensure_bank as ensure_placement_bank
from backend.routes.public.public import router as public_router
from backend.services.learning.curriculum import ensure_topic_positions, seed_curriculum
from backend.services.accounts.referrals import ensure_referral_codes
from backend.services.learning.help_content import seed_help_facets, seed_help_samples
from backend.services.partner.phrase_library import seed_phrase_library
from backend.services.integrations.sms import dev_outbox
from backend.routes.admin.admin_ops import router as admin_ops_router
from backend.routes.integrations.ai_api import router as ai_router
from backend.routes.learning.learning_aids import router as learning_aids_router
from backend.routes.accounts.account import router as account_router
from backend.routes.accounts.web import router as web_router
from backend.routes.learning.teaching import router as teaching_router
from backend.services.settings.settings_store import CONTACT_EMAIL_KEY, CONTACT_PHONE_KEY, get_setting

PARTIALS_DIR = STATIC_DIR / "partials"


@asynccontextmanager
async def lifespan(_: FastAPI):
    if settings.environment == "production" and not settings.secret_key_configured:
        raise RuntimeError("SECRET_KEY must be set in production")
    Base.metadata.create_all(engine)
    add_missing_columns()
    with SessionLocal() as db:
        seed_curriculum(db)
        ensure_topic_positions(db)
        ensure_referral_codes(db)
        seed_help_facets(db)
        seed_help_samples(db)
        seed_phrase_library(db)
    if settings.environment == "development":
        with SessionLocal() as db:
            tenant = seed_demo_tenant(db, settings.demo_api_key)
            seed_demo_plans(db)
            ensure_default_plan(db)
            ensure_placement_bank(db)
            seed_demo_accounts(db, tenant, settings)
    yield


# The interactive API page and the API description are shown only in development. Production does not publish them.
_docs_url = "/docs" if settings.environment == "development" else None
app = FastAPI(
    title="zaban",
    version="0.1.0",
    lifespan=lifespan,
    docs_url=_docs_url,
    redoc_url=None,
    openapi_url="/openapi.json" if _docs_url else None,
)
# Other websites (for example the learner app on its own server) may call the conversation routes from the browser.
# Only the sites listed in CONVERSATION_ALLOWED_ORIGINS are allowed; the list is comma separated.
_conversation_origins = settings.conversation_allowed_origins
if _conversation_origins:
    app.add_middleware(
        CORSMiddleware,
        allow_origins=_conversation_origins,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Authorization", "Content-Type"],
    )
app.include_router(api_router, prefix="/v1")
app.include_router(conversation_router, prefix="/v1")
app.include_router(reports_router, prefix="/v1")
app.include_router(web_router, prefix="/v1")
app.include_router(account_router, prefix="/v1")
app.include_router(teaching_router, prefix="/v1")
app.include_router(learning_aids_router, prefix="/v1")
app.include_router(ai_router, prefix="/v1")
app.include_router(billing_router, prefix="/v1")
app.include_router(placement_router, prefix="/v1")
app.include_router(public_router, prefix="/v1")
app.include_router(admin_router, prefix="/v1")
app.include_router(admin_ops_router, prefix="/v1")
app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")


@app.middleware("http")
async def static_files_revalidate(request, call_next):
    # The browser checks a static file with the server each time (a 304 when it is unchanged).
    # Without this, a browser can keep an old script or page after the app is rebuilt.
    response = await call_next(request)
    if request.url.path.startswith("/static/"):
        response.headers["Cache-Control"] = "no-cache"
    return response


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.get("/sw.js")
def service_worker() -> FileResponse:
    # The worker is served from the root, so it can keep every page working offline (see static/sw.js).
    return FileResponse(
        STATIC_DIR / "sw.js",
        media_type="application/javascript",
        headers={"Service-Worker-Allowed": "/", "Cache-Control": "no-cache"},
    )


def _contact_block() -> str:
    # Only the details that are set in the admin panel are shown, so an empty value never leaves a blank row.
    with SessionLocal() as db:
        contact_phone = get_setting(db, CONTACT_PHONE_KEY)
        contact_email = get_setting(db, CONTACT_EMAIL_KEY)
    rows = []
    if contact_phone:
        phone = escape(contact_phone)
        rows.append(f'<p class="contact-row"><span data-fa="شماره‌ی تماس" data-en="Phone">شماره‌ی تماس</span><a href="tel:{phone}">{phone}</a></p>')
    if contact_email:
        email = escape(contact_email)
        rows.append(f'<p class="contact-row"><span data-fa="ایمیل" data-en="Email">ایمیل</span><a href="mailto:{email}">{email}</a></p>')
    return f'<div class="contact-details reveal">{"".join(rows)}</div>' if rows else ""


def _page(name: str, current: str = "") -> HTMLResponse:
    # Every page gets the same header, so moving between pages keeps the same frame.
    # The link to the current page is marked, so the menu shows where the visitor is.
    header = (PARTIALS_DIR / "header.html").read_text(encoding="utf-8")
    if current:
        header = header.replace(f'href="{current}"', f'href="{current}" aria-current="page"')
    html = (STATIC_DIR / name).read_text(encoding="utf-8")
    html = html.replace("<!--contact-details-->", _contact_block())
    # The copyright footer goes at the end of every page.
    footer = (PARTIALS_DIR / "footer.html").read_text(encoding="utf-8")
    # The page content sits in one block that grows to fill the screen, so the footer stays at the bottom even on short pages.
    # The side menu sits beside the content. It is empty and hidden until someone signs in.
    # The shell has no footer of its own: its frame shows the footer of each page.
    if "<!--no-footer-->" in html:
        html = html.replace("<!--no-footer-->", "").replace("</body>", "</div></div></body>")
    else:
        html = html.replace("</body>", f"</div></div>{footer}</body>")
    layout = '<div class="app-layout"><div class="app-side-col"><nav class="app-side" id="memberNav" aria-label="بخش من" hidden></nav></div><div class="site-main">'
    return HTMLResponse(prefix_html(html.replace("<!--site-header-->", f"{header}{layout}")))


@app.get("/app", include_in_schema=False)
def shell_page() -> HTMLResponse:
    # The member pages open in this frame: the header and the side menu stay here while the page changes.
    return _page("pages/shared/shell.html")


@app.get("/", include_in_schema=False)
def landing() -> HTMLResponse:
    return _page("pages/public/landing.html", "/")


@app.get("/student", include_in_schema=False)
def student_page() -> HTMLResponse:
    return _page("pages/learning/student.html", "/student")


@app.get("/login", include_in_schema=False)
def login_page() -> HTMLResponse:
    return _page("pages/accounts/login.html", "/login")


@app.get("/signup", include_in_schema=False)
def signup_page() -> HTMLResponse:
    return _page("pages/accounts/signup.html", "/signup")


@app.get("/profile", include_in_schema=False)
def profile_page() -> HTMLResponse:
    return _page("pages/accounts/profile.html", "/profile")


@app.get("/requests", include_in_schema=False)
def requests_page() -> HTMLResponse:
    return _page("pages/accounts/requests.html", "/requests")


@app.get("/referrals", include_in_schema=False)
def referrals_page() -> HTMLResponse:
    return _page("pages/accounts/referrals.html", "/referrals")


@app.get("/plan", include_in_schema=False)
def plan_page() -> HTMLResponse:
    return _page("pages/billing/plan.html", "/plan")


@app.get("/level", include_in_schema=False)
def level_page() -> HTMLResponse:
    return _page("pages/learning/level.html", "/level")


@app.get("/learning-info", include_in_schema=False)
def learning_info_page() -> HTMLResponse:
    return _page("pages/learning/learning-info.html", "/learning-info")


@app.get("/students", include_in_schema=False)
def students_page() -> HTMLResponse:
    return _page("pages/learning/students.html", "/students")


@app.get("/payments", include_in_schema=False)
def payments_page() -> HTMLResponse:
    return _page("pages/billing/payments.html", "/payments")


@app.get("/demo", include_in_schema=False)
def demo_page() -> HTMLResponse:
    return _page("pages/public/demo.html", "/demo")


@app.get("/consult", include_in_schema=False)
def consult_page() -> HTMLResponse:
    return _page("pages/public/consult.html", "/consult")


@app.get("/cooperation", include_in_schema=False)
def cooperation_page() -> HTMLResponse:
    return _page("pages/public/cooperation.html", "/cooperation")


@app.get("/about", include_in_schema=False)
def about_page() -> HTMLResponse:
    return _page("pages/public/about.html", "/about")


@app.get("/contact", include_in_schema=False)
def contact_page() -> HTMLResponse:
    return _page("pages/public/contact.html", "/contact")


@app.get("/admin", include_in_schema=False)
def admin_page() -> HTMLResponse:
    return _page("pages/admin/admin.html", "/admin")


# Development only: a stand-in bank page and a view of the SMS codes that would have been sent.
@app.get("/dev/pay/{payment_id}", include_in_schema=False)
def dev_pay_page(payment_id: str) -> HTMLResponse:
    if settings.environment != "development":
        raise HTTPException(status_code=404)
    return _page("pages/billing/dev-pay.html")


@app.get("/dev/sms-outbox", include_in_schema=False)
def dev_sms_outbox() -> list[dict]:
    if settings.environment != "development":
        raise HTTPException(status_code=404)
    return [{"phone": phone, "code": code} for phone, code in dev_outbox()[-20:]]

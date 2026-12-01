import os
import secrets
from dataclasses import dataclass
from urllib.parse import urlparse


# Only the values that belong to the server are read from the environment. Service keys, prices and contact details are set in the admin panel and stored in the database.
@dataclass(frozen=True)
class Settings:
    environment: str
    database_url: str
    secret_key: str
    secret_key_configured: bool
    session_token_ttl_seconds: int
    web_session_ttl_seconds: int
    # How long an SMS code stays valid, in seconds.
    otp_ttl_seconds: int
    # Demo values are read from the environment only. Nothing is stored in the code.
    demo_api_key: str | None
    demo_parent_phone: str | None
    demo_parent_password: str | None
    # Password for the admin page (/admin). Without it the admin page refuses every sign-in.
    admin_password: str | None
    # The full public address of this site, for example https://example.com/zaban. It is used for every link and the payment return address.
    public_base_url: str
    # The path the site is served under, for example /zaban. Empty when the site is at the root of its domain.
    base_path: str
    conversation_allowed_origins: tuple[str, ...]


def _positive_seconds(name: str, default: int) -> int:
    value = os.getenv(name, str(default))
    try:
        seconds = int(value)
    except ValueError as exc:
        raise ValueError(f"{name} must be a positive integer") from exc
    if seconds <= 0:
        raise ValueError(f"{name} must be a positive integer")
    return seconds


def _http_url(value: str, name: str, *, origin: bool = False) -> str:
    try:
        parsed = urlparse(value)
        valid = (
            parsed.scheme in ("http", "https")
            and parsed.hostname is not None
            and not any(character.isspace() for character in value)
            and parsed.username is None
            and parsed.password is None
            and not parsed.query
            and not parsed.fragment
            and (not origin or parsed.path in ("", "/"))
        )
        parsed.port
    except ValueError:
        valid = False
    if not valid:
        raise ValueError(f"{name} must contain a valid HTTP(S) {'origin' if origin else 'URL'}")
    return value.rstrip("/")


def load_settings() -> Settings:
    public_base_url = _http_url(os.getenv("BASE_URL") or "http://127.0.0.1:8020", "BASE_URL")
    environment = os.getenv("ENVIRONMENT", "development")
    if environment not in ("development", "production"):
        raise ValueError("ENVIRONMENT must be development or production")
    origins = tuple(
        _http_url(origin.strip(), "CONVERSATION_ALLOWED_ORIGINS", origin=True)
        for origin in os.getenv("CONVERSATION_ALLOWED_ORIGINS", "").split(",")
        if origin.strip()
    )
    secret_key = os.getenv("SECRET_KEY")
    return Settings(
        environment=environment,
        database_url=os.getenv("DATABASE_URL", "sqlite:///./zaban.db"),
        # Without SECRET_KEY a random one is used for this run only, so sign-ins reset on restart.
        secret_key=secret_key or secrets.token_urlsafe(32),
        secret_key_configured=bool(secret_key),
        session_token_ttl_seconds=_positive_seconds("SESSION_TOKEN_TTL", 900),
        web_session_ttl_seconds=_positive_seconds("WEB_SESSION_TTL", 43200),
        otp_ttl_seconds=_positive_seconds("OTP_TTL_SECONDS", 60),
        demo_api_key=os.getenv("ZABAN_DEMO_API_KEY") or None,
        demo_parent_phone=os.getenv("ZABAN_DEMO_PARENT_PHONE") or None,
        demo_parent_password=os.getenv("ZABAN_DEMO_PARENT_PASSWORD") or None,
        admin_password=os.getenv("ADMIN_PASSWORD") or None,
        public_base_url=public_base_url,
        base_path=urlparse(public_base_url).path.rstrip("/"),
        conversation_allowed_origins=origins,
    )


settings = load_settings()

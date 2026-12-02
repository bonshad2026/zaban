import os
import secrets
import tempfile

# Test-only values, generated on every run. Nothing secret is stored in the repository.
# These must be set before zaban is imported, because settings are read at import time.
_TMP_DIR = tempfile.mkdtemp()
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DIR}/test.db"
os.environ["ENVIRONMENT"] = "development"
os.environ["SECRET_KEY"] = secrets.token_urlsafe(32)
os.environ["ADMIN_PASSWORD"] = secrets.token_urlsafe(12)
os.environ.pop("KAVENEGAR_API_KEY", None)  # Tests use the in-memory SMS sender, never a real provider.
os.environ.pop("ANTHROPIC_API_KEY", None)

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from backend.main import app  # noqa: E402


@pytest.fixture(scope="session", autouse=True)
def _test_accounts():
    # The tests build their own tenant and adult once, so the app never seeds any account data.
    from backend.database.connection import SessionLocal
    from tests.helpers_learner import create_test_account

    with TestClient(app):
        pass
    with SessionLocal() as db:
        create_test_account(db)


@pytest.fixture()
def client():
    with TestClient(app) as test_client:
        yield test_client

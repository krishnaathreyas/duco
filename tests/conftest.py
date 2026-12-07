from pathlib import Path
import sys
import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.config.settings import get_settings
from backend.db.database import create_db_engine, init_db
from backend.insurers.service import reset_insurance_registry
from sqlalchemy.orm import sessionmaker


@pytest.fixture(autouse=True)
def isolated_env(tmp_path, monkeypatch):
    db_path = tmp_path / "test_duco.db"
    uploads = tmp_path / "uploads"
    reports = tmp_path / "reports"
    audio = tmp_path / "audio"
    uploads.mkdir()
    reports.mkdir()
    audio.mkdir()

    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{db_path}")
    monkeypatch.setenv("UPLOADS_DIR", str(uploads))
    monkeypatch.setenv("REPORTS_DIR", str(reports))
    monkeypatch.setenv("AUDIO_DIR", str(audio))
    monkeypatch.setenv("GEMINI_API_KEY", "")

    get_settings.cache_clear()
    reset_insurance_registry()
    yield
    get_settings.cache_clear()


@pytest.fixture
def client(tmp_path):
    from backend.api.main import create_app
    from backend.db.database import get_db

    db_path = tmp_path / "api_test.db"
    test_engine = create_db_engine(f"sqlite:///{db_path}")
    init_db(test_engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine, future=True)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    app = create_app()
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as tc:
        yield tc

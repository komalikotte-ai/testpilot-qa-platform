import os
import tempfile
import pytest
from fastapi.testclient import TestClient

fd, TEST_DB = tempfile.mkstemp(suffix=".db")
os.close(fd)
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB}"
os.environ["CORS_ORIGINS"] = "http://localhost:5173"

from app.db.session import Base, engine
from app.main import app


@pytest.fixture()
def client():
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    with TestClient(app) as test_client:
        yield test_client

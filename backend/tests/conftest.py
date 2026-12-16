import os
import tempfile
from pathlib import Path
from typing import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker

from app.core.security import create_access_token, hash_password
from app.database.base import Base
from app.database.session import get_db
from app.main import app
from app.ml.predictor import ml_predictor
from app.ml.train import DEFAULT_MODEL_PATH, train_and_save_models
from app.models.user import User
from app.services.sensor_service import ensure_default_sensor_configs


@pytest.fixture(scope="session", autouse=True)
def ensure_ml_model_exists() -> None:
    if not DEFAULT_MODEL_PATH.exists():
        train_and_save_models(model_path=DEFAULT_MODEL_PATH)
    ml_predictor.load_bundle(force_reload=True)


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    test_url = f"sqlite:///{db_path}"
    engine = create_engine(test_url, connect_args={"check_same_thread": False})

    @event.listens_for(engine, "connect")
    def _pragma(conn, _rec):
        cur = conn.cursor()
        cur.execute("PRAGMA foreign_keys=ON")
        cur.close()

    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    session = TestingSession()
    ensure_default_sensor_configs(session)

    try:
        yield session
    finally:
        session.close()
        engine.dispose()
        Path(db_path).unlink(missing_ok=True)


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    def _override_get_db():
        try:
            yield db_session
        finally:
            pass

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()


@pytest.fixture()
def test_users(db_session: Session) -> dict[str, User]:
    admin = User(
        email="admin@test.io",
        full_name="Test Admin",
        hashed_password=hash_password("AdminPass123!"),
        role="admin",
        is_active=True,
    )
    manager = User(
        email="manager@test.io",
        full_name="Test Manager",
        hashed_password=hash_password("ManagerPass123!"),
        role="maintenance_manager",
        is_active=True,
    )
    tech1 = User(
        email="tech1@test.io",
        full_name="Test Tech One",
        hashed_password=hash_password("TechPass123!"),
        role="technician",
        is_active=True,
    )
    tech2 = User(
        email="tech2@test.io",
        full_name="Test Tech Two",
        hashed_password=hash_password("TechPass123!"),
        role="technician",
        is_active=True,
    )
    db_session.add_all([admin, manager, tech1, tech2])
    db_session.commit()
    for u in (admin, manager, tech1, tech2):
        db_session.refresh(u)
    return {"admin": admin, "manager": manager, "tech1": tech1, "tech2": tech2}


def auth_headers(user: User) -> dict[str, str]:
    token, _, _ = create_access_token(subject=str(user.id), role=user.role)
    return {"Authorization": f"Bearer {token}"}

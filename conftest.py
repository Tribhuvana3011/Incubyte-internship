import os, tempfile
import pytest
from fastapi.testclient import TestClient
from app.database import Base, engine
from app.main import app

@pytest.fixture()
def client(monkeypatch):
    # Test suite uses a separate persistent SQLite test database file.
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.database import get_db
    fd, path = tempfile.mkstemp(suffix=".db"); os.close(fd)
    test_engine = create_engine("sqlite:///" + path, connect_args={"check_same_thread": False})
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)
    Base.metadata.create_all(bind=test_engine)
    def override():
        db = TestingSession()
        try: yield db
        finally: db.close()
    app.dependency_overrides[get_db] = override
    with TestClient(app) as c: yield c
    app.dependency_overrides.clear()
    test_engine.dispose()
    os.unlink(path)

@pytest.fixture()
def user_token(client):
    r = client.post("/api/auth/register", json={"email":"user@example.com","full_name":"Test User","password":"password123"})
    assert r.status_code == 201
    return client.post("/api/auth/login", json={"email":"user@example.com","password":"password123"}).json()["access_token"]

@pytest.fixture()
def admin_token(client):
    from app.database import get_db
    from app.models import User
    from app.security import hash_password
    # Use the overridden test session to promote the first registered account.
    client.post("/api/auth/register", json={"email":"admin@example.com","full_name":"Admin User","password":"password123"})
    gen = app.dependency_overrides[get_db]()
    db = next(gen)
    u = db.query(User).filter_by(email="admin@example.com").first()
    u.role = "admin"; db.commit()
    db.close()
    return client.post("/api/auth/login", json={"email":"admin@example.com","password":"password123"}).json()["access_token"]

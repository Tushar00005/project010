import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from database import Base
from user_database import Base as UserBase, engine as user_engine
from main import app, get_db, get_user_db

# Isolated Test Database for Finance
SQLALCHEMY_DATABASE_URL = "sqlite:///./test.db"

engine = create_engine(
    SQLALCHEMY_DATABASE_URL, connect_args={"check_same_thread": False}
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base.metadata.create_all(bind=engine)

# Isolated Test Database for Users
SQLALCHEMY_USER_DATABASE_URL = "sqlite:///./test_users.db"

user_engine = create_engine(
    SQLALCHEMY_USER_DATABASE_URL, connect_args={"check_same_thread": False}
)
TestingUserSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=user_engine)

UserBase.metadata.create_all(bind=user_engine)

def override_get_db():
    try:
        db = TestingSessionLocal()
        yield db
    finally:
        db.close()

def override_get_user_db():
    try:
        db = TestingUserSessionLocal()
        yield db
    finally:
        db.close()

app.dependency_overrides[get_db] = override_get_db
app.dependency_overrides[get_user_db] = override_get_user_db

client = TestClient(app)

@pytest.fixture(scope="module")
def setup_users():
    client.post("/users/", json={"username": "test_admin", "role": "Admin", "password": "x"})
    client.post("/users/", json={"username": "test_viewer", "role": "Viewer", "password": "x"})
    
@pytest.fixture(scope="module")
def admin_token(setup_users):
    res = client.post("/token", json={"username": "test_admin", "password": "x"})
    return res.json()["access_token"]

@pytest.fixture(scope="module")
def viewer_token(setup_users):
    res = client.post("/token", json={"username": "test_viewer", "password": "x"})
    return res.json()["access_token"]

def test_missing_auth():
    response = client.get("/entries/")
    assert response.status_code == 401

def test_admin_create_and_view_entry(admin_token):
    headers = {"Authorization": f"Bearer {admin_token}"}
    create_res = client.post(
        "/entries/",
        json={"amount": 100, "type": "expense", "category": "food", "date": "2026-03-01"},
        headers=headers
    )
    assert create_res.status_code == 200
    
    get_res = client.get("/entries/", headers=headers)
    assert get_res.status_code == 200
    data = get_res.json()
    assert len(data) >= 1

def test_viewer_access_denied_write(viewer_token):
    headers = {"Authorization": f"Bearer {viewer_token}"}
    create_res = client.post(
        "/entries/",
        json={"amount": 100, "type": "income", "category": "food", "date": "2026-03-01"},
        headers=headers
    )
    assert create_res.status_code == 403

def test_export_csv(admin_token):
    headers = {"Authorization": f"Bearer {admin_token}"}
    response = client.get("/entries/export", headers=headers)
    assert response.status_code == 200
    assert response.headers["content-type"] == "text/csv; charset=utf-8"
    assert "ID,Amount,Type,Category,Date,Notes" in response.text

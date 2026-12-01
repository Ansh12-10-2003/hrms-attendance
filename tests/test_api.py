import os

# Must be set BEFORE importing the app, so tests use their own throwaway database
os.environ["DATABASE_URL"] = "sqlite:///./test_hrms.db"

import pytest
from fastapi.testclient import TestClient

from database import Base, engine
from main import app

client = TestClient(app)


@pytest.fixture(autouse=True)
def clean_db():
    """Give every test a fresh, empty database."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield


def make_employee(email="test@example.com"):
    response = client.post("/employees", json={"name": "Test User", "email": email})
    assert response.status_code == 201
    return response.json()["id"]


def test_health():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_create_employee():
    response = client.post("/employees", json={"name": "Asha", "email": "asha@example.com"})
    assert response.status_code == 201
    assert response.json()["name"] == "Asha"


def test_duplicate_email_is_rejected():
    make_employee("same@example.com")
    response = client.post("/employees", json={"name": "Other", "email": "same@example.com"})
    assert response.status_code == 409


def test_punch_in_unknown_employee():
    response = client.post("/punch-in/999")
    assert response.status_code == 404


def test_cannot_punch_in_twice():
    employee_id = make_employee()
    assert client.post(f"/punch-in/{employee_id}").status_code == 201
    response = client.post(f"/punch-in/{employee_id}")
    assert response.status_code == 400
    assert response.json()["detail"] == "Already punched in"


def test_cannot_punch_out_without_punching_in():
    employee_id = make_employee()
    response = client.post(f"/punch-out/{employee_id}")
    assert response.status_code == 400


def test_full_attendance_cycle():
    employee_id = make_employee()
    client.post(f"/punch-in/{employee_id}")
    out = client.post(f"/punch-out/{employee_id}")
    assert out.status_code == 200
    assert out.json()["punch_out"] is not None

    history = client.get(f"/attendance/{employee_id}").json()
    assert len(history) == 1

def test_metrics_endpoint_exposes_request_counts():
    client.get("/health")
    response = client.get("/metrics")
    assert response.status_code == 200
    assert "http_requests_total" in response.text
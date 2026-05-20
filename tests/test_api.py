import pytest
from datetime import datetime, timedelta
from app import create_app
from models import db


@pytest.fixture
def client():
    app = create_app()
    app.config["TESTING"] = True
    app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///:memory:"

    with app.test_client() as client:
        with app.app_context():
            db.create_all()
        yield client


def future(days=7):
    return (datetime.now() + timedelta(days=days)).strftime("%d-%m-%Y")


def past(days=1):
    return (datetime.now() - timedelta(days=days)).strftime("%d-%m-%Y")


def test_rdv_ok(client):
    response = client.post("/end-of-call", json={"rdv_date": future()})
    assert response.status_code == 201
    assert "id" in response.get_json()

def test_sans_body(client):
    assert client.post("/end-of-call").status_code == 400

def test_sans_rdv_date(client):
    assert client.post("/end-of-call", json={}).status_code == 400

def test_date_non_renseignee(client):
    assert client.post("/end-of-call", json={"rdv_date": "non renseignée"}).status_code == 400

def test_date_passee(client):
    assert client.post("/end-of-call", json={"rdv_date": past()}).status_code == 400

def test_date_inexistante(client):
    assert client.post("/end-of-call", json={"rdv_date": "31-02-2026"}).status_code == 400

def test_mauvais_format(client):
    assert client.post("/end-of-call", json={"rdv_date": "2026-05-26"}).status_code == 400
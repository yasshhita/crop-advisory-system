import pytest
from fastapi.testclient import TestClient

from app import main
from app.advisor import Advisor
from app.config import settings

from .fake_ollama import GOOD, FakeOllama

BODY = {"state": "MP", "soil": "black", "season": "rabi", "irrigation": "rainfed", "goal": "low_water", "area_acres": 2}
client = TestClient(main.app)


@pytest.fixture
def llm(monkeypatch):
    def start(*replies):
        fake = FakeOllama(replies)
        monkeypatch.setattr(settings, "ollama_base_url", fake.url)
        monkeypatch.setattr(main, "advisor", Advisor())
        return fake
    return start


@pytest.fixture(autouse=True)
def rules_only(monkeypatch):
    monkeypatch.setattr(settings, "ollama_base_url", "")
    monkeypatch.setattr(main, "advisor", Advisor())


def insight():
    r = client.post("/api/insight", json=BODY)
    assert r.status_code == 200
    return r.json()


def test_recommend():
    data = client.post("/api/recommend", json=BODY).json()
    assert data["crops"][0]["id"] == "chickpea" and len(data["crops"][0]["factors"]) == 5


@pytest.mark.parametrize("bad", [{"state": "ZZ"}, {"soil": "moon"}, {"ph": 20}, {"area_acres": 0}, {"previous_crop": "x"}, {"extra": 1}])
def test_bad_input_is_rejected(bad):
    assert client.post("/api/recommend", json=BODY | bad).status_code == 422


def test_without_llm_uses_rules():
    data = insight()
    assert data["source"] == "rules" and data["insight"]["recommended_crop"] == "Chickpea"


def test_llm_answer_then_cache(llm):
    fake = llm(GOOD)
    first, second = insight(), insight()
    assert first["source"] == second["source"] == "llm"
    assert (first["cached"], second["cached"], len(fake.requests)) == (False, True, 1)
    assert fake.requests[0]["response_format"]["type"] == "json_schema"


def test_invented_crop_is_retried(llm):
    fake = llm(GOOD | {"recommended_crop": "Dragonfruit"}, GOOD)
    assert insight()["insight"]["recommended_crop"] == "Chickpea" and len(fake.requests) == 2


@pytest.mark.parametrize("bad", [GOOD | {"summary": "Apply 50 kg urea."}, GOOD | {"summary": "Sells at Rs 5000."}, "not json"])
def test_unsafe_or_broken_answer_falls_back(llm, bad):
    llm(bad)
    assert insight()["source"] == "rules"


def test_ollama_down_falls_back(monkeypatch):
    monkeypatch.setattr(settings, "ollama_base_url", "http://127.0.0.1:9")
    monkeypatch.setattr(main, "advisor", Advisor())
    assert insight()["source"] == "rules"

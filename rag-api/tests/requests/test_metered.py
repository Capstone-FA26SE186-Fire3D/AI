"""Offline BE #271–274 contract tests, including recovery and lookup."""
import json
from datetime import datetime, timedelta, timezone
from pathlib import Path
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from app.answering.pipeline import PipelineDeps
from app.core.config import Settings
from app.index.memory import MemoryIndex
from app.llm.base import ProviderError
from app.llm.compat_provider import CompatChatProvider, SplitProvider
from app.llm.fake import FakeProvider
from app.requests.service import RequestService
from app.requests.store import make_store
from app.sources.resolver import SourceResolver
from app.v2.schemas import AdapterRequest

POLICY = dict(version=1, model="fake-1", price_version="v1", input_rate=10000, cached_rate=5000,
              output_rate=30000, max_cost_vnd=600, max_external_vnd=0, max_output_tokens=1500, max_calls=2)
FACTS = dict(source="declared", category="School", floors=3, approved_item_count=9, building_version=1234.5)
PAIR = dict(question="Một câu trước", answer="Câu trả lời trước")
BOTH = dict(version=1, context=FACTS, max_context_tokens=500, history=PAIR, max_history_tokens=500,
            max_generation_calls=1)
ROUTE = "organization/answer"


def request(**kwargs):
    body = dict(request_id="test-1", audience="organization", operation="Answer", response_type="KnowledgeAnswer",
                organization_id="org", input={"text": "Bình chữa cháy được mô tả thế nào?"},
                input_hash="0" * 64, sources=[dict(kind="LearnPost", document_id="lp", document_version="1",
                content={"title": "Bình chữa cháy", "summary": "Hướng dẫn về bình chữa cháy"})],
                limits=dict(quota_unit="tokens", max_units=20000), accounting=POLICY, supplement=BOTH)
    return AdapterRequest.model_validate(body | kwargs)


def answer(payload):
    return dict(status="answered", answer="Xem nội dung bài học.", assumptions=[], limitations=[],
                citations=[dict(chunk_id=payload["chunks"][0]["chunk_id"], relevance=0.9)])


@pytest.fixture
def service(tmp_path):
    settings = Settings(_env_file=None, general_answers=True, max_output_tokens=1500)
    provider = FakeProvider(answer)
    index = MemoryIndex()
    return RequestService(make_store(f"sqlite:///{tmp_path / 'store.db'}"), SourceResolver(index, provider, settings),
                          PipelineDeps(provider, index, settings))


def test_post_lookup_duplicate_and_privacy(service):
    req = request()
    status, body = service.submit(ROUTE, req)
    assert status == 200 and body["status"] == "Answered"
    assert service.lookup(req.request_id) == service.submit(ROUTE, req) == (status, body)
    assert "previous_answer" not in service.store.get(req.request_id).payload
    assert "supplement" not in service.store.get(req.request_id).payload
    payload, = service.deps.provider.calls
    assert payload["building_facts"] == FACTS and payload["previous_answer"] == PAIR
    assert "accounting" not in payload
    usage = body["usage"]
    call, = usage["calls"]
    assert usage["accounting_version"] == usage["history_pairs"] == 1
    assert usage["provider_units"] == call["input_tokens"] + call["output_tokens"]
    assert 0 < usage["context_tokens"] + usage["history_tokens"] <= call["input_tokens"]
    assert call["system_retry"] is False and call["external_vnd"] == 0
    assert call["model"] == usage["model_version"] == POLICY["model"]


@pytest.mark.parametrize("extra", [
    {"accounting": None}, {"audience": "trainee"}, {"organization_id": None},
    {"limits": {"quota_unit": "requests", "max_units": 5}},
    {"supplement": BOTH | {"max_generation_calls": 2}},
    {"supplement": BOTH | {"max_history_tokens": 501}},
    {"supplement": BOTH | {"context": {"qr": "private"}}},
    {"supplement": BOTH | {"context": {"selected_changes": {"assumption.peoplePresent": 0}}}},
    {"supplement": BOTH | {"history": [PAIR, PAIR]}},
    {"accounting": POLICY | {"max_calls": 0}},
    {"accounting": POLICY | {"input_rate": -1}},
])
def test_invalid_extension(extra):
    with pytest.raises(ValidationError):
        request(**extra)


@pytest.mark.parametrize("policy", [{"model": "wrong"}, {"max_cost_vnd": 0}, {"max_output_tokens": 20000}])
def test_reject_before_call(service, policy):
    status, body = service.submit(ROUTE, request(accounting=POLICY | policy))
    assert status == 422 and body["code"] in {"AI_CONTEXT_TOO_LARGE", "AI_CONTEXT_UNAVAILABLE"}
    assert not service.deps.provider.calls
    assert service.store.get("test-1") is None


@pytest.mark.parametrize("size", [500, 501])
def test_context_boundary(service, size):
    context = {"category": ""}
    overhead = len(', "building_facts": ' + json.dumps(context))
    context["category"] = "a" * (size * 4 - overhead)
    status, body = service.submit(ROUTE, request(supplement=BOTH | {"context": context}))
    if size == 500:
        assert status == 200 and body["usage"]["context_tokens"] == 500
    else:
        assert status == 422 and body["code"] == "AI_CONTEXT_TOO_LARGE"
        assert not service.deps.provider.calls


def test_omit_pair_or_restate(service):
    small = BOTH | {"max_history_tokens": 1}
    status, body = service.submit(ROUTE, request(supplement=small, input={"text": "Giải thích thêm ý thứ hai"}))
    assert status == 422 and body["code"] == "AI_HISTORY_RESTATE"
    assert not service.deps.provider.calls
    status, body = service.submit(ROUTE, request(supplement=small))
    assert status == 200 and body["usage"]["history_tokens"] == body["usage"]["history_pairs"] == 0
    assert "previous_answer" not in service.deps.provider.calls[0]


def test_scenario_zero_and_pinned_bim(service):
    bim = json.loads((Path(__file__).parents[1] / "fixtures/v2/organization-scenario-draft.json").read_text(
        encoding="utf-8"))["bim"]
    changes = {"assumption.peoplePresent": 0, "workingHours": "OffHours"}
    extra = dict(version=1, max_generation_calls=1, context=FACTS | {"selected_changes": changes}, max_context_tokens=500)
    req = request(operation="ScenarioDraft", response_type="ScenarioDraft", bim=bim, supplement=extra)
    status, body = service.submit("organization/scenario-draft", req)
    assert status == 200 and body["usage"]["context_tokens"] > 0
    payload, = service.deps.provider.calls
    assert payload["bim"] and payload["building_facts"]["selected_changes"] == changes


def test_trainee_and_no_second_generation(service):
    service.deps.provider.responder = lambda payload: {}
    req = request(audience="trainee", organization_id=None, operation="TraineeAnswer", supplement=None)
    status, body = service.submit("trainee/answer", req)
    assert status == 200 and body["status"] == "InsufficientEvidence"
    assert body["usage"]["context_tokens"] == body["usage"]["history_pairs"] == 0
    assert len(service.deps.provider.calls) == 1


def test_uncertain_outcome_never_regenerates(service):
    def timeout(_):
        raise ProviderError("timeout")

    service.deps.provider.responder = timeout
    req = request()
    assert service.submit(ROUTE, req)[0] == 500
    assert service.recover_once(datetime.now(timezone.utc) + timedelta(days=1)) == 0
    assert service.submit(ROUTE, req)[0] == 409
    assert service.lookup(req.request_id)[0] == 202
    assert len(service.deps.provider.calls) == 1


def test_compat_counting_cached_tokens_and_invalid_json_no_repair(service, tmp_path):
    from tokenizers import Tokenizer, models, pre_tokenizers

    tok = Tokenizer(models.WordLevel({"[UNK]": 0}, unk_token="[UNK]"))
    tok.pre_tokenizer = pre_tokenizers.Whitespace()
    tok.enable_truncation(max_length=1)
    tok.save(str(tmp_path / "tokenizer.json"))
    calls = []

    def create(**kwargs):
        calls.append(kwargs)
        return SimpleNamespace(model="gw", choices=[SimpleNamespace(message=SimpleNamespace(content="{}"))],
                               usage=SimpleNamespace(prompt_tokens=3010, completion_tokens=30,
                                                     prompt_tokens_details=SimpleNamespace(cached_tokens=200)))

    chat = CompatChatProvider("fixture", "https://fixture.invalid/v1", "gw", 3)
    chat.client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    service.deps.provider = SplitProvider(chat, service.deps.provider)
    req = request(accounting=POLICY | {"model": "gw", "max_output_tokens": 1234})
    assert service.submit(ROUTE, req)[0] == 422 and not calls
    service.deps.settings.accounting_tokenizer_model = "gw"
    service.deps.settings.accounting_tokenizer_path = str(tmp_path / "tokenizer.json")
    service.deps.settings.accounting_framing_tokens = 20
    status, body = service.submit(ROUTE, req)
    assert status == 200 and body["status"] == "InsufficientEvidence"
    assert len(calls) == 1 and calls[0]["max_tokens"] == 1234
    assert body["usage"]["calls"][0]["cached_input_tokens"] == 200
    assert body["usage"]["provider_units"] == 3040 and body["usage"]["context_tokens"] > 1


def test_http_round_trip_and_legacy_shape(service):
    from fastapi.testclient import TestClient
    from app.main import create_app

    service.deps.settings.recovery_interval_seconds = 0
    with TestClient(create_app(service.deps.settings, service=service)) as client:
        body = request().model_dump(mode="json")
        body["accounting"] = POLICY
        headers = {"X-Request-ID": body["request_id"]}
        result = client.post("/v2/organization/answer", json=body, headers=headers)
        assert result.status_code == 200
        assert result.json()["usage"]["history_pairs"] == 1
        assert client.get("/v2/requests/test-1").json() == result.json()
        del body["accounting"], body["supplement"]
        body["request_id"] = headers["X-Request-ID"] = "legacy"
        body["limits"] = {"quota_unit": "requests", "max_units": 1}
        old = client.post("/v2/organization/answer", json=body, headers=headers)
        assert old.status_code == 200
        assert set(old.json()["usage"]) == {"model_version", "input_tokens", "output_tokens", "provider_units"}
        assert old.json()["usage"]["provider_units"] == 1


@pytest.mark.parametrize("change", [
    {"input_tokens": 0}, {"output_tokens": 0}, {"cached_input_tokens": 999999},
    {"model_version": "other"}, {"input_tokens": 19000}, {"output_tokens": 1501},
])
def test_invalid_report_remains_pending(service, change):
    from dataclasses import replace

    previous = service.deps.provider.generate

    def invalid(*a):
        raw, usage = previous(*a)
        return raw, replace(usage, **change)

    service.deps.provider.generate = invalid
    status, body = service.submit(ROUTE, request())
    assert status == 500 and body["code"] == "AI_OUTCOME_UNKNOWN"
    assert service.lookup("test-1")[0] == 202
    assert len(service.deps.provider.calls) == 1


@pytest.mark.parametrize("over", [{"sources": []}, {"input": {"text": "Đang cháy thật"}}])
def test_no_call_no_fabricated_bill(service, over):
    status, body = service.submit(ROUTE, request(**over))
    assert status == 422 and "usage" not in body
    assert not service.deps.provider.calls and service.store.get("test-1") is None

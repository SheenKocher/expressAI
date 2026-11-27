import json
from types import SimpleNamespace
from unittest.mock import patch

import groq
import httpx
import pytest

from expressai import services
from expressai.errors import ServiceError
from expressai.schemas import SentenceRecord, TEXT_MODELS

ITEMS = [{"keyword": w, "category": c} for w, c in [("I", "People"), ("not", "Responses"), ("want", "Actions"), ("food", "Food and drink")]]
MODEL = TEXT_MODELS[0]


def completion(raw, finish="stop"):
    return SimpleNamespace(choices=[SimpleNamespace(finish_reason=finish, message=SimpleNamespace(content=raw))])


@pytest.fixture
def sdk():
    with patch("expressai.services.groq.Groq") as factory:
        yield factory.return_value.__enter__.return_value, factory


def test_current_models_filter_audio_and_retired_models_in_preferred_order(sdk):
    client, factory = sdk
    client.models.list.return_value = SimpleNamespace(data=[SimpleNamespace(id=m) for m in [TEXT_MODELS[1], "whisper-large-v3", "llama-3.3-70b-versatile", TEXT_MODELS[0]]])
    assert services.list_models("synthetic-key") == list(TEXT_MODELS)
    assert factory.call_args.kwargs["api_key"] == "synthetic-key"
    factory.return_value.__exit__.assert_called_once()


def test_empty_key_never_uses_environment_key(sdk, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "must-not-be-used")
    with pytest.raises(ServiceError):
        services.list_models("")
    sdk[1].assert_not_called()


def test_sentence_preserves_order_negation_and_uses_strict_schema(sdk):
    client, _ = sdk
    client.chat.completions.create.return_value = completion('{"text":"I do not want food.","meaning":"speaker does not want food"}')
    result = services.generate_sentence("key", MODEL, ITEMS)
    assert result.text == "I do not want food."
    call = client.chat.completions.create.call_args.kwargs
    assert "Preserve meaning and negation" in call["messages"][0]["content"]
    assert json.loads(call["messages"][1]["content"])["items"] == ITEMS
    assert "image" not in call["messages"][1]["content"]
    assert call["response_format"]["json_schema"]["strict"]


@pytest.mark.parametrize("raw", ['not JSON', '{"text":"","meaning":"x"}', '{"text":"Hello","meaning":"x","extra":true}', '{"text":"Hello"}'])
def test_bad_model_output_is_safe_and_retriable(sdk, raw):
    sdk[0].chat.completions.create.return_value = completion(raw)
    with pytest.raises(ServiceError) as error:
        services.generate_sentence("key", MODEL, ITEMS)
    assert error.value.code == "invalid_output" and error.value.retryable


def test_duplicate_text_and_meaning_skip_semantic_request(sdk):
    client, _ = sdk
    client.chat.completions.create.return_value = completion(json.dumps({"candidates": [
        {"text": "NO FOOD PLEASE!", "meaning": "negative food request"},
        {"text": "I would rather not have food.", "meaning": "speaker declines food"},
    ]}))
    history = [SentenceRecord("No food, please.", "speaker declines food")]
    result = services.generate_alternatives("key", MODEL, ITEMS, "No food, please.", history)
    assert result.accepted_ids == [] and len(result.generated) == 2
    assert client.chat.completions.create.call_count == 1


def test_semantic_review_excludes_paraphrases_and_retains_all_history(sdk):
    client, _ = sdk
    history = [SentenceRecord(f"Old sentence {i}", f"old meaning {i}") for i in range(120)]
    history.append(SentenceRecord("I do not want food.", "decline food"))
    calls = []
    def respond(**kwargs):
        payload = json.loads(kwargs["messages"][1]["content"])
        calls.append(payload)
        if len(calls) == 1:
            return completion(json.dumps({"candidates": [
                {"text": "I would prefer no food.", "meaning": "preference to avoid eating"},
                {"text": "Is food unwanted?", "meaning": "ask whether food is unwanted"},
            ]}))
        return completion(json.dumps({"accepted_ids": [payload["candidates"][1]["id"]]}))
    client.chat.completions.create.side_effect = respond
    result = services.generate_alternatives("key", MODEL, ITEMS, "I do not want food.", history)
    assert len(calls) == 2
    assert all(len(call["excluded"]) == 121 for call in calls)
    assert result.accepted_ids == [result.generated[1].id]
    assert len(history) == 121


@pytest.mark.parametrize("review", ['{"accepted_ids":["made-up-id"]}', 'not JSON'])
def test_invalid_semantic_review_does_not_publish_a_batch(sdk, review):
    client, _ = sdk
    client.chat.completions.create.side_effect = [completion('{"candidates":[{"text":"Hello","meaning":"greeting"}]}'), completion(review)]
    with pytest.raises(ServiceError):
        services.generate_alternatives("key", MODEL, ITEMS, "Old", [])


def test_no_interpretations_is_valid_without_review_request(sdk):
    sdk[0].chat.completions.create.return_value = completion('{"candidates":[]}')
    result = services.generate_alternatives("key", MODEL, ITEMS, "No food.", [])
    assert not result.generated and not result.accepted_ids
    assert sdk[0].chat.completions.create.call_count == 1


@pytest.mark.parametrize("status,code,expected", [(401, "invalid_api_key", "invalid_key"), (429, "rate_limit", "rate_limit"), (400, "context_length_exceeded", "context_limit"), (403, "model_not_allowed", "model_unavailable")])
def test_real_sdk_translates_errors_without_exposing_key_or_content(status, code, expected):
    original = groq.Groq
    def handler(request):
        return httpx.Response(status, json={"error": {"message": "sensitive-provider-body", "code": code}})
    def factory(**kwargs):
        return original(**kwargs, http_client=httpx.Client(transport=httpx.MockTransport(handler)))
    with patch("expressai.services.groq.Groq", side_effect=factory):
        with pytest.raises(ServiceError) as error:
            services.list_models("synthetic-private-key")
    assert error.value.code == expected
    assert "sensitive-provider-body" not in str(error.value)
    assert "synthetic-private-key" not in str(error.value)


def test_real_sdk_sentence_contract():
    original = groq.Groq
    def handler(request):
        assert request.url.path == "/openai/v1/chat/completions"
        body = json.loads(request.content)
        assert body["model"] == MODEL
        return httpx.Response(200, json={"id": "test", "object": "chat.completion", "created": 0, "model": MODEL,
            "choices": [{"index": 0, "finish_reason": "stop", "message": {"role": "assistant", "content": '{"text":"I do not want food.","meaning":"decline food"}'}}]})
    def factory(**kwargs):
        return original(**kwargs, http_client=httpx.Client(transport=httpx.MockTransport(handler)))
    with patch("expressai.services.groq.Groq", side_effect=factory):
        assert services.generate_sentence("synthetic-key", MODEL, ITEMS).text == "I do not want food."

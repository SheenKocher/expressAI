from unittest.mock import patch

import pytest
from streamlit.testing.v1 import AppTest

from expressai.errors import ServiceError
from expressai.library import ROOT
from expressai.schemas import AlternativeBatch, SentenceContent, SentenceRecord, TEXT_MODELS


def button(app, label):
    return next(b for b in app.button if b.label == label)


@pytest.fixture
def providers():
    with patch("expressai.services.list_models", return_value=list(TEXT_MODELS)) as models, \
         patch("expressai.services.generate_sentence", return_value=SentenceContent(text="I want water.", meaning="request water")) as sentence, \
         patch("expressai.services.generate_alternatives") as alternatives, \
         patch("expressai.speech.synthesize_english", return_value=b"ID3-test-audio") as speech:
        candidate = SentenceRecord("Where is the water?", "ask water location")
        alternatives.return_value = AlternativeBatch([candidate], [candidate.id])
        yield models, sentence, alternatives, speech


def start():
    return AppTest.from_file(ROOT / "app.py").run()


def connect(app):
    app.text_input(key="key_input").set_value("synthetic-key").run()
    button(app, "Connect").click().run()


def draft(app):
    button(app, "water").click().run()
    connect(app)
    button(app, "Generate sentence").click().run()


def test_picture_to_confirm_flow_and_reruns(providers):
    models, sentence, alternatives, speech = providers
    app = start()
    assert not app.exception
    assert button(app, "Generate sentence").disabled
    button(app, "water").click().run()
    button(app, "water · selected 1").click().run()
    assert len(app.session_state.message.selections) == 2
    for provider in providers:
        provider.assert_not_called()
    connect(app)
    assert not app.exception
    button(app, "Generate sentence").click().run()
    assert button(app, "🎤 Read aloud").disabled
    button(app, "Confirm sentence").click().run()
    assert not button(app, "🎤 Read aloud").disabled
    app.run()
    assert sentence.call_count == 1 and models.call_count == 1
    speech.assert_not_called()
    app.text_area(key="editor").set_value("Please give me water.").run()
    assert button(app, "🎤 Read aloud").disabled
    button(app, "Confirm sentence").click().run()
    button(app, "Generate alternatives").click().run()
    button(app, "Use and confirm alternative 1").click().run()
    assert app.session_state.message.confirmed_text == "Where is the water?"
    assert not app.exception
    button(app, "Clear pictures").click().run()
    assert app.session_state.message.outdated
    assert button(app, "🎤 Read aloud").disabled


def test_failures_preserve_confirmed_text_selections_and_history(providers):
    app = start()
    draft(app)
    button(app, "Confirm sentence").click().run()
    button(app, "Generate alternatives").click().run()
    history = list(app.session_state.message.history)
    for provider in providers[1:]:
        provider.side_effect = ServiceError("Simulated failure")
    button(app, "Regenerate sentence").click().run()
    button(app, "Generate alternatives").click().run()
    button(app, "🎤 Read aloud").click().run()
    assert app.session_state.message.confirmed_text == "I want water."
    assert app.session_state.message.history == history
    assert len(app.session_state.message.selections) == 1
    assert app.session_state.message.audio is None
    assert not app.exception


def test_speech_is_explicit_cached_and_works_after_groq_disconnect(providers):
    app = start()
    draft(app)
    button(app, "Confirm sentence").click().run()
    providers[3].assert_not_called()
    button(app, "Disconnect").click().run()
    assert app.session_state.api_key == "" and app.session_state.key_input == ""
    assert not button(app, "🎤 Read aloud").disabled
    button(app, "🎤 Read aloud").click().run()
    assert app.session_state.message.audio == b"ID3-test-audio"
    assert not app.session_state.message.playback_requested
    app.run()
    button(app, "🎤 Read aloud").click().run()
    providers[3].assert_called_once_with("I want water.")
    button(app, "water · selected 1").click().run()
    assert app.session_state.message.audio is None
    assert button(app, "🎤 Read aloud").disabled
    assert not app.exception


def test_clearing_editor_keeps_it_available_for_correction(providers):
    app = start()
    draft(app)
    app.text_area(key="editor").set_value("").run()
    assert button(app, "Confirm sentence").disabled
    app.text_area(key="editor").set_value("Water, please.").run()
    button(app, "Confirm sentence").click().run()
    assert app.session_state.message.confirmed_text == "Water, please."


def test_connected_models_visible_selectable_and_preserved(providers):
    app = start()
    connect(app)
    selector = app.main.selectbox(key="model")
    assert selector.options == list(TEXT_MODELS) and not selector.disabled
    selector.select(TEXT_MODELS[1]).run()
    button(app, "Refresh models").click().run()
    assert app.main.selectbox(key="model").value == TEXT_MODELS[1]
    assert not app.exception


def test_empty_models_show_warning_instead_of_connected_success(providers):
    providers[0].return_value = []
    app = start()
    connect(app)
    assert app.main.selectbox(key="model").disabled
    assert any("No compatible sentence models" in warning.value for warning in app.main.warning)
    assert not any("Groq connected" in success.value for success in app.sidebar.success)


def test_invalid_key_does_not_retain_previous_connection(providers):
    app = start()
    connect(app)
    providers[0].side_effect = ServiceError("Invalid key")
    app.text_input(key="key_input").set_value("new-synthetic-key").run()
    button(app, "Connect").click().run()
    assert not app.session_state.api_key and not app.session_state.models
    assert app.sidebar.error[0].value == "Invalid key"


def test_multiple_batches_keep_earlier_options_and_exhaustion_does_not_disable(providers):
    app = start()
    draft(app)
    button(app, "Generate alternatives").click().run()
    second = SentenceRecord("The water is here.", "state water location")
    providers[2].return_value = AlternativeBatch([second], [second.id])
    button(app, "Generate alternatives").click().run()
    assert len(app.session_state.message.alternatives) == 2
    app.text_area(key="editor").set_value("Water, please.").run()
    app.main.selectbox(key="model").select(TEXT_MODELS[1]).run()
    button(app, "Regenerate sentence").click().run()
    providers[2].return_value = AlternativeBatch([], [])
    button(app, "Generate alternatives").click().run()
    assert not button(app, "Generate alternatives").disabled
    assert len(app.session_state.message.alternatives) == 2
    assert any("No further distinct interpretations" in message.value for message in app.info)
    button(app, "Use and confirm alternative 1").click().run()
    assert app.session_state.message.confirmed_text == "Where is the water?"
    button(app, "Clear pictures").click().run()
    assert not app.session_state.message.history and not app.session_state.message.alternatives


def test_stale_generation_result_cannot_replace_a_new_selection(providers):
    app = start()
    draft(app)
    def changed_during_request(*args):
        app.session_state.message.add("food")
        return SentenceContent(text="Stale output", meaning="old meaning")
    providers[1].side_effect = changed_during_request
    button(app, "Regenerate sentence").click().run()
    assert app.session_state.message.draft == "I want water."
    assert any("changed during generation" in message.value for message in app.info)

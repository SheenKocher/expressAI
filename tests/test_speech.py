from io import BytesIO
from unittest.mock import patch

import pytest
from gtts import gTTSError

from expressai.errors import ServiceError
from expressai.speech import synthesize_english


@pytest.mark.parametrize("text", ["I want water.", "  Please read [the label].  ", "I’m thirsty — please help. " * 30])
def test_exact_text_to_gtts_mp3_in_memory(text):
    with patch("expressai.speech.gTTS") as factory:
        def write(fp):
            assert isinstance(fp, BytesIO)
            fp.write(b"ID3-mp3-fixture")
        factory.return_value.write_to_fp.side_effect = write
        assert synthesize_english(text) == b"ID3-mp3-fixture"
        kwargs = factory.call_args.kwargs
        assert kwargs["text"] == text
        assert kwargs["lang"] == "en" and kwargs["timeout"] == (5, 30)
        assert kwargs["pre_processor_funcs"] == []


def test_partial_audio_never_escapes_a_failed_synthesis():
    with patch("expressai.speech.gTTS") as factory:
        def write(fp):
            fp.write(b"partial")
            raise gTTSError("private provider detail")
        factory.return_value.write_to_fp.side_effect = write
        with pytest.raises(ServiceError) as error:
            synthesize_english("Confirmed message")
        assert error.value.code == "speech_error"
        assert "private provider detail" not in str(error.value)


@pytest.mark.parametrize("text", ["", "   ", "a" * 4001])
def test_invalid_input_never_calls_google(text):
    with patch("expressai.speech.gTTS") as factory:
        with pytest.raises(ServiceError):
            synthesize_english(text)
        factory.assert_not_called()


def test_empty_audio_is_a_retriable_error():
    with patch("expressai.speech.gTTS"):
        with pytest.raises(ServiceError) as error:
            synthesize_english("Hello")
        assert error.value.retryable

from io import BytesIO

from gtts import gTTS, gTTSError
from requests.exceptions import RequestException

from expressai.errors import ServiceError
from expressai.schemas import MAX_MESSAGE


def synthesize_english(confirmed_text: str) -> bytes:
    """Called only after the UI verifies the confirmation snapshot. No key needed."""
    if not confirmed_text.strip() or len(confirmed_text) > MAX_MESSAGE:
        raise ServiceError("Confirm a message between 1 and 4,000 characters.", retryable=False)
    try:
        buffer = BytesIO()
        gTTS(text=confirmed_text, lang="en", lang_check=False, tld="com", slow=False,
             pre_processor_funcs=[], timeout=(5, 30)).write_to_fp(buffer)
        audio = buffer.getvalue()
        if not audio:
            raise ValueError("Empty audio")
        return audio
    except (gTTSError, RequestException, ValueError, AssertionError, OSError):
        raise ServiceError("English speech could not be generated. Check your internet connection and click Read aloud to retry. Your confirmed message is preserved.", code="speech_error") from None

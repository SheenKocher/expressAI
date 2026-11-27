from collections import Counter

import streamlit as st

from expressai import services, speech
from expressai.errors import ServiceError
from expressai.library import ROOT, load_library
from expressai.schemas import MAX_MESSAGE, MAX_PICTURES
from expressai.state import MessageState

st.set_page_config(page_title="ExpressAI · Your words, your choice", page_icon="💬", layout="wide")
st.html("""<style>
  .stButton button { min-height: 3rem; font-size: 1rem; }
  .stButton button:focus-visible { outline: 3px solid #155E75; outline-offset: 3px; }
</style>""")


@st.cache_data
def library():
    return load_library()


if st.session_state.get("app_version") != 2:
    st.session_state.update(app_version=2, message=MessageState(), editor="", models=[],
                            api_key="", key_input="", model=None, notice=None, connection_notice=None, busy=False)
state = st.session_state.message


def notify(message, kind="error"):
    st.session_state.notice = (kind, message)


def change_picture(action, *args):
    try:
        getattr(state, action)(*args)
        st.session_state.notice = None
    except ValueError as exc:
        notify(str(exc))


def connect(refresh=False):
    key = st.session_state.api_key if refresh else st.session_state.key_input.strip()
    if not key:
        st.session_state.connection_notice = ("warning", "Enter your Groq API key to connect.")
        return
    st.session_state.api_key = ""
    st.session_state.models = []
    st.session_state.busy = True
    try:
        with st.spinner("Checking available Groq models…"):
            models = services.list_models(key)
        st.session_state.api_key = key
        st.session_state.models = models
        if st.session_state.get("model") not in models:
            st.session_state.model = models[0] if models else None
        st.session_state.key_input = ""
        st.session_state.connection_notice = None
    except ServiceError as exc:
        st.session_state.connection_notice = ("error", str(exc))
    finally:
        st.session_state.busy = False


def disconnect():
    st.session_state.api_key = st.session_state.key_input = ""
    st.session_state.models = []
    st.session_state.model = None
    st.session_state.connection_notice = ("info", "Disconnected. Your message is preserved; confirmed English speech still works.")


def generate(alternatives=False):
    if st.session_state.busy:
        return
    model, key = st.session_state.model, st.session_state.api_key
    if not state.selections or not key or model not in st.session_state.models:
        notify("Choose pictures and connect with an available sentence model first.")
        return
    revision, draft = state.revision, state.draft
    items = [{"keyword": by_id[s.pictogram_id].keyword, "category": by_id[s.pictogram_id].category} for s in state.selections]
    st.session_state.busy = True
    try:
        with st.spinner("Finding and checking new interpretations…" if alternatives else "Building your sentence…"):
            if alternatives:
                result = services.generate_alternatives(key, model, items, draft, list(state.history))
            else:
                result = services.generate_sentence(key, model, items)
        if (state.revision, state.draft, st.session_state.model, st.session_state.api_key) != (revision, draft, model, key):
            notify("Your message or connection changed during generation. Please generate again.", "info")
            return
        if alternatives:
            added = state.accept_batch(result)
            notify(f"Added {added} new alternative(s). Earlier alternatives remain available." if added else "No further distinct interpretations found for these pictures.", "info")
        else:
            state.generated(result.text, result.meaning)
            st.session_state.editor = state.draft
            st.session_state.notice = None
    except (ServiceError, ValueError) as exc:
        notify(str(exc))
    finally:
        st.session_state.busy = False


def edit():
    state.edit(st.session_state.editor)
    st.session_state.notice = None


def confirm(alternative_id=None):
    try:
        if alternative_id is None:
            state.confirm()
        else:
            state.choose_alternative(alternative_id)
            st.session_state.editor = state.draft
        st.session_state.notice = None
    except ValueError as exc:
        notify(str(exc))


def speak():
    if st.session_state.busy:
        return
    st.session_state.busy = True
    try:
        cache_key = state.cache_key()
        audio = state.audio if cache_key == state.audio_key else None
        if audio is None:
            with st.spinner("Preparing English speech…"):
                audio = speech.synthesize_english(state.confirmed_text)
        state.request_playback(audio, cache_key)
        st.session_state.notice = None
    except (ServiceError, ValueError) as exc:
        notify(str(exc))
    finally:
        st.session_state.busy = False


busy = st.session_state.busy
with st.sidebar:
    st.header("Groq connection")
    st.caption("Enter a key once, then communicate using pictures without typing.")
    st.text_input("Groq API key", type="password", key="key_input", disabled=busy,
                  help="Kept only in this session. Never saved to a file or loaded from server configuration.")
    st.button("Connect", on_click=connect, disabled=busy, width="stretch")
    if st.session_state.connection_notice:
        kind, text = st.session_state.connection_notice
        getattr(st, kind)(text)
    if st.session_state.api_key:
        if st.session_state.models:
            st.success("Groq connected — choose your model in the main panel.")
        else:
            st.warning("Key accepted, but no compatible sentence models were returned.")
        st.button("Refresh models", on_click=connect, args=(True,), disabled=busy, width="stretch")
        st.button("Disconnect", on_click=disconnect, disabled=busy, width="stretch")
    st.divider()
    st.caption("English · Local academic prototype")
    st.caption("Selected words, drafts, and alternative history go to Groq. Confirmed speech text goes to Google's speech interface through gTTS. Pictures stay local.")
    st.caption("Messages and keys are not saved to disk. Reloading or closing a session may lose your message.")

st.title("ExpressAI")
st.write("Your pictures. Your words. Your choice.")
st.caption("Choose pictures, review your sentence, then confirm it before reading aloud.")

with st.container(border=True):
    st.subheader("Sentence model")
    st.selectbox("Choose a Groq model", st.session_state.models, key="model",
                 disabled=busy or not st.session_state.models,
                 placeholder="No compatible models returned" if st.session_state.api_key else "Connect in the sidebar to load models")
    if st.session_state.models:
        st.caption(f"{len(st.session_state.models)} supported model(s) available. Speech uses gTTS and does not require a Groq key.")
    elif st.session_state.api_key:
        st.warning("No compatible sentence models are available. Refresh models or check your Groq model access.")
    else:
        st.caption("Enter your Groq key and click Connect in the sidebar. No key is needed to choose pictures.")

if st.session_state.notice:
    kind, text = st.session_state.notice
    getattr(st, kind)(text)

try:
    pictures = library()
except (OSError, ValueError):
    st.error("The local picture library is not ready. Follow the validation instructions in README.md.")
    st.stop()
by_id = {p.id: p for p in pictures}

st.header("Build your message")
if not state.selections:
    st.info("Choose a picture below to start. You can choose the same picture more than once.")
else:
    st.write(" · ".join(by_id[s.pictogram_id].keyword for s in state.selections))
    for start in range(0, len(state.selections), 4):
        for position, (column, item) in enumerate(zip(st.columns(4), state.selections[start:start + 4]), start=start):
            picture = by_id[item.pictogram_id]
            with column.container(border=True):
                st.image(str(ROOT / picture.image), width=100, alt=picture.keyword)
                st.write(f"**{position + 1}. {picture.keyword}**")
                st.button(f"Move {picture.keyword} left", key=f"left_{item.occurrence_id}", disabled=busy or position == 0, on_click=change_picture, args=("move", item.occurrence_id, -1), width="stretch")
                st.button(f"Move {picture.keyword} right", key=f"right_{item.occurrence_id}", disabled=busy or position == len(state.selections) - 1, on_click=change_picture, args=("move", item.occurrence_id, 1), width="stretch")
                st.button(f"Remove {picture.keyword}", key=f"remove_{item.occurrence_id}", disabled=busy, on_click=change_picture, args=("remove", item.occurrence_id), width="stretch")

can_generate = bool(not busy and state.selections and st.session_state.api_key and st.session_state.get("model") in st.session_state.models)
left, right = st.columns(2)
left.button("Regenerate sentence" if state.draft_revision is not None else "Generate sentence", type="primary", disabled=not can_generate, on_click=generate, width="stretch")
right.button("Clear pictures", disabled=busy or not state.selections, on_click=change_picture, args=("clear",), width="stretch")

if state.draft or state.draft_revision is not None:
    st.header("Review your sentence")
    if state.outdated:
        st.warning("Your pictures changed. This is an earlier draft. Regenerate it, or review and confirm it again.")
    review, actions = st.columns([3, 1])
    with review:
        st.text_area("Your sentence — edit if you wish", key="editor", on_change=edit, max_chars=MAX_MESSAGE, height=120, disabled=busy)
        st.caption(f"{len(state.draft):,} / {MAX_MESSAGE:,} characters · Editing requires confirmation again.")
        if state.confirmed:
            st.success("Confirmed — ready to read aloud")
    with actions:
        st.button("Generate alternatives", on_click=generate, args=(True,), disabled=not can_generate or state.outdated or not state.draft.strip(), width="stretch")
        st.button("Confirm sentence", on_click=confirm, disabled=busy or not state.draft.strip(), type="primary", width="stretch")
        st.button("🎤 Read aloud", on_click=speak, disabled=busy or not state.confirmed, width="stretch",
                  help="English speech with gTTS. Does not record audio or request microphone access.")
    if state.confirmed and state.audio:
        with st.container(key=f"playback_{state.playback_number}"):
            st.audio(state.audio, format="audio/mpeg", autoplay=state.playback_requested, alt="Confirmed English message audio")
            st.caption("If speech does not start, press Play. Replay uses the existing audio.")
        state.playback_requested = False
    if state.alternatives:
        st.subheader("Your alternatives")
        st.caption("All accepted alternatives for these pictures stay available. More requests look for different meanings, not just different wording.")
        for index, alternative in enumerate(state.alternatives):
            with st.container(border=True):
                st.text(alternative.text)
                st.button(f"Use and confirm alternative {index + 1}", key=f"alternative_{alternative.id}", disabled=busy, on_click=confirm, args=(alternative.id,))

st.divider()
st.header("Choose pictures")
category = st.selectbox("Picture category", ["All categories"] + list(dict.fromkeys(p.category for p in pictures)))
counts = Counter(s.pictogram_id for s in state.selections)
visible = [p for p in pictures if category == "All categories" or p.category == category]
for start in range(0, len(visible), 4):
    for column, picture in zip(st.columns(4), visible[start:start + 4]):
        with column.container(border=True):
            st.image(str(ROOT / picture.image), width=120, alt=picture.keyword)
            label = picture.keyword + (f" · selected {counts[picture.id]}" if counts[picture.id] else "")
            st.button(label, key=f"picture_{picture.id}", on_click=change_picture, args=("add", picture.id), width="stretch",
                      type="primary" if counts[picture.id] else "secondary", disabled=busy or len(state.selections) >= MAX_PICTURES)

st.divider()
st.caption("Pictograms: Sergio Palao · ARASAAC · Government of Aragón · CC BY-NC-SA. Noncommercial use.")
st.markdown("[Pictogram attribution and license](https://arasaac.org/terms-of-use)")

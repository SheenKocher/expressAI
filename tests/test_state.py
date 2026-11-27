import pytest

from expressai.state import MessageState
from expressai.schemas import AlternativeBatch, SentenceRecord


def confirmed():
    state = MessageState()
    state.add("water")
    state.generated("I want water.")
    state.confirm()
    key = state.cache_key()
    state.request_playback(b"audio", key)
    return state


def test_repeated_pictures_have_independent_occurrences_and_order():
    state = MessageState()
    for picture in ("water", "food", "water"):
        state.add(picture)
    first, _, last = state.selections
    assert first.occurrence_id != last.occurrence_id
    state.move(last.occurrence_id, -1)
    assert [s.pictogram_id for s in state.selections] == ["water", "water", "food"]
    state.remove(first.occurrence_id)
    assert [s.pictogram_id for s in state.selections] == ["water", "food"]


@pytest.mark.parametrize("action", ["add", "remove", "move", "clear", "edit", "generate"])
def test_changes_invalidate_confirmation_and_audio(action):
    state = confirmed()
    state.alternatives = [SentenceRecord("Water, please.", "request water")]
    if action == "add":
        state.add("food")
    elif action == "remove":
        state.remove(state.selections[0].occurrence_id)
    elif action == "move":
        state.add("food")
        state.confirm()
        state.move(state.selections[0].occurrence_id, 1)
    elif action == "clear":
        state.clear()
    elif action == "edit":
        state.edit("Please give me water.")
    else:
        state.generated("I would like water.")
    assert not state.confirmed
    assert state.audio is None
    assert bool(state.alternatives) == (action in {"edit", "generate"})
    with pytest.raises(ValueError):
        state.cache_key()


def test_stale_draft_can_be_explicitly_reconfirmed():
    state = confirmed()
    state.clear()
    assert state.draft == "I want water."
    assert state.outdated
    state.confirm()
    assert state.confirmed and not state.outdated


def test_alternative_selection_confirms_and_rejects_stale_choice():
    state = confirmed()
    alternative = SentenceRecord("Water, please.", "request water")
    state.alternatives = [alternative]
    state.choose_alternative(alternative.id)
    assert state.confirmed and state.draft == "Water, please."
    assert state.audio is None
    with pytest.raises(ValueError):
        state.choose_alternative("Old alternative")


def test_sessions_do_not_share_state_and_old_audio_cannot_be_attached():
    first, second = confirmed(), MessageState()
    assert not second.selections and not second.audio
    key = first.audio_key
    first.edit("I want food.")
    first.confirm()
    with pytest.raises(ValueError):
        first.request_playback(b"old", key)


def test_empty_or_overlong_text_cannot_be_confirmed():
    for text in ("", "   ", "a" * 4001):
        state = MessageState(draft=text)
        with pytest.raises(ValueError):
            state.confirm()


def test_brackets_are_not_an_orpheus_restriction_anymore():
    state = MessageState(draft="Please read [the label].")
    state.confirm()
    assert state.confirmed_text == "Please read [the label]."


def test_history_and_prior_alternatives_persist_until_sequence_changes():
    state = confirmed()
    first = SentenceRecord("Water is here.", "water location here")
    rejected = SentenceRecord("Water, please.", "request water")
    assert state.accept_batch(AlternativeBatch([first, rejected], [first.id])) == 1
    state.edit("I would like a drink.")
    state.generated("I need water.", "request water")
    state.choose_alternative(first.id)
    assert state.alternatives == [first]
    assert rejected in state.history
    assert any(r.text == "I would like a drink." for r in state.history)
    history = list(state.history)
    state.accept_batch(AlternativeBatch([], []))
    assert state.alternatives_exhausted and state.history == history
    assert state.alternatives == [first]
    second = SentenceRecord("Where is the water?", "ask water location")
    state.accept_batch(AlternativeBatch([second], [second.id]))
    assert state.alternatives == [first, second]
    assert not state.alternatives_exhausted
    state.add("food")
    assert not state.history and not state.alternatives


def test_invalid_batch_does_not_partially_mutate_state():
    state = confirmed()
    before = list(state.history)
    with pytest.raises(ValueError):
        state.accept_batch(AlternativeBatch([SentenceRecord("Hello")], ["unknown-id"]))
    assert state.history == before and not state.alternatives


def test_unchanged_sequence_does_not_reset_history():
    state = confirmed()
    state.move(state.selections[0].occurrence_id, -1)
    assert state.confirmed and state.history

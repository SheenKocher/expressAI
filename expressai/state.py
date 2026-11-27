"""Pure per-session state; no provider calls, credentials, or file writes."""
from dataclasses import dataclass, field
from uuid import uuid4

from expressai.schemas import AlternativeBatch, MAX_MESSAGE, MAX_PICTURES, SentenceRecord, normalized


@dataclass
class Selection:
    occurrence_id: str
    pictogram_id: str


@dataclass
class MessageState:
    selections: list[Selection] = field(default_factory=list)
    revision: int = 0
    draft: str = ""
    draft_revision: int | None = None
    history: list[SentenceRecord] = field(default_factory=list)
    alternatives: list[SentenceRecord] = field(default_factory=list)
    alternatives_exhausted: bool = False
    confirmed_text: str | None = None
    confirmed_revision: int | None = None
    audio: bytes | None = None
    audio_key: tuple | None = None
    playback_requested: bool = False
    playback_number: int = 0

    @property
    def sequence(self) -> tuple[str, ...]:
        return tuple(s.pictogram_id for s in self.selections)

    @property
    def confirmed(self) -> bool:
        return bool(self.draft.strip()) and self.draft == self.confirmed_text and self.revision == self.confirmed_revision

    @property
    def outdated(self) -> bool:
        return bool(self.draft) and self.draft_revision != self.revision

    def invalidate(self) -> None:
        self.confirmed_text = self.confirmed_revision = None
        self.audio = self.audio_key = None
        self.playback_requested = False

    def _pictures_changed(self, previous: tuple) -> None:
        if previous == self.sequence:
            return
        self.revision += 1
        self.history.clear()
        self.alternatives.clear()
        self.alternatives_exhausted = False
        self.invalidate()

    def add(self, pictogram_id: str) -> None:
        if len(self.selections) >= MAX_PICTURES:
            raise ValueError(f"A message can contain at most {MAX_PICTURES} pictures.")
        previous = self.sequence
        self.selections.append(Selection(uuid4().hex, pictogram_id))
        self._pictures_changed(previous)

    def remove(self, occurrence_id: str) -> None:
        previous = self.sequence
        self.selections = [s for s in self.selections if s.occurrence_id != occurrence_id]
        self._pictures_changed(previous)

    def move(self, occurrence_id: str, offset: int) -> None:
        previous = self.sequence
        index = next(i for i, item in enumerate(self.selections) if item.occurrence_id == occurrence_id)
        target = index + offset
        if 0 <= target < len(self.selections):
            self.selections[index], self.selections[target] = self.selections[target], self.selections[index]
        self._pictures_changed(previous)

    def clear(self) -> None:
        previous = self.sequence
        self.selections.clear()
        self._pictures_changed(previous)

    def _remember(self, record: SentenceRecord) -> None:
        # Retain different meaning descriptions as well as distinct sentences.
        fingerprint = (normalized(record.text), normalized(record.meaning))
        if not any((normalized(r.text), normalized(r.meaning)) == fingerprint for r in self.history):
            self.history.append(record)

    def edit(self, text: str) -> None:
        if text != self.draft:
            self.draft = text
            self.invalidate()
            if text.strip():
                self._remember(SentenceRecord(text=text))

    def generated(self, text: str, meaning: str = "") -> None:
        self.draft = text
        self.draft_revision = self.revision
        self._remember(SentenceRecord(text=text, meaning=meaning))
        self.invalidate()

    def accept_batch(self, batch: AlternativeBatch) -> int:
        ids = [r.id for r in batch.generated]
        if len(ids) != len(set(ids)) or len(ids) > 3 or not set(batch.accepted_ids) <= set(ids) or len(batch.accepted_ids) != len(set(batch.accepted_ids)):
            raise ValueError("Invalid alternative result")
        existing = {normalized(r.text) for r in self.history}
        added = 0
        for record in batch.generated:
            if record.id in batch.accepted_ids and normalized(record.text) not in existing:
                self.alternatives.append(record)
                added += 1
            self._remember(record)
            existing.add(normalized(record.text))
        self.alternatives_exhausted = added == 0
        return added

    def confirm(self) -> None:
        if not self.draft.strip() or len(self.draft) > MAX_MESSAGE:
            raise ValueError(f"Enter a message between 1 and {MAX_MESSAGE} characters.")
        self.confirmed_text = self.draft
        self.confirmed_revision = self.revision
        self.draft_revision = self.revision
        self._remember(SentenceRecord(text=self.draft))

    def choose_alternative(self, record_id: str) -> None:
        record = next((r for r in self.alternatives if r.id == record_id), None)
        if record is None:
            raise ValueError("This alternative is no longer available.")
        self.generated(record.text, record.meaning)
        self.confirm()

    def cache_key(self) -> tuple:
        if not self.confirmed:
            raise ValueError("Confirm the current message before reading it aloud.")
        return (self.confirmed_text, self.revision, "en", "gtts", "com", False)

    def request_playback(self, audio: bytes, key: tuple) -> None:
        if not audio or not self.confirmed or key != self.cache_key():
            raise ValueError("The message changed. Confirm it before reading aloud.")
        self.audio, self.audio_key = audio, key
        self.playback_requested = True
        self.playback_number += 1

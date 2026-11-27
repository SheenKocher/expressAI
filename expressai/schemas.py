from dataclasses import dataclass, field
import re
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field, field_validator

MAX_MESSAGE = 4000
MAX_PICTURES = 100
TEXT_MODELS = ("openai/gpt-oss-20b", "openai/gpt-oss-120b")


def normalized(text: str) -> str:
    return " ".join(re.findall(r"\w+", text.casefold()))


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Keyword(StrictModel):
    keyword: str = Field(min_length=1, max_length=80)
    category: str = Field(min_length=1, max_length=80)


class SentenceContent(StrictModel):
    text: str = Field(min_length=1, max_length=MAX_MESSAGE)
    meaning: str = Field(min_length=1, max_length=1000)

    @field_validator("text", "meaning")
    @classmethod
    def nonblank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("Blank text")
        return value.strip()


class Candidates(StrictModel):
    candidates: list[SentenceContent] = Field(max_length=3)


class SemanticReview(StrictModel):
    accepted_ids: list[str] = Field(max_length=3)


@dataclass(frozen=True)
class SentenceRecord:
    text: str
    meaning: str = ""
    id: str = field(default_factory=lambda: uuid4().hex)

    def for_prompt(self) -> dict:
        return {"text": self.text, "meaning": self.meaning}


@dataclass(frozen=True)
class AlternativeBatch:
    generated: list[SentenceRecord]
    accepted_ids: list[str]

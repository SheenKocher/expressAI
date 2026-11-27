import json
from pathlib import Path

from PIL import Image
from pydantic import Field

from expressai.schemas import StrictModel

ROOT = Path(__file__).resolve().parents[1]


class Pictogram(StrictModel):
    id: str = Field(pattern=r"^[a-z][a-z0-9_-]*$")
    keyword: str
    category: str
    image: str
    arasaac_id: int
    source_url: str
    author: str
    owner: str
    license: str
    license_url: str
    reviewed: bool


def load_library(root: Path = ROOT, verify_images: bool = False) -> list[Pictogram]:
    entries = [Pictogram.model_validate(item) for item in json.loads((root / "data/pictograms.json").read_text())]
    if not 60 <= len(entries) <= 80 or len({p.id for p in entries}) != len(entries):
        raise ValueError("Expected 60–80 uniquely identified pictograms")
    for entry in entries:
        path = (root / entry.image).resolve()
        if not path.is_relative_to((root / "assets/pictograms").resolve()) or not path.is_file():
            raise ValueError(f"Missing or invalid image: {entry.id}")
        if not entry.reviewed or not all((entry.author, entry.owner, entry.license, entry.source_url)):
            raise ValueError(f"Unreviewed or unattributed image: {entry.id}")
        if verify_images:
            with Image.open(path) as image:
                image.verify()
    return entries

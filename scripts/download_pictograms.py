"""One-time ARASAAC acquisition. Candidates are NOT approved automatically.

python scripts/download_pictograms.py candidates
python scripts/download_pictograms.py finalize
python scripts/download_pictograms.py validate
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import json
from pathlib import Path
import shutil
import sys
from urllib.parse import quote
from uuid import uuid4

import httpx
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from expressai.library import load_library  # noqa: E402

CACHE = ROOT / "data/candidates"
VOCABULARY = {
    "People": ["I", "you", "we", "mother", "father", "friend", "person"],
    "Actions": ["want", "go", "eat", "drink", "play", "read", "help"],
    "Basic needs": ["toilet", "sleep", "rest", "wash", "hungry", "thirsty", "break"],
    "Emotions": ["happy", "sad", "angry", "scared", "tired", "calm", "excited"],
    "Health": ["pain", "sick", "medicine", "doctor", "nurse", "hot", "cold"],
    "Body": ["head", "stomach", "hand", "foot", "mouth", "ear", "eye"],
    "Objects": ["book", "phone", "bed", "chair", "clothes", "ball", "toy"],
    "Places": ["home", "school", "hospital", "park", "shop", "outside", "here"],
    "Responses": ["yes", "no", "not", "please", "thank you", "more", "finished"],
    "Food and drink": ["water", "food", "bread", "rice", "apple", "milk", "banana"],
}


def slug(word):
    return word.lower().replace(" ", "-")


def fetch(url: str, path: Path):
    if path.exists():
        return
    with httpx.Client(timeout=30, follow_redirects=True) as client:
        response = client.get(url)
        response.raise_for_status()
    temporary = path.with_suffix(path.suffix + f".{uuid4().hex}.part")
    temporary.write_bytes(response.content)
    temporary.replace(path)


def candidates_for(item):
    category, word = item
    key = slug(word)
    try:
        search = CACHE / f"{key}.json"
        fetch(f"https://api.arasaac.org/v1/pictograms/en/search/{quote(word)}", search)
        results = json.loads(search.read_text())
        def rank(result):
            exact = any(k["keyword"].casefold() == word.casefold() for k in result["keywords"])
            return (not exact, not result.get("schematic", False), not result.get("aac", False))
        choices = sorted(results, key=rank)[:3]
        if not choices:
            raise ValueError("No search results; adjust the keyword/search before finalizing")
        for choice in choices:
            pid = choice["_id"]
            fetch(f"https://static.arasaac.org/pictograms/{pid}/{pid}_500.png", CACHE / f"{pid}.png")
        return {"id": key, "keyword": word, "category": category, "candidates": [
            {"arasaac_id": c["_id"], "keywords": [k["keyword"] for k in c["keywords"]], "categories": c["categories"]}
            for c in choices
        ]}
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        return {"id": key, "keyword": word, "category": category, "error": str(exc)}


def make_sheets(rows):
    for start in range(0, len(rows), 10):
        page = Image.new("RGB", (1000, 10 * 155), "white")
        draw = ImageDraw.Draw(page)
        for row_index, row in enumerate(rows[start:start + 10]):
            y = row_index * 155
            draw.text((5, y + 10), f"{row['id']}\n{row['category']}", fill="black")
            for column, choice in enumerate(row.get("candidates", [])):
                x = 160 + column * 280
                with Image.open(CACHE / f"{choice['arasaac_id']}.png") as original:
                    picture = original.convert("RGBA")
                    picture.thumbnail((115, 115))
                    page.paste(picture, (x, y), picture)
                draw.text((x + 120, y + 15), str(choice["arasaac_id"]), fill="black")
                label = ", ".join(choice["keywords"])[:60]
                draw.text((x, y + 120), label[:38], fill="black")
            draw.line((0, y + 154, 1000, y + 154), fill="#cccccc")
        page.save(CACHE / f"review-{start // 10 + 1}.jpg")


def candidates():
    CACHE.mkdir(parents=True, exist_ok=True)
    items = [(category, word) for category, words in VOCABULARY.items() for word in words]
    with ThreadPoolExecutor(max_workers=4) as pool:
        rows = list(pool.map(candidates_for, items))
    (CACHE / "manifest.json").write_text(json.dumps(rows, indent=2) + "\n")
    make_sheets(rows)
    failures = [r for r in rows if "error" in r]
    print(f"Prepared {len(rows) - len(failures)}/{len(rows)} keywords. Review data/candidates/review-*.jpg.")
    print("Record selected IDs and review notes in data/approved_pictograms.json, then run finalize.")
    for row in failures:
        print(f"FAILED {row['id']}: {row['error']}")
    return bool(failures)


def finalize():
    approved = json.loads((ROOT / "data/approved_pictograms.json").read_text())
    expected = {slug(w): (w, c) for c, words in VOCABULARY.items() for w in words}
    if set(approved) != set(expected):
        raise ValueError("Approval manifest must cover all vocabulary entries")
    target = ROOT / "assets/pictograms"
    target.mkdir(parents=True, exist_ok=True)
    entries = []
    for key, approval in approved.items():
        if not approval.get("review_note"):
            raise ValueError(f"Missing visual review note: {key}")
        pid = int(approval["arasaac_id"])
        source = CACHE / f"{pid}.png"
        CACHE.mkdir(parents=True, exist_ok=True)
        fetch(f"https://static.arasaac.org/pictograms/{pid}/{pid}_500.png", source)
        with Image.open(source) as image:
            image.verify()
        shutil.copyfile(source, target / f"{key}.png")
        word, category = expected[key]
        entries.append({
            "id": key, "keyword": word, "category": category,
            "image": f"assets/pictograms/{key}.png", "arasaac_id": pid,
            "source_url": f"https://arasaac.org/pictograms/en/{pid}",
            "author": "Sergio Palao", "owner": "Government of Aragón",
            "license": "CC BY-NC-SA", "license_url": "https://arasaac.org/terms-of-use",
            "reviewed": True,
        })
    (ROOT / "data/pictograms.json").write_text(json.dumps(entries, indent=2, ensure_ascii=False) + "\n")
    load_library(verify_images=True)
    print(f"Finalized and validated {len(entries)} reviewed pictograms.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["candidates", "finalize", "validate"])
    args = parser.parse_args()
    if args.action == "candidates":
        sys.exit(candidates())
    elif args.action == "finalize":
        finalize()
    else:
        print(f"Validated {len(load_library(verify_images=True))} local pictograms.")

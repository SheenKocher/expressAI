from expressai.library import load_library


def test_reviewed_local_library():
    entries = load_library(verify_images=True)
    assert len(entries) == 70
    keywords = {entry.keyword for entry in entries}
    assert {"I", "want", "water", "pain", "head", "not", "food"} <= keywords
    assert len({entry.category for entry in entries}) == 10

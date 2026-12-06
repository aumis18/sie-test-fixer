from sie_fixer.chunking import chunk_tree
from sie_fixer.config import SAMPLE_DIR
from sie_fixer.fakes import FakePerception
from sie_fixer.retrieval import retrieve


def test_chunker_finds_seeded_functions():
    chunks = chunk_tree(SAMPLE_DIR / "src")
    ids = {chunk.id for chunk in chunks}
    assert "src/wharf/zones.py::bands" in ids
    assert "src/wharf/dimweight.py::_ceil_pounds" in ids
    assert "src/wharf/tracking.py::allowed_hops" in ids
    assert "src/wharf/labels.py::check_digit" in ids
    assert "src/wharf/surcharges.py::is_peak_window" in ids
    assert len(chunks) >= 40


def test_fake_ranker_prefers_the_overlapping_chunk():
    chunks = chunk_tree(SAMPLE_DIR / "src")
    found = retrieve(
        "The printed barcode number fails the carrier check digit",
        chunks,
        FakePerception(),
    )
    assert found.rerank.ids[0] == "src/wharf/labels.py::check_digit"
    assert found.encode_model == "fake-encoder"

from matcher.data_gen import generate_all

FILES = ["candidates.jsonl", "jobs.jsonl", "outcomes.jsonl"]


def test_same_seed_is_byte_identical(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    generate_all(a, seed=42)
    generate_all(b, seed=42)
    for name in FILES:
        assert (a / name).read_bytes() == (b / name).read_bytes()


def test_different_seed_differs(tmp_path):
    a, b = tmp_path / "a", tmp_path / "b"
    generate_all(a, seed=42)
    generate_all(b, seed=7)
    assert (a / "candidates.jsonl").read_bytes() != (b / "candidates.jsonl").read_bytes()


def test_row_counts(tmp_path):
    generate_all(tmp_path, seed=42)
    assert len((tmp_path / "candidates.jsonl").read_text().splitlines()) == 300
    assert len((tmp_path / "jobs.jsonl").read_text().splitlines()) == 60
    assert len((tmp_path / "outcomes.jsonl").read_text().splitlines()) == 1200
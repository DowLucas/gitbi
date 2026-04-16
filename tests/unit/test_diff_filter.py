from gitbi.diff_filter import DiffFilter


def test_exclude_by_suffix():
    f = DiffFilter(excluded_suffixes=[".lock"], excluded_paths=[], max_bytes=1_000_000)
    assert f.should_skip_file("pnpm-lock.yaml") is False  # not suffix
    assert f.should_skip_file("a.lock") is True


def test_exclude_by_path_prefix():
    f = DiffFilter(excluded_suffixes=[], excluded_paths=["node_modules/"], max_bytes=1_000_000)
    assert f.should_skip_file("node_modules/foo.js") is True
    assert f.should_skip_file("src/app.js") is False


def test_truncate_large_diff():
    f = DiffFilter(excluded_suffixes=[], excluded_paths=[], max_bytes=10)
    truncated, was_truncated = f.truncate_diff("x" * 50)
    assert len(truncated) <= 50  # plus marker line
    assert was_truncated is True


def test_small_diff_not_truncated():
    f = DiffFilter(excluded_suffixes=[], excluded_paths=[], max_bytes=100)
    out, truncated = f.truncate_diff("hello")
    assert out == "hello"
    assert truncated is False

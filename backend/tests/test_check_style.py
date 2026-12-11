from pathlib import Path

from tools.check_style import find_violations, main

PLAIN = Path("t.py")


def test_flags_lambda() -> None:
    assert find_violations(PLAIN, "f = lambda x: x\n") == ["t.py:1: lambda"]


def test_flags_list_comprehension() -> None:
    assert find_violations(PLAIN, "xs = [i for i in range(3)]\n") == ["t.py:1: list comprehension"]


def test_flags_dict_set_and_generator_comprehensions() -> None:
    source = (
        "a = {i: i for i in range(3)}\nb = {i for i in range(3)}\nc = sum(i for i in range(3))\n"
    )
    assert find_violations(PLAIN, source) == [
        "t.py:1: dict comprehension",
        "t.py:2: set comprehension",
        "t.py:3: generator expression",
    ]


def test_flags_comment() -> None:
    assert find_violations(PLAIN, "x = 1  # note\n") == ["t.py:1: comment"]


def test_flags_docstring() -> None:
    source = 'def f() -> None:\n    """Does a thing."""\n'
    assert find_violations(PLAIN, source) == ["t.py:2: docstring"]


def test_flags_module_and_class_docstring() -> None:
    source = '"""Module."""\n\n\nclass A:\n    """Class."""\n'
    assert find_violations(PLAIN, source) == ["t.py:1: docstring", "t.py:5: docstring"]


def test_flags_map_call() -> None:
    assert find_violations(PLAIN, "ys = list(map(str, [1]))\n") == ["t.py:1: map call"]


def test_flags_file_over_100_lines() -> None:
    source = "x = 1\n" * 101
    assert find_violations(PLAIN, source) == ["t.py:1: file over 100 lines"]


def test_blank_lines_do_not_count_toward_length() -> None:
    assert find_violations(PLAIN, "x = 1\n\n" * 100) == []


def test_allows_plain_loop() -> None:
    source = (
        "def f(items: list[int]) -> int:\n"
        "    total = 0\n"
        "    for item in items:\n"
        "        total += item\n"
        "    return total\n"
    )
    assert find_violations(PLAIN, source) == []


def test_schemas_file_exempt_from_length() -> None:
    assert find_violations(Path("app/schemas.py"), "x = 1\n" * 150) == []


def test_tests_dir_exempt_from_length_only() -> None:
    path = Path("tests/test_x.py")
    assert find_violations(path, "x = 1\n" * 150) == []
    assert find_violations(path, "f = lambda: 1\n") == ["tests/test_x.py:1: lambda"]


def test_main_skips_missing_dirs_and_reports_findings(tmp_path: Path) -> None:
    (tmp_path / "bad.py").write_text("f = lambda: 1\n", encoding="utf-8")
    good = tmp_path / "good"
    good.mkdir()
    (good / "ok.py").write_text("x = 1\n", encoding="utf-8")
    missing = str(tmp_path / "missing")
    assert main([str(good), missing]) == 0
    assert main([str(tmp_path), missing]) == 1

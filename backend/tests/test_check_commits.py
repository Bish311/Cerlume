from tools.check_commits import check_message

LONG_SUBJECT = "feat(search): " + "x" * 59


def test_accepts_conventional_subject() -> None:
    assert check_message("feat(search): merge results with rrf") == []


def test_accepts_subject_without_scope() -> None:
    assert check_message("ci: add docker dev stack") == []


def test_rejects_vague_subject() -> None:
    assert check_message("wip") != []


def test_rejects_banned_subject_even_with_valid_shape() -> None:
    assert check_message("fix: fixes") != []


def test_rejects_unknown_type() -> None:
    assert check_message("feature: add search") != []


def test_rejects_subject_over_72_chars() -> None:
    assert check_message(LONG_SUBJECT) != []


def test_accepts_subject_of_exactly_72_chars() -> None:
    assert check_message(LONG_SUBJECT[:72]) == []


def test_rejects_co_author_trailer() -> None:
    assert check_message("fix: x\n\nCo-Authored-By: Release Bot <release@example.com>") != []


def test_rejects_banned_words_in_body_case_insensitively() -> None:
    for word in ("Co-Authored-By", "GENERATED WITH some tool"):
        assert check_message(f"fix: x\n\n{word}") != []

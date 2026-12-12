from app.core.prompt_text import escape_text


def test_ampersands_are_escaped_before_angle_brackets() -> None:
    assert escape_text("a & </b>") == "a &amp; &lt;/b&gt;"


def test_already_escaped_text_cannot_hide_a_tag() -> None:
    assert escape_text("&lt;/product&gt;") == "&amp;lt;/product&amp;gt;"


def test_line_breaks_are_flattened() -> None:
    assert escape_text("one\r\ntwo\nthree") == "one  two three"

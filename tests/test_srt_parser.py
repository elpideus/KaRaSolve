import pytest
from karasolve.pipeline.srt_parser import parse


def test_parse_basic_srt():
    srt = (
        "1\n"
        "00:00:01,000 --> 00:00:03,000\n"
        "Hello world\n"
        "\n"
        "2\n"
        "00:00:04,000 --> 00:00:06,000\n"
        "Goodbye world\n"
    )
    assert parse(srt) == ["Hello", "world", "Goodbye", "world"]


def test_parse_strips_html_tags():
    srt = (
        "1\n"
        "00:00:01,000 --> 00:00:02,000\n"
        "<i>Hello</i> <b>world</b>\n"
    )
    assert parse(srt) == ["Hello", "world"]


def test_parse_strips_font_tags():
    srt = (
        "1\n"
        "00:00:01,000 --> 00:00:02,000\n"
        '<font color="#ffffff">Test</font>\n'
    )
    assert parse(srt) == ["Test"]


def test_parse_empty_string_returns_empty():
    assert parse("") == []


def test_parse_whitespace_only_returns_empty():
    assert parse("   \n\n\t\n") == []


def test_parse_malformed_missing_timestamp_skips_number_line():
    # Entry with no timestamp — number line and text line both appear
    # Number line is skipped; text is parsed
    srt = "1\nSome text here\n"
    assert parse(srt) == ["Some", "text", "here"]


def test_parse_windows_line_endings():
    srt = "1\r\n00:00:01,000 --> 00:00:02,000\r\nHello world\r\n"
    assert parse(srt) == ["Hello", "world"]


def test_parse_multiline_entry():
    srt = (
        "1\n"
        "00:00:01,000 --> 00:00:03,000\n"
        "First line\n"
        "Second line\n"
    )
    assert parse(srt) == ["First", "line", "Second", "line"]


def test_parse_dot_decimal_timestamp():
    # Some exporters use '.' instead of ',' as decimal separator
    srt = (
        "1\n"
        "00:00:01.000 --> 00:00:02.000\n"
        "Hello\n"
    )
    assert parse(srt) == ["Hello"]


def test_parse_numeric_text_line_is_kept():
    # A subtitle whose text is a bare number must not be discarded
    srt = (
        "1\n"
        "00:00:01,000 --> 00:00:02,000\n"
        "3\n"
    )
    assert parse(srt) == ["3"]

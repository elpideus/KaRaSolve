from unittest.mock import MagicMock

from karasolve.pipeline.coloring import apply_colored_text, _build_cls_settings


def test_single_range_yellow():
    result = _build_cls_settings("hello", [(0, 4, 1.0, 1.0, 0.0)])
    assert "2401" in result   # R
    assert "2402" in result   # G
    assert "2403" in result   # B
    assert "Value = 1.0" in result  # R=1 and G=1 present
    assert '"hello"' in result


def test_zero_value_omits_value_key():
    result = _build_cls_settings("hi", [(0, 1, 0.0, 0.0, 0.0)])
    # All zero — no "Value =" should appear
    assert "Value = 0" not in result


def test_text_is_escaped():
    result = _build_cls_settings('say "hi"', [(0, 2, 1.0, 0.0, 0.0)])
    assert '\\"hi\\"' in result


def test_newline_in_text_is_escaped():
    # Literal newline in string value would break Fusion's .setting parser.
    result = _build_cls_settings("hello\nworld", [(0, 4, 1.0, 0.0, 0.0)])
    text_value_line = [l for l in result.splitlines() if "hello" in l][0]
    assert "\n" not in text_value_line  # no literal newline inside the quoted value
    assert "\\n" in text_value_line     # escaped as \n instead


def test_char_indices_appear_in_output():
    result = _build_cls_settings("hello world", [(6, 10, 0.0, 1.0, 0.0)])
    assert "6" in result
    assert "10" in result


def test_settings_contains_tool_wrapper():
    result = _build_cls_settings("x", [(0, 0, 1.0, 0.0, 0.0)])
    assert "StyledTextCLS" in result
    assert "CharacterLevelStyling1" in result
    assert "Tools = ordered()" in result


def test_apply_colored_text_sets_textplus_text_before_styling():
    comp = MagicMock()
    textplus = MagicMock()
    cls_tool = MagicMock()
    cls_output = MagicMock()
    styled_input = MagicMock()
    comp.GetToolList.return_value = {}
    comp.AddTool.return_value = cls_tool
    cls_tool.GetOutputList.return_value = {1: cls_output}
    textplus.GetInputList.return_value = {229: styled_input}

    apply_colored_text(comp, textplus, "hello world", [(0, 4, 1.0, 1.0, 0.0)])

    assert textplus.StyledText == "hello world"

"""Per-character text coloring via Fusion's StyledTextCLS tool.

Creates a Character Level Styling node, loads a .setting file with color
ranges, and connects it to a TextPlus node's styled text input (key 229).
"""
from __future__ import annotations
import os
import tempfile

_PROP_R, _PROP_G, _PROP_B = 2401, 2402, 2403
_DEBUG_LOG = os.path.join(os.path.expanduser("~"), "karasolve_cls_debug.log")


def _debug_log(msg: str) -> None:
    with open(_DEBUG_LOG, "a", encoding="utf-8") as f:
        f.write(msg + "\n")


def apply_colored_text(
    comp: object,
    textplus: object,
    text: str,
    color_ranges: list[tuple[int, int, float, float, float]],
) -> None:
    """Apply per-character colors to a TextPlus node via a StyledTextCLS node.

    Args:
        comp: Fusion composition object.
        textplus: The TextPlus tool to style.
        text: The full text to display.
        color_ranges: List of (char_start, char_end, r, g, b) tuples.
            char_start/char_end are 0-based inclusive character indices.
            r, g, b are 0.0-1.0 float values.

    Note:
        Uses comp.Lock()/comp.Unlock().  Fusion swallows exceptions inside
        Lock blocks — this acts as a transaction mechanism.  Do not remove.
    """
    textplus.StyledText = text
    comp.Lock()
    try:
        for t in list(comp.GetToolList(False, "StyledTextCLS").values()):
            t.Delete()

        textplus.StyledText = text
        cls_tool = comp.AddTool("StyledTextCLS", -32768, -32768)
        settings = _build_cls_settings(text, color_ranges)
        _debug_log(f"color_ranges={color_ranges}\nsettings=\n{settings}\n")

        tmp = tempfile.NamedTemporaryFile(
            suffix=".setting", delete=False, mode="w", encoding="utf-8"
        )
        tmp.write(settings)
        tmp.close()
        try:
            cls_tool.LoadSettings(tmp.name)
        finally:
            os.unlink(tmp.name)

        cls_output = cls_tool.GetOutputList()[1]
        styled_input = textplus.GetInputList().get(229)
        if cls_output is None or styled_input is None:
            print(f"[KaRaSolve] Warning: CLS connection failed (output={cls_output}, input={styled_input})")
            return
        styled_input.ConnectTo(cls_output)
    finally:
        comp.Unlock()


def _build_cls_settings(
    text: str,
    color_ranges: list[tuple[int, int, float, float, float]],
) -> str:
    """Generate Fusion .setting file content for StyledTextCLS.

    Property IDs: 2401=red, 2402=green, 2403=blue.
    Zero-value channels omit the Value field (Fusion treats 0.0 as default).
    """
    entries = []
    for start, end, r, g, b in color_ranges:
        for prop, val in ((_PROP_R, r), (_PROP_G, g), (_PROP_B, b)):
            entries.append(f"                    {{ {prop}, {start}, {end}, Value = {val} }}")
    array_body = ",\n".join(entries)
    escaped_text = text.replace('"', '\\"').replace('\n', '\\n')
    return f"""{{
    Tools = ordered() {{
        CharacterLevelStyling1 = StyledTextCLS {{
            Inputs = {{
                Text = Input {{ Value = "{escaped_text}", }},
                CharacterLevelStyling = Input {{
                    Value = StyledText {{
                        Array = {{
{array_body}
                        }},
                        Value = ""
                    }},
                }}
            }},
        }}
    }}
}}"""

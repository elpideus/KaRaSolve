"""Temporary test script: places a 3-second Text+ clip at the timeline start
with "This is a COLORED word" — white text, "COLORED" in green.

Run from Workspace > Scripts in DaVinci Resolve.
"""
import sys
import os
import tempfile
sys.path.insert(0, r"S:\Development\KaRaSolve")

from karasolve import resolve_bridge

_TEXT        = "This is a COLORED word"
_GREEN_START = 10   # 'C' in "COLORED"
_GREEN_END   = 16   # 'D' in "COLORED" (inclusive)

_PROP_R, _PROP_G, _PROP_B = 2401, 2402, 2403


def main() -> None:
    rc = resolve_bridge.connect()
    timeline   = rc.timeline
    media_pool = rc.media_pool

    root      = media_pool.GetRootFolder()
    clips     = root.GetClipList() or []
    templates = [c for c in clips if c.GetClipProperty("Type") == "Fusion Title"]
    if not templates:
        print("[test] No Text+ template in Media Pool root.")
        return

    fps      = float(timeline.GetSetting("timelineFrameRate"))
    duration = int(3 * fps)
    result = media_pool.AppendToTimeline([{
        "mediaPoolItem": templates[0],
        "startFrame":    0,
        "endFrame":      duration,
        "trackIndex":    1,
        "recordFrame":   timeline.GetStartFrame(),
    }])
    if not result or result[0] is None:
        print("[test] Failed to place clip.")
        return

    item = result[0]
    comp = _get_comp(item)
    if comp is None:
        print("[test] Could not access Fusion comp.")
        return

    tool = comp.FindToolByID("TextPlus")
    if tool is None:
        print("[test] No TextPlus tool found.")
        return

    _apply_colored_text(comp, tool)
    print("[test] Done.")


def _apply_colored_text(comp: object, textplus: object) -> None:
    comp.Lock()
    try:
        for existing in list(comp.GetToolList(False, "StyledTextCLS").values()):
            existing.Delete()

        cls_tool = comp.AddTool("StyledTextCLS", -32768, -32768)

        settings = _build_cls_settings(
            _TEXT,
            color_ranges=[(_GREEN_START, _GREEN_END, 0.0, 1.0, 0.0)],
        )
        tmp = tempfile.NamedTemporaryFile(
            suffix=".setting", delete=False, mode="w", encoding="utf-8"
        )
        tmp.write(settings)
        tmp.close()
        try:
            cls_tool.LoadSettings(tmp.name)
        finally:
            os.unlink(tmp.name)

        cls_output   = cls_tool.GetOutputList()[1]
        styled_input = textplus.GetInputList().get(229)
        if styled_input is not None and cls_output is not None:
            styled_input.ConnectTo(cls_output)
        else:
            print(f"[test] Connection failed: input={styled_input} output={cls_output}")
    finally:
        comp.Unlock()


def _build_cls_settings(text: str, color_ranges: list) -> str:
    entries = []
    for start, end, r, g, b in color_ranges:
        for prop, val in ((_PROP_R, r), (_PROP_G, g), (_PROP_B, b)):
            if val == 0.0:
                entries.append(f"                    {{ {prop}, {start}, {end} }}")
            else:
                entries.append(f"                    {{ {prop}, {start}, {end}, Value = {val} }}")
    array_body   = ",\n".join(entries)
    escaped_text = text.replace('"', '\\"')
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


def _get_comp(item: object) -> object | None:
    for idx in (1, 0):
        comp = item.GetFusionCompByIndex(idx)
        if comp is not None:
            return comp
    return None


if __name__ == "__main__":
    main()

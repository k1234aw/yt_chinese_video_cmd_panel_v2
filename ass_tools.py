from pathlib import Path
import unicodedata

from subtitle_tools import read_srt, clamp_overlaps


def ass_time(seconds):
    cs = max(0, int(round(seconds * 100)))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    s, cs = divmod(cs, 100)
    return f"{h}:{m:02}:{s:02}.{cs:02}"


def ass_escape(text):
    return (
        text.replace("\\", r"\\")
        .replace("{", r"\{")
        .replace("}", r"\}")
        .replace("\r\n", "\n")
        .replace("\r", "\n")
        .replace("\n", r"\N")
    )


def ass_alpha(opacity):
    # ASS: 00 = opaque, FF = transparent
    opacity = max(0.0, min(1.0, float(opacity)))
    return f"{round((1.0 - opacity) * 255):02X}"


def _char_width_em(ch):
    if ch == " ":
        return 0.28
    if unicodedata.east_asian_width(ch) in ("W", "F"):
        return 1.00
    if ch in ".,:;!?'\"`|()[]{}":
        return 0.34
    if ch in "MW@#%&":
        return 0.80
    if ch.isdigit():
        return 0.54
    if ch.isupper():
        return 0.60
    return 0.52


def _estimate_line_width(line, font_size, width_scale=1.0):
    return sum(_char_width_em(ch) for ch in line) * font_size * width_scale


def _rounded_rect_path(x1, y1, x2, y2, radius):
    x1, y1, x2, y2 = map(float, (x1, y1, x2, y2))
    r = max(0.0, min(float(radius), (x2 - x1) / 2, (y2 - y1) / 2))
    k = 0.5522847498
    kr = k * r
    return (
        f"m {x1+r:.1f} {y1:.1f} "
        f"l {x2-r:.1f} {y1:.1f} "
        f"b {x2-r+kr:.1f} {y1:.1f} {x2:.1f} {y1+r-kr:.1f} {x2:.1f} {y1+r:.1f} "
        f"l {x2:.1f} {y2-r:.1f} "
        f"b {x2:.1f} {y2-r+kr:.1f} {x2-r+kr:.1f} {y2:.1f} {x2-r:.1f} {y2:.1f} "
        f"l {x1+r:.1f} {y2:.1f} "
        f"b {x1+r-kr:.1f} {y2:.1f} {x1:.1f} {y2-r+kr:.1f} {x1:.1f} {y2-r:.1f} "
        f"l {x1:.1f} {y1+r:.1f} "
        f"b {x1:.1f} {y1+r-kr:.1f} {x1+r-kr:.1f} {y1:.1f} {x1+r:.1f} {y1:.1f}"
    )


def make_ass_from_srt(
    srt_path,
    ass_path,
    width=1920,
    height=1080,
    font="Noto Sans SC SemiBold",
    font_size_1080=52,
    margin_v_1080=110,
    box_opacity=0.50,
    box_padding_x_1080=4,
    box_padding_y_1080=5,
    box_corner_radius_1080=14,
    box_width_scale=0.85,
    shadow_1080=2,
):
    cues = clamp_overlaps(read_srt(srt_path))

    scale = height / 1080.0
    font_size = max(18, round(font_size_1080 * scale))
    margin_v = max(10, round(margin_v_1080 * scale))
    pad_x = max(1, round(box_padding_x_1080 * scale))
    pad_y = max(1, round(box_padding_y_1080 * scale))
    corner_radius = max(3, round(box_corner_radius_1080 * scale))
    shadow = max(0, round(shadow_1080 * scale))
    alpha = ass_alpha(box_opacity)

    header = f"""[Script Info]
ScriptType: v4.00+
PlayResX: {width}
PlayResY: {height}
ScaledBorderAndShadow: yes
WrapStyle: 0

[V4+ Styles]
Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding
Style: Text,{font},{font_size},&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,0,0,0,0,100,100,0,0,1,0,{shadow},2,40,40,{margin_v},1
Style: Box,Arial,1,&H{alpha}000000,&H{alpha}000000,&H{alpha}000000,&H{alpha}000000,0,0,0,0,100,100,0,0,1,0,0,7,0,0,0,1

[Events]
Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text"""

    events = [header]

    for cue in cues:
        raw_lines = cue.text.replace("\r\n", "\n").replace("\r", "\n").split("\n")
        if not raw_lines:
            raw_lines = [""]

        text_width = max(
            _estimate_line_width(line, font_size, box_width_scale)
            for line in raw_lines
        )

        box_width = min(width * 0.96, text_width + pad_x * 2)
        line_height = font_size * 1.12
        text_height = line_height * len(raw_lines)
        box_height = text_height + pad_y * 2

        cx = width / 2
        text_bottom = height - margin_v

        x1 = cx - box_width / 2
        x2 = cx + box_width / 2
        y2 = text_bottom + pad_y + font_size * 0.08
        y1 = y2 - box_height

        path = _rounded_rect_path(x1, y1, x2, y2, corner_radius)

        bg_override = (
            rf"{{\an7\pos(0,0)\p1"
            rf"\1c&H000000&\1a&H{alpha}&"
            rf"\bord0\shad0}}"
        )

        events.append(
            f"Dialogue: 0,{ass_time(cue.start)},{ass_time(cue.end)},Box,,0,0,0,,"
            f"{bg_override}{path}"
        )
        events.append(
            f"Dialogue: 1,{ass_time(cue.start)},{ass_time(cue.end)},Text,,0,0,0,,"
            f"{ass_escape(cue.text)}"
        )

    Path(ass_path).write_text("\n".join(events) + "\n", encoding="utf-8-sig")

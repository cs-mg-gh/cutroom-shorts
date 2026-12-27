"""One caption timeline for browser preview and ASS export."""
import re

FONT_SIZES = {"quiet": 66, "punch": 104, "pop": 82}
EFFECTS = {
    "punch": r"\fscx78\fscy78\t(0,90,\fscx100\fscy100)",
    "quiet": r"\fad(45,30)", "pop": "",
}

ASS_HEADER = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 0
ScaledBorderAndShadow: yes
[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Pop,Arial,82,&H00FFFFFF,&H00FFFFFF,&H00100C0F,&H80000000,-1,0,0,0,100,100,0,0,1,6,3,2,96,130,460,1
[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""


def stamp(seconds):
    centiseconds = round(max(0, seconds) * 100)
    return (
        f"{centiseconds // 360000}:{centiseconds // 6000 % 60:02}:"
        f"{centiseconds // 100 % 60:02}.{centiseconds % 100:02}"
    )


def _centiseconds(seconds):
    return round(max(0, seconds) * 100) / 100


def caption_timeline(edit):
    """Events in seconds relative to trim start; active word indices refer to draft words.

    Trim clipping, whitespace normalization, punctuation sanitization, grouping and
    centisecond rounding are shared by both rendering targets.
    """
    trim_start, trim_end = edit["a"], edit["b"]
    style = edit["style"]
    group_limit = 1 if style == "punch" else 3
    groups = []
    for index, (start, end, text) in enumerate(edit["words"]):
        text = " ".join(text.split())
        if not text or end <= trim_start or start >= trim_end or end <= start:
            continue
        start = max(0, start - trim_start)
        end = min(trim_end, end) - trim_start
        word = (start, end, text, index)
        group = groups[-1] if groups else []
        if (not group or len(group) >= group_limit or start - group[-1][1] > .45
                or len(" ".join([item[2] for item in group] + [text])) > 19):
            group = []
            groups.append(group)
        group.append(word)

    events = []
    duration = trim_end - trim_start
    for group_index, group in enumerate(groups):
        rendered_words = [
            re.sub(r"[{}\\]", "", word[2] if style == "quiet" else word[2].upper())
            for word in group
        ]
        font_size = min(FONT_SIZES[style], round(1200 / max(len(word[2]) for word in group)))
        for highlight, (start, end, _, original_index) in enumerate(group):
            if highlight + 1 < len(group):
                stop = group[highlight + 1][0]
            else:
                next_start = (
                    groups[group_index + 1][0][0]
                    if group_index + 1 < len(groups) else duration
                )
                stop = min(end + .18, next_start)
            event_start = _centiseconds(start)
            event_end = _centiseconds(min(stop, duration))
            if event_end <= event_start:
                continue
            events.append({
                "start": event_start, "end": event_end, "words": rendered_words,
                "highlight": highlight, "word_index": original_index, "font_size": font_size,
            })
    return events


def write_ass(path, edit):
    header = ASS_HEADER
    style = edit["style"]
    if style == "quiet":
        header = (header.replace("Arial,82", "Arial,66")
                  .replace(",-1,0,0,0,", ",0,0,0,0,").replace(",6,3,2,", ",4,1,2,"))
    elif style == "punch":
        header = header.replace("Arial,82", "Arial,104").replace(",-1,0,0,0,", ",-1,-1,0,0,")
    lines = []
    for event in caption_timeline(edit):
        tokens = [
            "{\\c&H" + edit["color"] + "&}" + word + "{\\r}"
            if index == event["highlight"] else word
            for index, word in enumerate(event["words"])
        ]
        settings = "{\\fs" + str(event["font_size"]) + EFFECTS[style] + "}"
        lines.append(
            f"Dialogue: 0,{stamp(event['start'])},{stamp(event['end'])},Pop,,0,0,0,,"
            + settings + " ".join(tokens)
        )
    path.write_text(header + "\n".join(lines), encoding="utf8")

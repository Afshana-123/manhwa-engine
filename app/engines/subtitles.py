"""Sentence subtitles timed to actual generated WAV intervals."""
import textwrap
from pathlib import Path


def stamp(seconds: float, ass: bool = False) -> str:
    units = round(seconds * (100 if ass else 1000))
    scale = 100 if ass else 1000
    hours, rest = divmod(units, 3600 * scale)
    minutes, rest = divmod(rest, 60 * scale)
    whole, fraction = divmod(rest, scale)
    if ass:
        return f"{hours}:{minutes:02}:{whole:02}.{fraction:02}"
    return f"{hours:02}:{minutes:02}:{whole:02},{fraction:03}"


def subtitles(timeline: list[dict], directory: Path) -> dict:
    directory.mkdir(parents=True, exist_ok=True)
    srt, ass = [], [
        "[Script Info]", "ScriptType: v4.00+", "PlayResX: 1920", "PlayResY: 1080",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        "Style: Default,Arial,44,&H00FFFFFF,&H000000FF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,2,1,2,90,90,48,1",
        "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for index, scene in enumerate(timeline, 1):
        text = scene["text"].replace("\r", " ").replace("\n", " ")
        wrapped = "\n".join(textwrap.wrap(text, width=58))
        srt.append(f"{index}\n{stamp(scene['start'])} --> {stamp(scene['end'])}\n{wrapped}\n")
        escaped = wrapped.replace("\\", "\\\\").replace("{", "").replace("}", "").replace("\n", "\\N")
        ass.append(f"Dialogue: 0,{stamp(scene['start'], True)},{stamp(scene['end'], True)},Default,,0,0,0,,{escaped}")
    (directory / "subtitles.srt").write_text("\n".join(srt), encoding="utf-8")
    (directory / "subtitles.ass").write_text("\n".join(ass), encoding="utf-8")
    return {"segments": len(timeline), "timing": "measured_sentence_audio", "word_alignment": False}

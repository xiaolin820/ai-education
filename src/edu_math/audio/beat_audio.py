"""
Beat 卡点：按 beat 生成独立音频并回填 audio_file、audio_duration。
与数学求解解耦；模板管道与 LLM 管道共用。
"""

from __future__ import annotations

import subprocess
from pathlib import Path
from typing import TYPE_CHECKING

from ..schemas import BeatSpec, NarratedAnimationSpec
from .tts_engine import TTSEngine, get_default_tts_engine

if TYPE_CHECKING:
    pass

# 合并后单轨文件名，Scene 优先使用此文件，避免多条 add_sound 导致音轨杂乱
MERGED_NARRATION_FILENAME = "narration_full.mp3"


def concatenate_beat_audio(
    spec: NarratedAnimationSpec,
    output_dir: str | Path,
    *,
    merged_filename: str = MERGED_NARRATION_FILENAME,
) -> Path | None:
    """
    将 spec.beats 中所有有效音频按顺序拼接成一条音轨，写入 output_dir/merged_filename。
    用于 Scene 只调用一次 add_sound，避免多条音轨重叠杂乱。
    若无可拼接的音频则返回 None。
    """
    output_dir = Path(output_dir)
    paths: list[Path] = []
    for beat in (spec.beats or []):
        if not beat.audio_file:
            continue
        p = output_dir / beat.audio_file
        if p.exists() and p.stat().st_size > 0:
            paths.append(p.resolve())
    if not paths:
        return None
    out_path = output_dir / merged_filename
    list_path = output_dir / "_concat_list.txt"
    try:
        # ffmpeg concat demuxer：list 文件每行 file 'path'
        list_path.write_text(
            "\n".join(f"file '{p.as_posix()}'" for p in paths),
            encoding="utf-8",
        )
        r = subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-f", "concat",
                "-safe", "0",
                "-i", str(list_path),
                "-c", "copy",
                str(out_path),
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if r.returncode != 0 or not out_path.exists():
            return None
        return out_path
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return None
    finally:
        if list_path.exists():
            list_path.unlink(missing_ok=True)


def generate_beat_audio(
    spec: NarratedAnimationSpec,
    output_dir: str | Path,
    *,
    tts: TTSEngine | None = None,
    file_ext: str = ".mp3",
) -> NarratedAnimationSpec:
    """
    对 spec.beats 中每条 beat 的 narration_text 调用 TTS，写入 output_dir，
    回填 audio_file（相对 output_dir 的文件名）。时长由运行时从音频文件读取，不写入 spec。

    :param spec: 含 beats（至少 narration_text、animations）
    :param output_dir: 音频输出目录
    :param tts: TTS 引擎，默认 get_default_tts_engine()
    :param file_ext: .mp3 或 .wav
    :return: 新的 NarratedAnimationSpec，beats 中 audio_file 已填入
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    beats = list(spec.beats)
    if not beats:
        return spec

    engine = tts or get_default_tts_engine()
    new_beats: list[BeatSpec] = []
    for i, beat in enumerate(beats):
        text = (beat.narration_text or "").strip()
        if not text:
            new_beats.append(beat.model_copy(update={"audio_file": None}))
            continue
        filename = f"beat_{i:02d}{file_ext}"
        out_path = output_dir / filename
        try:
            engine.generate(text, out_path)
            new_beats.append(beat.model_copy(update={"audio_file": filename}))
        except Exception:
            new_beats.append(beat.model_copy(update={"audio_file": None}))

    return spec.model_copy(update={"beats": new_beats})

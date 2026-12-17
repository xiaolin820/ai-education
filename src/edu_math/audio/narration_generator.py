"""
根据 AnimationSpec 中的 narration_segments（仅含 text）生成音频文件并回填 audio_file。
与数学求解/验证解耦；模板管道与 LLM 管道共用。
"""

from __future__ import annotations

from pathlib import Path
from typing import TYPE_CHECKING

from ..schemas import AnimationSpec, NarrationSegment
from .tts_engine import TTSEngine, get_default_tts_engine

if TYPE_CHECKING:
    pass


def generate_narration_audio(
    spec: AnimationSpec,
    output_dir: str | Path,
    *,
    tts: TTSEngine | None = None,
    file_ext: str = ".mp3",
) -> AnimationSpec:
    """
    对 spec.narration_segments 中带 text 的段落依次调用 TTS，写入 output_dir，
    并将 audio_file 设为相对 output_dir 的文件名（便于与 spec 同目录时 Manim 解析）。

    :param spec: 含 narration_segments（至少含 step_id、text）
    :param output_dir: 音频文件输出目录
    :param tts: TTS 引擎，默认 get_default_tts_engine()
    :param file_ext: 输出扩展名 .mp3 或 .wav
    :return: 新的 AnimationSpec，narration_segments 中 audio_file 已填入
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    segments = list(spec.narration_segments or [])
    if not segments:
        return spec

    engine = tts or get_default_tts_engine()
    new_segments: list[NarrationSegment] = []
    for i, seg in enumerate(segments):
        if not (seg.text or "").strip():
            new_segments.append(seg.model_copy(update={"audio_file": None}))
            continue
        filename = f"narration_{i}{file_ext}"
        out_path = output_dir / filename
        try:
            engine.generate(seg.text.strip(), out_path)
            # 存相对 output_dir 的路径，便于 Manim 用 spec 所在目录解析
            new_segments.append(seg.model_copy(update={"audio_file": filename}))
        except Exception:
            new_segments.append(seg.model_copy(update={"audio_file": None}))

    return spec.model_copy(update={"narration_segments": new_segments})

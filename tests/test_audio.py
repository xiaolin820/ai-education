"""
单元测试：讲解音频模块（tts_engine、narration_generator、audio_spec）。
不依赖 edge-tts；使用 NoOpTTSEngine 验证流程。
"""

from __future__ import annotations

from pathlib import Path

import pytest

from edu_math.audio import (
    STEP_AREA,
    STEP_AXES,
    STEP_CURVE,
    STEP_MOVING_DOT,
    FUNCTION_VISUALIZATION_STEP_ORDER,
    generate_beat_audio,
    generate_narration_audio,
    get_default_tts_engine,
    NoOpTTSEngine,
)
from edu_math.schemas import (
    AnimationSpec,
    AxesSpec,
    BeatSpec,
    NarrationSegment,
    NarratedAnimationSpec,
)


def test_audio_spec_constants() -> None:
    assert STEP_AXES == "axes"
    assert STEP_CURVE == "curve"
    assert STEP_MOVING_DOT == "moving_dot"
    assert STEP_AREA == "area"
    assert FUNCTION_VISUALIZATION_STEP_ORDER == [
        STEP_AXES,
        STEP_CURVE,
        STEP_MOVING_DOT,
        STEP_AREA,
    ]


def test_noop_tts_engine_creates_file(tmp_path: Path) -> None:
    engine = NoOpTTSEngine()
    out = tmp_path / "test.mp3"
    result = engine.generate("测试文本", out)
    assert result == out
    assert out.exists()
    assert out.stat().st_size >= 0


def test_generate_narration_audio_empty_segments() -> None:
    spec = AnimationSpec(
        scene_type="function_visualization",
        narration_segments=[],
    )
    out = generate_narration_audio(spec, Path("/tmp/out"), tts=NoOpTTSEngine())
    assert out.narration_segments == []


def test_generate_narration_audio_fills_audio_file(tmp_path: Path) -> None:
    spec = AnimationSpec(
        scene_type="function_visualization",
        narration_segments=[
            NarrationSegment(step_id="axes", text="先画坐标轴。"),
            NarrationSegment(step_id="curve", text="再画曲线。"),
        ],
    )
    out = generate_narration_audio(spec, tmp_path, tts=NoOpTTSEngine(), file_ext=".mp3")
    assert out.narration_segments is not None
    assert len(out.narration_segments) == 2
    assert out.narration_segments[0].audio_file == "narration_0.mp3"
    assert out.narration_segments[1].audio_file == "narration_1.mp3"
    assert (tmp_path / "narration_0.mp3").exists()
    assert (tmp_path / "narration_1.mp3").exists()


def test_generate_narration_audio_skips_empty_text(tmp_path: Path) -> None:
    spec = AnimationSpec(
        scene_type="function_visualization",
        narration_segments=[
            NarrationSegment(step_id="a", text="有内容"),
            NarrationSegment(step_id="b", text="  "),
        ],
    )
    out = generate_narration_audio(spec, tmp_path, tts=NoOpTTSEngine())
    assert out.narration_segments[0].audio_file == "narration_0.mp3"
    assert out.narration_segments[1].audio_file is None


def test_get_default_tts_engine_returns_engine() -> None:
    engine = get_default_tts_engine()
    assert engine is not None
    assert hasattr(engine, "generate")


# ---------------------------------------------------------------------------
# generate_beat_audio (Beat 卡点：每 beat 一句 TTS，回填 audio_file；时长运行时从音频读取)
# ---------------------------------------------------------------------------


def test_generate_beat_audio_empty_beats() -> None:
    """NarratedAnimationSpec with no beats returns unchanged."""
    spec = NarratedAnimationSpec(
        scene_type="narrated_function_visualization",
        beats=[],
        axes_config=AxesSpec(x_range=(-0.5, 1.5), y_range=(-0.2, 1.2)),
        function_expression="x**2",
    )
    out = generate_beat_audio(spec, Path("/tmp/out"), tts=NoOpTTSEngine())
    assert out.beats == []


def test_generate_beat_audio_fills_audio_file(tmp_path: Path) -> None:
    """generate_beat_audio writes beat_00.mp3, beat_01.mp3 and fills audio_file (duration at runtime)."""
    from edu_math.schemas import BeatAnimationDescriptor

    spec = NarratedAnimationSpec(
        scene_type="narrated_function_visualization",
        beats=[
            BeatSpec(beat_id="beat_0", narration_text="先画坐标轴。", animations=[BeatAnimationDescriptor(type="axes", params={})]),
            BeatSpec(beat_id="beat_1", narration_text="再画曲线。", animations=[BeatAnimationDescriptor(type="curve", params={})]),
        ],
        axes_config=AxesSpec(x_range=(-0.5, 1.5), y_range=(-0.2, 1.2)),
        function_expression="x**2",
    )
    out = generate_beat_audio(spec, tmp_path, tts=NoOpTTSEngine(), file_ext=".mp3")
    assert len(out.beats) == 2
    assert out.beats[0].audio_file == "beat_00.mp3"
    assert out.beats[1].audio_file == "beat_01.mp3"
    assert (tmp_path / "beat_00.mp3").exists()
    assert (tmp_path / "beat_01.mp3").exists()


def test_generate_beat_audio_skips_empty_narration_text(tmp_path: Path) -> None:
    """Beats with empty narration_text get audio_file=None."""
    from edu_math.schemas import BeatAnimationDescriptor

    spec = NarratedAnimationSpec(
        scene_type="narrated_function_visualization",
        beats=[
            BeatSpec(beat_id="beat_0", narration_text="有内容。", animations=[BeatAnimationDescriptor(type="axes", params={})]),
            BeatSpec(beat_id="beat_1", narration_text="  ", animations=[BeatAnimationDescriptor(type="curve", params={})]),
        ],
        axes_config=AxesSpec(x_range=(-0.5, 1.5), y_range=(-0.2, 1.2)),
        function_expression="x**2",
    )
    out = generate_beat_audio(spec, tmp_path, tts=NoOpTTSEngine())
    assert out.beats[0].audio_file == "beat_00.mp3"
    assert out.beats[1].audio_file is None


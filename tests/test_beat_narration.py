"""
Tests for beat-narration flow: AnimationSpec -> NarratedAnimationSpec -> generate_beat_audio,
write_narrated_spec_to_json, and get_audio_duration.

Run from project root: python -m pytest tests/test_beat_narration.py -v
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from edu_math.animation_spec import animation_spec_to_narrated_spec, blueprint_to_animation_spec
from edu_math.audio import generate_beat_audio, NoOpTTSEngine
from edu_math.audio.duration import get_audio_duration
from edu_math.pipeline import run_pipeline, write_narrated_spec_to_json
from edu_math.schemas import (
    AxesSpec,
    BeatAnimationDescriptor,
    BeatSpec,
    NarratedAnimationSpec,
    SolutionBlueprint,
    SolutionStep,
)


def _make_definite_integral_blueprint() -> SolutionBlueprint:
    return SolutionBlueprint(
        problem_latex=r"\int_0^1 x^2 \, dx",
        problem_type="definite_integral",
        variables=["x"],
        solution_steps=[
            SolutionStep(id="step_1", operation="integrate", input="x**2", output="x**3/3"),
            SolutionStep(
                id="step_2",
                operation="evaluate_bounds",
                expression="x**3/3",
                lower=0.0,
                upper=1.0,
                output="1/3",
            ),
        ],
        final_answer="1/3",
    )


def test_get_audio_duration_missing_file_returns_default() -> None:
    """get_audio_duration for non-existent file returns default_seconds."""
    out = get_audio_duration(Path("/nonexistent/beat_00.mp3"), default_seconds=2.5)
    assert out == 2.5


def test_get_audio_duration_empty_file_returns_default(tmp_path: Path) -> None:
    """get_audio_duration for empty/invalid file returns default_seconds."""
    empty = tmp_path / "empty.mp3"
    empty.write_bytes(b"")
    out = get_audio_duration(empty, default_seconds=1.0)
    assert out == 1.0


def test_get_audio_duration_after_beat_audio(tmp_path: Path) -> None:
    """After generate_beat_audio, get_audio_duration returns a positive value or default."""
    spec = NarratedAnimationSpec(
        scene_type="narrated_function_visualization",
        beats=[
            BeatSpec(beat_id="beat_0", narration_text="一句。", animations=[BeatAnimationDescriptor(type="axes", params={})]),
        ],
        axes_config=AxesSpec(x_range=(-0.5, 1.5), y_range=(-0.2, 1.2)),
        function_expression="x**2",
    )
    out_spec = generate_beat_audio(spec, tmp_path, tts=NoOpTTSEngine(), file_ext=".mp3")
    assert out_spec.beats[0].audio_file is not None
    path = tmp_path / out_spec.beats[0].audio_file
    duration = get_audio_duration(path, default_seconds=1.0)
    assert duration >= 0


def test_pipeline_to_narrated_spec_to_beat_audio_to_json(tmp_path: Path) -> None:
    """Full flow: run_pipeline -> animation_spec_to_narrated_spec -> generate_beat_audio -> write JSON -> load."""
    _, result, anim_spec = run_pipeline(
        problem_type="definite_integral",
        problem_latex=r"\int_0^1 x^2 \, dx",
        expression="x**2",
        variable="x",
        lower=0.0,
        upper=1.0,
    )
    assert result.valid
    assert anim_spec is not None
    narrated = animation_spec_to_narrated_spec(anim_spec)
    assert narrated is not None
    assert len(narrated.beats) >= 3
    narrated = narrated.model_copy(update={"beats": narrated.beats[:3]})
    out_spec = generate_beat_audio(narrated, tmp_path, tts=NoOpTTSEngine(), file_ext=".mp3")
    path = tmp_path / "narrated_spec.json"
    write_narrated_spec_to_json(out_spec, path)
    assert path.exists()
    with open(path, encoding="utf-8") as f:
        loaded = json.load(f)
    assert loaded["scene_type"] == "narrated_function_visualization"
    assert len(loaded["beats"]) == 3
    assert all("beat_id" in b and "narration_text" in b for b in loaded["beats"])
    restored = NarratedAnimationSpec.model_validate(loaded)
    assert restored.function_expression == out_spec.function_expression
    assert len(restored.beats) == 3


def test_beat_order_preserved() -> None:
    """animation_spec_to_narrated_spec preserves beat order: axes -> curve -> moving_dot -> area."""
    bp = _make_definite_integral_blueprint()
    anim_spec = blueprint_to_animation_spec(bp)
    narrated = animation_spec_to_narrated_spec(anim_spec)
    assert narrated is not None
    types = [b.animations[0].type for b in narrated.beats]
    assert types == ["axes", "curve", "moving_dot", "area"]

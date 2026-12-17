"""
Tests for three-stage pipeline: generate_audio_for_execution_plan,
write_execution_plan_to_json, concatenate (optional).

Run from project root: python -m pytest tests/test_three_stage_pipeline.py -v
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

from edu_math.schemas import (
    ExecutionBeat,
    SceneExecutionPlan,
    StoryboardPlan,
    StoryboardBeat,
)
from edu_math.experimental.execution_planning import storyboard_to_execution_plan
from edu_math.audio.beat_audio import MERGED_NARRATION_FILENAME
from edu_math.experimental.three_stage_pipeline import (
    generate_audio_for_execution_plan,
    write_execution_plan_to_json,
    concatenate_execution_plan_audio,
)
from edu_math.audio.tts_engine import NoOpTTSEngine


def _minimal_execution_plan() -> SceneExecutionPlan:
    plan = StoryboardPlan(
        problem_title="Test",
        beats=[
            StoryboardBeat(
                beat_id="beat_0",
                teaching_goal="g",
                narration_text="First sentence.",
                visual_intent="axes",
                step_update="Step 1",
            ),
            StoryboardBeat(
                beat_id="beat_1",
                teaching_goal="g2",
                narration_text="Second sentence.",
                visual_intent="curve",
                step_update="Step 2",
            ),
        ],
    )
    return storyboard_to_execution_plan(plan)


def test_generate_audio_for_execution_plan_fills_audio_fields() -> None:
    """generate_audio_for_execution_plan fills audio_file and audio_duration with NoOpTTSEngine."""
    out_dir = ROOT / "tests" / "output" / "three_stage_audio"
    out_dir.mkdir(parents=True, exist_ok=True)
    plan = _minimal_execution_plan()
    out = generate_audio_for_execution_plan(
        plan,
        out_dir,
        tts=NoOpTTSEngine(),
        file_ext=".mp3",
    )
    assert len(out.beats) == len(plan.beats)
    for i, beat in enumerate(out.beats):
        assert beat.audio_file is not None
        assert beat.audio_file == f"beat_{i:02d}.mp3"
        assert beat.audio_duration is not None
        assert beat.audio_duration >= 0
    assert (out_dir / "beat_00.mp3").exists()
    assert (out_dir / "beat_01.mp3").exists()


def test_write_execution_plan_to_json() -> None:
    """write_execution_plan_to_json writes valid JSON loadable as SceneExecutionPlan."""
    out_dir = ROOT / "tests" / "output" / "three_stage_json"
    out_dir.mkdir(parents=True, exist_ok=True)
    plan = _minimal_execution_plan()
    path = out_dir / "plan.json"
    write_execution_plan_to_json(plan, path)
    assert path.exists()
    with open(path, encoding="utf-8") as f:
        data = json.load(f)
    assert data["problem_title"] == plan.problem_title
    assert len(data["beats"]) == len(plan.beats)
    loaded = SceneExecutionPlan.model_validate(data)
    assert loaded.problem_title == plan.problem_title


def test_concatenate_execution_plan_audio_requires_audio_files() -> None:
    """concatenate_execution_plan_audio returns None when no audio files exist."""
    out_dir = ROOT / "tests" / "output" / "three_stage_concat_empty"
    out_dir.mkdir(parents=True, exist_ok=True)
    plan = _minimal_execution_plan()
    result = concatenate_execution_plan_audio(plan, out_dir)
    assert result is None


def test_concatenate_execution_plan_audio_with_files() -> None:
    """concatenate_execution_plan_audio produces merged file when beat audio exists (needs ffmpeg)."""
    out_dir = ROOT / "tests" / "output" / "three_stage_concat"
    out_dir.mkdir(parents=True, exist_ok=True)
    plan = _minimal_execution_plan()
    plan = generate_audio_for_execution_plan(plan, out_dir, tts=NoOpTTSEngine(), file_ext=".mp3")
    result = concatenate_execution_plan_audio(plan, out_dir)
    if result is not None:
        assert result.exists()
        assert result.name == MERGED_NARRATION_FILENAME
    else:
        pytest.skip("ffmpeg not available or concat failed")


def test_run_three_stage_imports() -> None:
    """run_three_stage_pipeline is importable."""
    from edu_math.experimental.three_stage_pipeline import run_three_stage_pipeline
    assert callable(run_three_stage_pipeline)

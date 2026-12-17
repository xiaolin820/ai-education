"""
Tests for three-stage architecture schemas: StoryboardBeat, StoryboardPlan,
ExecutionAction, ExecutionBeat, SceneExecutionPlan, LayoutConfig.

Run from project root: python -m pytest tests/test_three_stage_schemas.py -v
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
    AxesSpec,
    ExecutionAction,
    ExecutionBeat,
    ExecutionZoneType,
    LayoutConfig,
    SceneExecutionPlan,
    StoryboardBeat,
    StoryboardPlan,
)


def test_storyboard_beat_required_fields() -> None:
    """StoryboardBeat requires beat_id, teaching_goal, narration_text, visual_intent, step_update."""
    b = StoryboardBeat(
        beat_id="beat_0",
        teaching_goal="understand integral",
        narration_text="We compute the area.",
        visual_intent="draw axes and curve",
        step_update="Step 1: set up",
    )
    assert b.beat_id == "beat_0"
    assert b.teaching_goal == "understand integral"
    assert b.narration_text == "We compute the area."
    assert b.visual_intent == "draw axes and curve"
    assert b.step_update == "Step 1: set up"


def test_storyboard_plan_model_dump() -> None:
    """StoryboardPlan can be dumped to JSON-serializable dict."""
    plan = StoryboardPlan(
        problem_title="Definite integral",
        beats=[
            StoryboardBeat(
                beat_id="beat_0",
                teaching_goal="goal",
                narration_text="narration",
                visual_intent="axes",
                step_update="step",
            ),
        ],
    )
    d = plan.model_dump_json_serializable()
    assert d["problem_title"] == "Definite integral"
    assert len(d["beats"]) == 1
    assert d["beats"][0]["beat_id"] == "beat_0"
    assert json.dumps(d)  # no non-serializable


def test_execution_action_zones() -> None:
    """ExecutionAction accepts target_zone top/left/right/bottom."""
    for zone in ("top", "left", "right", "bottom"):
        a = ExecutionAction(
            action="add",
            target_zone=zone,
            object_type="step_text",
            params={"text": "hello"},
        )
        assert a.target_zone == zone
        assert a.action == "add"
        assert a.params["text"] == "hello"


def test_execution_beat_audio_fields() -> None:
    """ExecutionBeat has optional audio_file, audio_duration."""
    b = ExecutionBeat(
        beat_id="beat_0",
        narration_text="Say this",
        left_actions=[],
        right_actions=[],
        bottom_content="Say this",
        inherit_previous=False,
    )
    assert b.audio_file is None
    assert b.audio_duration is None
    b2 = ExecutionBeat(
        beat_id="beat_1",
        narration_text="Say that",
        audio_file="beat_01.mp3",
        audio_duration=2.5,
        left_actions=[],
        right_actions=[],
        bottom_content="Say that",
        inherit_previous=True,
    )
    assert b2.audio_file == "beat_01.mp3"
    assert b2.audio_duration == 2.5


def test_layout_config_defaults() -> None:
    """LayoutConfig has sensible defaults."""
    cfg = LayoutConfig()
    assert cfg.subtitle_max_width_ratio == 0.8
    assert cfg.left_width_ratio == 0.5
    assert cfg.right_width_ratio == 0.5


def test_scene_execution_plan_full() -> None:
    """SceneExecutionPlan with axes_config and function_expression."""
    plan = SceneExecutionPlan(
        problem_title="Integral x^2 [0,1]",
        beats=[
            ExecutionBeat(
                beat_id="beat_0",
                narration_text="Narrate",
                left_actions=[
                    ExecutionAction(action="add", target_zone="left", object_type="axes", params={}),
                ],
                right_actions=[],
                bottom_content="Narrate",
                inherit_previous=False,
            ),
        ],
        layout_config=LayoutConfig(subtitle_max_width_ratio=0.85),
        axes_config=AxesSpec(x_range=(-0.5, 1.5), y_range=(-0.2, 1.2)),
        function_expression="x**2",
    )
    assert plan.problem_title == "Integral x^2 [0,1]"
    assert len(plan.beats) == 1
    assert plan.beats[0].left_actions[0].object_type == "axes"
    assert plan.axes_config is not None
    assert plan.axes_config.x_range == (-0.5, 1.5)
    assert plan.function_expression == "x**2"
    assert plan.layout_config is not None
    assert plan.layout_config.subtitle_max_width_ratio == 0.85
    d = plan.model_dump_json_serializable()
    assert "problem_title" in d
    assert "beats" in d
    assert json.dumps(d)

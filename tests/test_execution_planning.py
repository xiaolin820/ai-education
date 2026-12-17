"""
Tests for Stage 2 execution planning: storyboard_to_execution_plan.

Run from project root: python -m pytest tests/test_execution_planning.py -v
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from edu_math.schemas import (
    ExecutionAction,
    ExecutionBeat,
    SceneExecutionPlan,
    StoryboardBeat,
    StoryboardPlan,
)
from edu_math.experimental.execution_planning import storyboard_to_execution_plan


def _make_plan(
    title: str = "Integral x^2 [0,1]",
    beats: list[dict] | None = None,
) -> StoryboardPlan:
    if beats is None:
        beats = [
            {"teaching_goal": "g1", "narration_text": "n1", "visual_intent": "画出直角坐标系", "step_update": "Step 1"},
            {"teaching_goal": "g2", "narration_text": "n2", "visual_intent": "画出函数曲线", "step_update": "Step 2"},
            {"teaching_goal": "g3", "narration_text": "n3", "visual_intent": "动点从0到1移动", "step_update": "Step 3"},
            {"teaching_goal": "g4", "narration_text": "n4", "visual_intent": "标出积分区间下面积", "step_update": "Answer 1/3"},
        ]
    return StoryboardPlan(
        problem_title=title,
        beats=[
            StoryboardBeat(
                beat_id=f"beat_{i}",
                teaching_goal=b.get("teaching_goal", ""),
                narration_text=b.get("narration_text", ""),
                visual_intent=b.get("visual_intent", ""),
                step_update=b.get("step_update", ""),
            )
            for i, b in enumerate(beats)
        ],
    )


def test_storyboard_to_execution_plan_returns_execution_plan() -> None:
    """storyboard_to_execution_plan returns SceneExecutionPlan."""
    plan = _make_plan()
    out = storyboard_to_execution_plan(plan)
    assert isinstance(out, SceneExecutionPlan)
    assert out.problem_title == plan.problem_title
    assert len(out.beats) == len(plan.beats)
    assert out.axes_config is not None
    assert out.function_expression is not None
    assert "x" in out.function_expression


def test_storyboard_to_execution_plan_left_actions() -> None:
    """Left zone gets axes, curve, moving_dot, area from visual_intent."""
    plan = _make_plan()
    out = storyboard_to_execution_plan(plan)
    # beat_0: axes, beat_1: curve, beat_2: moving_dot, beat_3: area
    assert len(out.beats[0].left_actions) >= 1
    assert out.beats[0].left_actions[0].object_type == "axes"
    assert len(out.beats[1].left_actions) >= 1
    assert out.beats[1].left_actions[0].object_type == "curve"
    assert len(out.beats[2].left_actions) >= 1
    assert out.beats[2].left_actions[0].object_type == "moving_dot"
    assert len(out.beats[3].left_actions) >= 1
    assert out.beats[3].left_actions[0].object_type == "area"


def test_storyboard_to_execution_plan_right_actions() -> None:
    """Right zone gets step_text from step_update."""
    plan = _make_plan()
    out = storyboard_to_execution_plan(plan)
    for i, beat in enumerate(out.beats):
        assert len(beat.right_actions) >= 1
        assert beat.right_actions[0].object_type == "step_text"
        assert beat.right_actions[0].params.get("text") == plan.beats[i].step_update


def test_storyboard_to_execution_plan_bottom_content() -> None:
    """Bottom content equals narration_text."""
    plan = _make_plan()
    out = storyboard_to_execution_plan(plan)
    for i, beat in enumerate(out.beats):
        assert beat.bottom_content == plan.beats[i].narration_text


def test_storyboard_to_execution_plan_interval_parsed() -> None:
    """Interval [0,1] is parsed for axes and moving_dot/area params."""
    plan = _make_plan(title="Integral from 0 to 1")
    out = storyboard_to_execution_plan(plan)
    assert out.axes_config is not None
    x_min, x_max = out.axes_config.x_range[0], out.axes_config.x_range[1]
    assert x_min <= 0.5
    assert x_max >= 1.5
    # moving_dot / area params
    for beat in out.beats:
        for act in beat.left_actions:
            if act.object_type in ("moving_dot", "area"):
                assert act.params.get("from") is not None
                assert act.params.get("to") is not None


def test_storyboard_to_execution_plan_single_beat() -> None:
    """Single beat plan still produces valid execution plan."""
    plan = StoryboardPlan(
        problem_title="Single",
        beats=[
            StoryboardBeat(
                beat_id="beat_0",
                teaching_goal="g",
                narration_text="n",
                visual_intent="draw axes",
                step_update="s",
            ),
        ],
    )
    out = storyboard_to_execution_plan(plan)
    assert len(out.beats) == 1
    assert out.beats[0].inherit_previous is False
    assert out.beats[0].left_actions[0].object_type == "axes"

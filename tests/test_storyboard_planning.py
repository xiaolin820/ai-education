"""
Tests for Stage 1 storyboard planning: JSON parsing and run without API key.

Run from project root: python -m pytest tests/test_storyboard_planning.py -v
"""

from __future__ import annotations

import sys
from pathlib import Path
import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from edu_math.schemas import StoryboardBeat, StoryboardPlan
from edu_math.experimental.storyboard_planning import (
    _parse_storyboard_json,
    run_storyboard_planning,
    StoryboardResult,
)


def test_parse_storyboard_json_valid() -> None:
    """_parse_storyboard_json parses valid JSON into StoryboardPlan."""
    raw = """
    {
      "problem_title": "Integral of x^2 from 0 to 1",
      "beats": [
        {
          "beat_id": "beat_0",
          "teaching_goal": "Understand the problem",
          "narration_text": "We want the area under the curve.",
          "visual_intent": "Draw coordinate axes and the curve",
          "step_update": "Problem: int_0^1 x^2 dx"
        },
        {
          "beat_id": "beat_1",
          "teaching_goal": "See the interval",
          "narration_text": "From 0 to 1.",
          "visual_intent": "Moving point on the curve",
          "step_update": "Interval [0, 1]"
        }
      ]
    }
    """
    plan = _parse_storyboard_json(raw)
    assert plan is not None
    assert isinstance(plan, StoryboardPlan)
    assert plan.problem_title == "Integral of x^2 from 0 to 1"
    assert len(plan.beats) == 2
    assert plan.beats[0].beat_id == "beat_0"
    assert plan.beats[0].narration_text == "We want the area under the curve."
    assert plan.beats[1].visual_intent == "Moving point on the curve"


def test_parse_storyboard_json_with_markdown_fence() -> None:
    """_parse_storyboard_json strips markdown code fence."""
    raw = """```json
    {"problem_title": "Title", "beats": [{"beat_id": "b0", "teaching_goal": "g", "narration_text": "n", "visual_intent": "v", "step_update": "s"}]}
    ```"""
    plan = _parse_storyboard_json(raw)
    assert plan is not None
    assert plan.problem_title == "Title"
    assert len(plan.beats) == 1
    assert plan.beats[0].beat_id == "b0"


def test_parse_storyboard_json_empty_beats_returns_none() -> None:
    """_parse_storyboard_json returns None when beats is empty."""
    raw = '{"problem_title": "T", "beats": []}'
    plan = _parse_storyboard_json(raw)
    assert plan is None


def test_parse_storyboard_json_invalid_returns_none() -> None:
    """_parse_storyboard_json returns None for invalid JSON."""
    assert _parse_storyboard_json("not json") is None
    assert _parse_storyboard_json("{}") is None
    assert _parse_storyboard_json('{"beats": null}') is None


def test_run_storyboard_planning_no_api_key() -> None:
    """run_storyboard_planning returns error when API key is not set (or connection fails)."""
    result = run_storyboard_planning("Find the integral of x^2", api_key=None)
    assert result.success is False
    assert result.plan is None
    assert result.error  # any error message (API key missing or connection error if key in env)


def test_run_storyboard_planning_with_empty_key() -> None:
    """run_storyboard_planning with empty api_key string fails."""
    result = run_storyboard_planning("Problem", api_key="   ")
    assert result.success is False
    assert result.plan is None

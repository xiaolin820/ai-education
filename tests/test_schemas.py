"""
Tests for Pydantic schemas: SolutionStep, SolutionBlueprint, AnimationSpec, etc.

Run from project root: python -m pytest tests/test_schemas.py -v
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
    AnimatedObjectSpec,
    AnimationSpec,
    AxesSpec,
    BeatAnimationDescriptor,
    BeatSpec,
    CoordinateSystemSpec,
    FormulaStepSpec,
    FunctionSpec,
    NarratedAnimationSpec,
    SolutionBlueprint,
    SolutionStep,
)


def test_solution_step_required_fields() -> None:
    """SolutionStep requires id and operation."""
    step = SolutionStep(id="step_1", operation="integrate", input="x**2", output="x**3/3")
    assert step.id == "step_1"
    assert step.operation == "integrate"
    assert step.input == "x**2"
    assert step.output == "x**3/3"
    assert step.lower is None
    assert step.upper is None


def test_solution_step_evaluate_bounds() -> None:
    """SolutionStep can have lower, upper, expression for evaluate_bounds."""
    step = SolutionStep(
        id="step_2",
        operation="evaluate_bounds",
        expression="x**3/3",
        lower=0.0,
        upper=1.0,
        output="1/3",
    )
    assert step.lower == 0.0
    assert step.upper == 1.0
    assert step.expression == "x**3/3"


def test_solution_blueprint_model_dump_json_serializable() -> None:
    """SolutionBlueprint.model_dump_json_serializable is JSON-serializable."""
    bp = SolutionBlueprint(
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
    data = bp.model_dump_json_serializable()
    s = json.dumps(data)
    loaded = json.loads(s)
    assert loaded["problem_type"] == "definite_integral"
    assert loaded["final_answer"] == "1/3"
    assert len(loaded["solution_steps"]) == 2


def test_animation_spec_function_visualization_flat() -> None:
    """AnimationSpec with coordinate_system + functions + animated_objects."""
    spec = AnimationSpec(
        scene_type="function_visualization",
        coordinate_system=CoordinateSystemSpec(x_range=(-0.5, 1.5), y_range=(-0.2, 1.2)),
        functions=[FunctionSpec(expression="x**2", color="BLUE")],
        animated_objects=[
            AnimatedObjectSpec(type="moving_dot", function="x**2", from_=0.0, to=1.0),
            AnimatedObjectSpec(type="area_under_curve", function="x**2", from_=0.0, to=1.0),
        ],
        formula_steps=[],
        title="Test",
    )
    assert spec.scene_type == "function_visualization"
    assert spec.coordinate_system.x_range == (-0.5, 1.5)
    assert len(spec.functions) == 1
    assert len(spec.animated_objects) == 2


def test_animation_spec_model_dump_by_alias() -> None:
    """AnimationSpec.model_dump_json_serializable uses 'from' alias for from_."""
    obj = AnimatedObjectSpec(type="moving_dot", function="x**2", from_=0.0, to=1.0)
    data = obj.model_dump(mode="json", by_alias=True)
    assert "from" in data
    assert data["from"] == 0.0


def test_formula_step_spec() -> None:
    """FormulaStepSpec has latex and optional label."""
    step = FormulaStepSpec(latex=r"x^2 - 4 = 0", label="step_1")
    assert step.latex == r"x^2 - 4 = 0"
    assert step.label == "step_1"


def test_solution_blueprint_problem_type_literal() -> None:
    """SolutionBlueprint accepts only valid problem_type."""
    for pt in ("solve", "integrate", "derivative", "definite_integral"):
        bp = SolutionBlueprint(
            problem_latex="test",
            problem_type=pt,
            variables=[],
            solution_steps=[],
            final_answer="0",
        )
        assert bp.problem_type == pt


# ---------------------------------------------------------------------------
# BeatSpec / NarratedAnimationSpec (音画逐字对齐)
# ---------------------------------------------------------------------------


def test_beat_spec_required_fields() -> None:
    """BeatSpec requires beat_id, narration_text, animations (no run_time/duration)."""
    beat = BeatSpec(
        beat_id="beat_0",
        narration_text="先画坐标轴。",
        animations=[BeatAnimationDescriptor(type="axes", params={})],
    )
    assert beat.beat_id == "beat_0"
    assert beat.narration_text == "先画坐标轴。"
    assert len(beat.animations) == 1
    assert beat.animations[0].type == "axes"
    assert beat.animations[0].params == {}
    assert beat.audio_file is None


def test_beat_spec_with_audio_and_params() -> None:
    """BeatSpec can have audio_file and animations (duration from audio at runtime)."""
    beat = BeatSpec(
        beat_id="beat_1",
        narration_text="再画曲线。",
        audio_file="beat_01.mp3",
        animations=[BeatAnimationDescriptor(type="curve", params={"expression": "x**2", "color": "BLUE"})],
    )
    assert beat.audio_file == "beat_01.mp3"
    assert beat.animations[0].params["expression"] == "x**2"


def test_beat_spec_json_serializable() -> None:
    """BeatSpec is JSON-serializable (no Manim objects)."""
    beat = BeatSpec(
        beat_id="beat_2",
        narration_text="动点移动。",
        animations=[BeatAnimationDescriptor(type="moving_dot", params={"from": 0, "to": 1, "function": "x**2"})],
    )
    data = beat.model_dump(mode="json")
    s = json.dumps(data)
    loaded = json.loads(s)
    assert loaded["beat_id"] == "beat_2"
    assert loaded["animations"][0]["type"] == "moving_dot"
    assert loaded["animations"][0]["params"]["from"] == 0


def test_narrated_animation_spec_required_fields() -> None:
    """NarratedAnimationSpec requires scene_type and beats."""
    spec = NarratedAnimationSpec(
        scene_type="narrated_function_visualization",
        beats=[
            BeatSpec(beat_id="beat_0", narration_text="画轴。", animations=[BeatAnimationDescriptor(type="axes", params={})]),
        ],
        axes_config=AxesSpec(x_range=(-0.5, 1.5), y_range=(-0.2, 1.2)),
        function_expression="x**2",
    )
    assert spec.scene_type == "narrated_function_visualization"
    assert len(spec.beats) == 1
    assert spec.beats[0].animations[0].type == "axes"
    assert spec.axes_config is not None
    assert spec.function_expression == "x**2"


def test_narrated_animation_spec_model_dump_json_serializable() -> None:
    """NarratedAnimationSpec.model_dump_json_serializable is JSON-serializable."""
    spec = NarratedAnimationSpec(
        scene_type="narrated_function_visualization",
        beats=[
            BeatSpec(beat_id="beat_0", narration_text="画轴。", animations=[BeatAnimationDescriptor(type="axes", params={})]),
            BeatSpec(
                beat_id="beat_1",
                narration_text="画曲线。",
                animations=[BeatAnimationDescriptor(type="curve", params={"expression": "x**2", "color": "BLUE"})],
            ),
        ],
        axes_config=AxesSpec(x_range=(-0.5, 1.5), y_range=(-0.2, 1.2)),
        function_expression="x**2",
        title="Test",
    )
    data = spec.model_dump_json_serializable()
    s = json.dumps(data)
    loaded = json.loads(s)
    assert loaded["scene_type"] == "narrated_function_visualization"
    assert len(loaded["beats"]) == 2
    assert loaded["beats"][0]["animations"][0]["type"] == "axes"
    assert loaded["axes_config"]["x_range"] == [-0.5, 1.5]

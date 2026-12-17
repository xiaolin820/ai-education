"""
Tests for Animation Specification Layer: blueprint -> AnimationSpec.

Run from project root: python -m pytest tests/test_animation_spec.py -v
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from edu_math.animation_spec import animation_spec_to_narrated_spec, blueprint_to_animation_spec
from edu_math.schemas import AnimationSpec, NarratedAnimationSpec, SolutionBlueprint, SolutionStep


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


def test_animation_spec_definite_integral_scene_type() -> None:
    """Definite integral blueprint produces function_visualization."""
    bp = _make_definite_integral_blueprint()
    spec = blueprint_to_animation_spec(bp)
    assert isinstance(spec, AnimationSpec)
    assert spec.scene_type == "function_visualization"


def test_animation_spec_definite_integral_has_axes_and_objects() -> None:
    """Definite integral spec has coordinate_system, functions, animated_objects."""
    bp = _make_definite_integral_blueprint()
    spec = blueprint_to_animation_spec(bp)
    assert spec.coordinate_system is not None
    assert spec.coordinate_system.x_range[0] <= 0 <= 1 <= spec.coordinate_system.x_range[1]
    assert len(spec.functions) == 1
    assert "x" in spec.functions[0].expression
    assert len(spec.animated_objects) == 2
    types = sorted(obj.type for obj in spec.animated_objects)
    assert types == ["area_under_curve", "moving_dot"]


def test_animation_spec_derivative_formula_derivation() -> None:
    """Derivative blueprint produces formula_derivation with steps."""
    bp = SolutionBlueprint(
        problem_latex=r"\frac{d}{dx} x^3",
        problem_type="derivative",
        variables=["x"],
        solution_steps=[
            SolutionStep(id="step_1", operation="derivative", input="x**3", output="3*x**2"),
        ],
        final_answer="3*x**2",
    )
    spec = blueprint_to_animation_spec(bp)
    assert spec.scene_type == "formula_derivation"
    assert len(spec.formula_steps) >= 2
    assert any("3*x**2" in s.latex or "3x" in s.latex for s in spec.formula_steps)


def test_animation_spec_integrate_formula_derivation() -> None:
    """Indefinite integrate blueprint produces formula_derivation."""
    bp = SolutionBlueprint(
        problem_latex=r"\int x^2 \, dx",
        problem_type="integrate",
        variables=["x"],
        solution_steps=[
            SolutionStep(id="step_1", operation="integrate", input="x**2", output="x**3/3"),
        ],
        final_answer="x**3/3",
    )
    spec = blueprint_to_animation_spec(bp)
    assert spec.scene_type == "formula_derivation"
    assert len(spec.formula_steps) >= 2


def test_animation_spec_solve_formula_derivation() -> None:
    """Solve blueprint produces formula_derivation with final x = ..."""
    bp = SolutionBlueprint(
        problem_latex="x^2 - 4 = 0",
        problem_type="solve",
        variables=["x"],
        solution_steps=[
            SolutionStep(
                id="step_1",
                operation="solve",
                input="x**2 - 4 = 0",
                output="2, -2",
            ),
        ],
        final_answer="2, -2",
    )
    spec = blueprint_to_animation_spec(bp)
    assert spec.scene_type == "formula_derivation"
    assert any("final" in (s.label or "") or "x =" in (s.latex or "") for s in spec.formula_steps)


def test_animation_spec_title_truncated() -> None:
    """Long problem_latex is truncated in title."""
    long_latex = r"\int_0^1 " + "x^2 " * 20 + r"\, dx"
    bp = _make_definite_integral_blueprint()
    bp = bp.model_copy(update={"problem_latex": long_latex})
    spec = blueprint_to_animation_spec(bp)
    assert spec.title is not None
    assert "..." in spec.title or len(spec.title) <= 63


# ---------------------------------------------------------------------------
# animation_spec_to_narrated_spec (Beat 卡点)
# ---------------------------------------------------------------------------


def test_animation_spec_to_narrated_spec_definite_integral() -> None:
    """Definite integral AnimationSpec with narration_segments -> NarratedAnimationSpec with 4 beats."""
    bp = _make_definite_integral_blueprint()
    anim_spec = blueprint_to_animation_spec(bp)
    assert anim_spec.narration_segments is not None
    narrated = animation_spec_to_narrated_spec(anim_spec)
    assert narrated is not None
    assert isinstance(narrated, NarratedAnimationSpec)
    assert narrated.scene_type == "narrated_function_visualization"
    assert len(narrated.beats) == 4
    assert narrated.beats[0].animations[0].type == "axes"
    assert narrated.beats[1].animations[0].type == "curve"
    assert narrated.beats[2].animations[0].type == "moving_dot"
    assert narrated.beats[3].animations[0].type == "area"
    assert narrated.axes_config is not None
    assert narrated.function_expression is not None
    assert "x" in narrated.function_expression


def test_animation_spec_to_narrated_spec_beat_narration_text() -> None:
    """Narrated beats get narration_text from narration_segments."""
    bp = _make_definite_integral_blueprint()
    anim_spec = blueprint_to_animation_spec(bp)
    narrated = animation_spec_to_narrated_spec(anim_spec)
    assert narrated is not None
    assert any("坐标轴" in b.narration_text or "积分" in b.narration_text for b in narrated.beats)
    assert narrated.beats[2].animations[0].params.get("from") == 0.0
    assert narrated.beats[2].animations[0].params.get("to") == 1.0


def test_animation_spec_to_narrated_spec_no_segments_returns_none() -> None:
    """AnimationSpec without narration_segments -> None."""
    spec = AnimationSpec(
        scene_type="formula_derivation",
        narration_segments=[],
    )
    assert animation_spec_to_narrated_spec(spec) is None
    spec2 = AnimationSpec(scene_type="function_visualization", coordinate_system=None)
    spec2.narration_segments = None
    assert animation_spec_to_narrated_spec(spec2) is None


def test_animation_spec_to_narrated_spec_no_axes_returns_none() -> None:
    """AnimationSpec with segments but no axes/function data -> None."""
    from edu_math.schemas import NarrationSegment

    from edu_math.audio.audio_spec import STEP_AXES

    spec = AnimationSpec(
        scene_type="function_visualization",
        coordinate_system=None,
        function_visualization=None,
        narration_segments=[NarrationSegment(step_id=STEP_AXES, text="画轴。")],
    )
    assert animation_spec_to_narrated_spec(spec) is None

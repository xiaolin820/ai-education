"""
End-to-end tests for the math → blueprint → verification → animation pipeline.

Run from project root:
    python -m pytest tests/test_pipeline_end_to_end.py -v

These tests do NOT touch Manim directly; they stop at AnimationSpec.
"""

from __future__ import annotations

from pathlib import Path
import sys

import pytest

# Ensure src/ is on sys.path so we can import edu_math without installing the package.
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from edu_math.pipeline import (  # type: ignore  # import after sys.path tweak
    run_pipeline,
    run_pipeline_from_blueprint,
)
from edu_math.blueprint import (  # type: ignore
    build_blueprint_definite_integral_from_latex,
)
from edu_math.schemas import AnimationSpec, SolutionBlueprint  # type: ignore


def test_pipeline_solve_quadratic() -> None:
    """Solve x^2 - 4 = 0 end-to-end."""
    bp, result, spec = run_pipeline(
        problem_type="solve",
        problem_latex="x^2 - 4 = 0",
        equation="x**2 - 4 = 0",
    )
    assert result.valid, result.message
    assert isinstance(bp, SolutionBlueprint)
    assert bp.problem_type == "solve"
    assert "2" in bp.final_answer and "-2" in bp.final_answer
    assert isinstance(spec, AnimationSpec)
    assert spec.scene_type == "formula_derivation"
    assert len(spec.formula_steps) >= 2


def test_pipeline_derivative_cubic() -> None:
    """Derivative of x^3 is 3*x^2."""
    bp, result, spec = run_pipeline(
        problem_type="derivative",
        problem_latex="\\frac{d}{dx} x^3",
        expression="x^3",
        variable="x",
    )
    assert result.valid, result.message
    assert isinstance(bp, SolutionBlueprint)
    assert bp.problem_type == "derivative"
    # SymPy string form should be 3*x**2; allow variants containing 3*x**2
    assert "3*x**2" in bp.final_answer.replace(" ", "")
    assert isinstance(spec, AnimationSpec)
    assert spec.scene_type == "formula_derivation"


def test_pipeline_indefinite_integral_x2() -> None:
    """Indefinite integral of x^2 is x^3/3."""
    bp, result, spec = run_pipeline(
        problem_type="integrate",
        problem_latex="\\int x^2 \\, dx",
        expression="x**2",
        variable="x",
    )
    assert result.valid, result.message
    assert isinstance(bp, SolutionBlueprint)
    assert bp.problem_type == "integrate"
    assert "x**3/3" in bp.final_answer.replace(" ", "")
    assert isinstance(spec, AnimationSpec)
    assert spec.scene_type == "formula_derivation"


def test_pipeline_definite_integral_structured() -> None:
    """Definite integral ∫_0^1 x^2 dx = 1/3, with function_visualization spec."""
    bp, result, spec = run_pipeline(
        problem_type="definite_integral",
        problem_latex="\\int_0^1 x^2 \\, dx",
        expression="x**2",
        variable="x",
        lower=0.0,
        upper=1.0,
    )
    assert result.valid, result.message
    assert isinstance(bp, SolutionBlueprint)
    assert bp.problem_type == "definite_integral"
    assert bp.final_answer.replace(" ", "") == "1/3"
    assert isinstance(spec, AnimationSpec)
    assert spec.scene_type == "function_visualization"
    # Current implementation fills the flat fields (coordinate_system + functions + animated_objects)
    assert spec.coordinate_system is not None
    assert len(spec.functions) == 1
    assert len(spec.animated_objects) == 2
    types = sorted(obj.type for obj in spec.animated_objects)
    assert types == ["area_under_curve", "moving_dot"]


def test_pipeline_definite_integral_from_latex_blueprint() -> None:
    """
    Build blueprint from LaTeX first, then run through verification + animation.
    """
    latex = r"\int_0^1 x^2 \, dx"
    blueprint = build_blueprint_definite_integral_from_latex(latex)
    assert isinstance(blueprint, SolutionBlueprint)
    assert blueprint.final_answer.replace(" ", "") == "1/3"
    result, spec = run_pipeline_from_blueprint(blueprint)
    assert result.valid, result.message
    assert isinstance(spec, AnimationSpec)
    assert spec.scene_type == "function_visualization"


"""
Tests for Solution Blueprint Layer: definite integral LaTeX parsing and structured steps.
Run from project root: python -m pytest tests/test_blueprint_definite_integral.py -v
"""

from __future__ import annotations

import pytest

from edu_math.blueprint import (
    DefiniteIntegralParseResult,
    build_blueprint_definite_integral,
    build_blueprint_definite_integral_from_latex,
    parse_definite_integral_latex,
    blueprint_to_json,
)
from edu_math.schemas import SolutionBlueprint


def test_parse_definite_integral_regex_style() -> None:
    """Parse \\int_0^1 x^2 \\, dx style."""
    latex = r"\int_0^1 x^2 \, dx"
    p = parse_definite_integral_latex(latex)
    assert p.variable == "x"
    assert p.lower == 0.0
    assert p.upper == 1.0
    assert "x" in p.integrand_str and "2" in p.integrand_str


def test_parse_definite_integral_curly_bounds() -> None:
    """Parse \\int_{0}^{1} x^2 dx style."""
    latex = r"\int_{0}^{1} x^2 dx"
    p = parse_definite_integral_latex(latex)
    assert p.lower == 0.0
    assert p.upper == 1.0
    assert p.variable == "x"


def test_build_blueprint_definite_integral_from_latex() -> None:
    """Blueprint from LaTeX has two steps and correct final answer."""
    latex = r"\int_0^1 x^2 \, dx"
    bp = build_blueprint_definite_integral_from_latex(latex)
    assert isinstance(bp, SolutionBlueprint)
    assert bp.problem_type == "definite_integral"
    assert bp.variables == ["x"]
    assert len(bp.solution_steps) == 2
    step1, step2 = bp.solution_steps
    assert step1.operation == "integrate"
    assert step1.input is not None
    assert step2.operation == "evaluate_bounds"
    assert step2.lower == 0.0
    assert step2.upper == 1.0
    assert bp.final_answer == "1/3"


def test_blueprint_to_json_serializable() -> None:
    """Blueprint serializes to JSON (no non-serializable types)."""
    import json
    latex = r"\int_0^1 x^2 \, dx"
    bp = build_blueprint_definite_integral_from_latex(latex)
    s = blueprint_to_json(bp)
    data = json.loads(s)
    assert data["problem_type"] == "definite_integral"
    assert data["final_answer"] == "1/3"
    assert len(data["solution_steps"]) == 2


def test_parse_invalid_raises() -> None:
    """Invalid LaTeX raises ValueError."""
    with pytest.raises(ValueError, match="Cannot parse as definite integral"):
        parse_definite_integral_latex("not an integral")


def test_parse_definite_integral_sinx() -> None:
    """Parse definite integral with sin(x): \\int_0^\\pi \\sin x \\, dx."""
    latex = r"\int_0^{\pi} \sin x \, dx"
    p = parse_definite_integral_latex(latex)
    assert p.variable == "x"
    assert p.lower == 0.0
    assert p.upper == 3.141592653589793  # pi
    assert "sin" in p.integrand_str.lower()


def test_build_blueprint_definite_integral_sinx() -> None:
    """Blueprint for int_0^pi sin(x) dx has correct steps and final answer 2."""
    bp = build_blueprint_definite_integral(
        problem_latex=r"\int_0^\pi \sin x \, dx",
        expression_str="sin(x)",
        lower=0.0,
        upper=3.141592653589793,
        variable="x",
    )
    assert bp.problem_type == "definite_integral"
    assert len(bp.solution_steps) == 2
    assert bp.solution_steps[0].operation == "integrate"
    assert bp.solution_steps[1].operation == "evaluate_bounds"
    # int sin = -cos, F(pi)-F(0) = -(-1) - (-1) = 2
    assert "2" in bp.final_answer


def test_build_blueprint_definite_integral_different_bounds() -> None:
    """Blueprint for int_1^2 x^2 dx has correct bounds and answer 7/3."""
    bp = build_blueprint_definite_integral(
        problem_latex=r"\int_1^2 x^2 \, dx",
        expression_str="x**2",
        lower=1.0,
        upper=2.0,
        variable="x",
    )
    assert bp.solution_steps[1].lower == 1.0
    assert bp.solution_steps[1].upper == 2.0
    # 8/3 - 1/3 = 7/3
    assert "7/3" in bp.final_answer or "7" in bp.final_answer

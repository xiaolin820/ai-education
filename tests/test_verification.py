"""
Tests for Verification Layer: verify solution steps and blueprints with SymPy.

Run from project root: python -m pytest tests/test_verification.py -v
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from edu_math.schemas import SolutionBlueprint, SolutionStep
from edu_math.verification import (
    VerificationResult,
    verify_blueprint,
    verify_step,
)


def test_verify_step_derivative_valid() -> None:
    """Derivative step: d/dx(x^3) = 3*x**2 passes."""
    step = SolutionStep(
        id="step_1",
        operation="derivative",
        input="x**3",
        output="3*x**2",
    )
    result = verify_step(step)
    assert result.valid, result.message


def test_verify_step_derivative_invalid() -> None:
    """Derivative step with wrong output fails."""
    step = SolutionStep(
        id="step_1",
        operation="derivative",
        input="x**3",
        output="x**2",
    )
    result = verify_step(step)
    assert not result.valid
    assert "derivative" in result.message.lower() or "not" in result.message.lower()


def test_verify_step_derivative_missing_io() -> None:
    """Derivative step without input or output fails."""
    step = SolutionStep(id="step_1", operation="derivative", input=None, output="3*x**2")
    result = verify_step(step)
    assert not result.valid
    assert "missing" in result.message.lower()


def test_verify_step_integrate_valid() -> None:
    """Integrate step: int(x**2) = x**3/3 passes."""
    step = SolutionStep(
        id="step_1",
        operation="integrate",
        input="x**2",
        output="x**3/3",
    )
    result = verify_step(step)
    assert result.valid, result.message


def test_verify_step_integrate_invalid() -> None:
    """Integrate step with wrong antiderivative fails."""
    step = SolutionStep(
        id="step_1",
        operation="integrate",
        input="x**2",
        output="x**2",
    )
    result = verify_step(step)
    assert not result.valid


def test_verify_step_solve_valid() -> None:
    """Solve step: x**2 - 4 = 0 => 2, -2 passes."""
    step = SolutionStep(
        id="step_1",
        operation="solve",
        input="x**2 - 4 = 0",
        output="2, -2",
    )
    result = verify_step(step)
    assert result.valid, result.message


def test_verify_step_solve_invalid() -> None:
    """Solve step with wrong solution fails."""
    step = SolutionStep(
        id="step_1",
        operation="solve",
        input="x**2 - 4 = 0",
        output="1, -1",
    )
    result = verify_step(step)
    assert not result.valid


def test_verify_step_evaluate_bounds_valid() -> None:
    """evaluate_bounds: F(x)=x**3/3, lower=0, upper=1 => 1/3 passes."""
    step = SolutionStep(
        id="step_2",
        operation="evaluate_bounds",
        expression="x**3/3",
        lower=0.0,
        upper=1.0,
        output="1/3",
    )
    result = verify_step(step)
    assert result.valid, result.message


def test_verify_step_evaluate_bounds_invalid() -> None:
    """evaluate_bounds with wrong result fails."""
    step = SolutionStep(
        id="step_2",
        operation="evaluate_bounds",
        expression="x**3/3",
        lower=0.0,
        upper=1.0,
        output="1/2",
    )
    result = verify_step(step)
    assert not result.valid


def test_verify_step_unknown_operation() -> None:
    """Unknown operation returns invalid with message."""
    step = SolutionStep(id="step_1", operation="unknown_op", input="x", output="y")
    result = verify_step(step)
    assert not result.valid
    assert "unknown" in result.message.lower() or "supported" in result.message.lower()


def test_verify_blueprint_definite_integral_valid() -> None:
    """Full blueprint for int_0^1 x^2 dx verifies."""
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
    result = verify_blueprint(bp)
    assert result.valid, result.message


def test_verify_blueprint_final_answer_mismatch() -> None:
    """Blueprint with final_answer not matching last step fails."""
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
        final_answer="3, -3",
    )
    result = verify_blueprint(bp)
    assert not result.valid
    assert "final_answer" in result.message or "match" in result.message.lower()

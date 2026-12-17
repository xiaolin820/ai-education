"""
Tests for Pipeline: run_pipeline / run_pipeline_from_blueprint edge cases.

Run from project root: python -m pytest tests/test_pipeline.py -v
"""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from edu_math.pipeline import (
    run_pipeline,
    run_pipeline_from_blueprint,
    write_narrated_spec_to_json,
)
from edu_math.schemas import (
    AxesSpec,
    BeatAnimationDescriptor,
    BeatSpec,
    NarratedAnimationSpec,
    SolutionBlueprint,
    SolutionStep,
)
from edu_math.verification import VerificationResult


def test_run_pipeline_unknown_problem_type() -> None:
    """run_pipeline with unknown problem_type returns (None, invalid result, None)."""
    bp, result, spec = run_pipeline(
        problem_type="unknown_type",
        problem_latex="x",
        expression="x",
    )
    assert bp is None
    assert isinstance(result, VerificationResult)
    assert not result.valid
    assert "unknown" in result.message.lower() or "incomplete" in result.message.lower()
    assert spec is None


def test_run_pipeline_definite_integral_missing_bounds() -> None:
    """run_pipeline for definite_integral without lower/upper returns invalid."""
    bp, result, spec = run_pipeline(
        problem_type="definite_integral",
        problem_latex=r"\int_0^1 x^2 \, dx",
        expression="x**2",
        variable="x",
        # lower, upper not provided
    )
    assert bp is None
    assert not result.valid
    assert spec is None


def test_run_pipeline_definite_integral_with_bounds() -> None:
    """run_pipeline for definite_integral with bounds succeeds."""
    bp, result, spec = run_pipeline(
        problem_type="definite_integral",
        problem_latex=r"\int_0^1 x^2 \, dx",
        expression="x**2",
        variable="x",
        lower=0.0,
        upper=1.0,
    )
    assert bp is not None
    assert result.valid, result.message
    assert spec is not None
    assert bp.final_answer.replace(" ", "") == "1/3"


def test_run_pipeline_solve_missing_equation() -> None:
    """run_pipeline for solve without equation uses problem_type only; may fail build."""
    bp, result, spec = run_pipeline(
        problem_type="solve",
        problem_latex="x^2 - 4 = 0",
        equation=None,
    )
    # Current implementation returns (None, invalid, None) when equation is missing
    assert bp is None
    assert not result.valid
    assert spec is None


def test_run_pipeline_from_blueprint_invalid_fails_verification() -> None:
    """run_pipeline_from_blueprint with wrong final_answer returns invalid, no spec."""
    blueprint = SolutionBlueprint(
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
        final_answer="wrong_answer",
    )
    result, spec = run_pipeline_from_blueprint(blueprint)
    assert not result.valid
    assert spec is None


def test_run_pipeline_from_blueprint_valid_returns_spec() -> None:
    """run_pipeline_from_blueprint with valid blueprint returns spec."""
    blueprint = SolutionBlueprint(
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
    result, spec = run_pipeline_from_blueprint(blueprint)
    assert result.valid, result.message
    assert spec is not None
    assert spec.scene_type == "function_visualization"


def test_write_narrated_spec_to_json(tmp_path: Path) -> None:
    """write_narrated_spec_to_json writes valid JSON that can be loaded as NarratedAnimationSpec."""
    import json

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
    path = tmp_path / "narrated_spec.json"
    write_narrated_spec_to_json(spec, path)
    assert path.exists()
    with open(path, encoding="utf-8") as f:
        loaded = json.load(f)
    assert loaded["scene_type"] == "narrated_function_visualization"
    assert len(loaded["beats"]) == 2
    assert loaded["beats"][0]["beat_id"] == "beat_0"
    assert loaded["function_expression"] == "x**2"

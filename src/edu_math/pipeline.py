"""
Orchestration: run Solution Blueprint -> Verification -> Animation Spec.
All data is JSON-serializable; Manim templates are invoked separately with the spec.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .animation_spec import blueprint_to_animation_spec
from .blueprint import (
    build_blueprint_definite_integral,
    build_blueprint_derivative,
    build_blueprint_indefinite_integral,
    build_blueprint_solve,
)
from .schemas import AnimationSpec, NarratedAnimationSpec, SolutionBlueprint
from .verification import VerificationResult, verify_blueprint


def run_pipeline(
    problem_type: str,
    problem_latex: str,
    *,
    equation: str | None = None,
    expression: str | None = None,
    variable: str = "x",
    lower: float | None = None,
    upper: float | None = None,
) -> tuple[SolutionBlueprint | None, VerificationResult, AnimationSpec | None]:
    """
    Build blueprint, verify with SymPy, then build animation spec.
    Returns (blueprint, verification_result, animation_spec).
    If blueprint build or verification fails, returns (None, result, None) or
    (blueprint, failed_result, None) respectively.
    """
    blueprint: SolutionBlueprint | None = None
    if problem_type == "solve" and equation:
        blueprint = build_blueprint_solve(problem_latex, equation)
    elif problem_type == "derivative" and expression:
        blueprint = build_blueprint_derivative(problem_latex, expression, variable)
    elif problem_type == "integrate" and expression:
        blueprint = build_blueprint_indefinite_integral(problem_latex, expression, variable)
    elif problem_type == "definite_integral" and expression is not None and lower is not None and upper is not None:
        blueprint = build_blueprint_definite_integral(
            problem_latex, expression, lower, upper, variable
        )
    else:
        return (
            None,
            VerificationResult(valid=False, message=f"Unknown or incomplete problem_type: {problem_type!r}"),
            None,
        )
    result = verify_blueprint(blueprint)
    if not result.valid:
        return blueprint, result, None
    spec = blueprint_to_animation_spec(blueprint)
    return blueprint, result, spec


def run_pipeline_from_blueprint(blueprint: SolutionBlueprint) -> tuple[VerificationResult, AnimationSpec | None]:
    """
    Verify an existing blueprint and build animation spec.
    Returns (verification_result, animation_spec). On verification failure, spec is None.
    """
    result = verify_blueprint(blueprint)
    if not result.valid:
        return result, None
    return result, blueprint_to_animation_spec(blueprint)


def write_animation_spec_to_json(spec: AnimationSpec, path: str | Path) -> None:
    """Write AnimationSpec to a JSON file for Manim template layer."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(spec.model_dump_json_serializable(), f, indent=2, ensure_ascii=False)


def write_narrated_spec_to_json(spec: NarratedAnimationSpec, path: str | Path) -> None:
    """Write NarratedAnimationSpec to a JSON file for NarratedFunctionVisualizationScene."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(spec.model_dump_json_serializable(), f, indent=2, ensure_ascii=False)

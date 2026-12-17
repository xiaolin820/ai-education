"""
Symbolic Verification Layer: verify each solution step using SymPy.
Fail fast with detailed error messages if any step is invalid.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from sympy import diff, integrate, sympify

from .blueprint import _normalize_latex_to_sympy, _parse_expression
from .schemas import SolutionBlueprint, SolutionStep


@dataclass
class VerificationResult:
    """Result of verifying a blueprint: success flag and optional error message."""

    valid: bool
    step_id: str | None = None
    message: str = ""


def _parse(expr: str):
    """Parse expression (LaTeX or plain) to SymPy."""
    return _parse_expression(_normalize_latex_to_sympy(expr))


def _expressions_equal(a: str, b: str) -> bool:
    """Return True if a and b are symbolically equal."""
    try:
        ea = _parse(a)
        eb = _parse(b)
        return (ea - eb).simplify() == 0
    except Exception:
        return False


def _verify_step_solve(step: SolutionStep) -> VerificationResult:
    """Verify a solve step: plug solution(s) into equation and check equality."""
    if step.input is None or step.output is None:
        return VerificationResult(valid=False, step_id=step.id, message="solve step missing input or output")
    try:
        eq_str = step.input
        if "=" not in eq_str:
            return VerificationResult(valid=False, step_id=step.id, message="solve step input must contain '='")
        left, right = eq_str.split("=", 1)
        left_e = _parse(left.strip())
        right_e = _parse(right.strip())
        eq_expr = (left_e - right_e).simplify()
        vars_list = list(eq_expr.free_symbols)
        if not vars_list:
            return VerificationResult(valid=False, step_id=step.id, message="no variable in equation")
        var = vars_list[0]
        # output can be "2, -2" or "1/3"
        for sol_str in step.output.split(","):
            sol_str = sol_str.strip()
            if not sol_str:
                continue
            sol_val = _parse(sol_str)
            if eq_expr.subs(var, sol_val).simplify() != 0:
                return VerificationResult(
                    valid=False,
                    step_id=step.id,
                    message=f"solution {sol_str!r} does not satisfy equation",
                )
        return VerificationResult(valid=True)
    except Exception as e:
        return VerificationResult(valid=False, step_id=step.id, message=f"verify solve: {e!s}")


def _verify_step_derivative(step: SolutionStep) -> VerificationResult:
    """Verify derivative step: derivative of input must equal output."""
    if step.input is None or step.output is None:
        return VerificationResult(valid=False, step_id=step.id, message="derivative step missing input or output")
    try:
        expr = _parse(step.input)
        expected = _parse(step.output)
        var = list(expr.free_symbols) or [sympify("x")]
        var = var[0]
        actual = diff(expr, var)
        if (actual - expected).simplify() != 0:
            return VerificationResult(
                valid=False,
                step_id=step.id,
                message=f"derivative of {step.input!r} is {actual}, not {step.output!r}",
            )
        return VerificationResult(valid=True)
    except Exception as e:
        return VerificationResult(valid=False, step_id=step.id, message=f"verify derivative: {e!s}")


def _verify_step_integrate(step: SolutionStep) -> VerificationResult:
    """Verify integrate step: derivative of output must equal input."""
    if step.input is None or step.output is None:
        return VerificationResult(valid=False, step_id=step.id, message="integrate step missing input or output")
    try:
        integrand = _parse(step.input)
        antideriv = _parse(step.output)
        var = list(integrand.free_symbols) or list(antideriv.free_symbols) or [sympify("x")]
        var = var[0]
        derivative_of_antideriv = diff(antideriv, var)
        if (derivative_of_antideriv - integrand).simplify() != 0:
            return VerificationResult(
                valid=False,
                step_id=step.id,
                message=f"derivative of antiderivative {step.output!r} is {derivative_of_antideriv}, not integrand {step.input!r}",
            )
        return VerificationResult(valid=True)
    except Exception as e:
        return VerificationResult(valid=False, step_id=step.id, message=f"verify integrate: {e!s}")


def _verify_step_evaluate_bounds(step: SolutionStep) -> VerificationResult:
    """Verify evaluate_bounds: F(upper) - F(lower) must equal output."""
    if step.expression is None or step.output is None or step.lower is None or step.upper is None:
        return VerificationResult(
            valid=False,
            step_id=step.id,
            message="evaluate_bounds step missing expression, output, lower, or upper",
        )
    try:
        F = _parse(step.expression)
        var = list(F.free_symbols) or [sympify("x")]
        var = var[0]
        upper_val = sympify(str(step.upper))
        lower_val = sympify(str(step.lower))
        expected = F.subs(var, upper_val) - F.subs(var, lower_val)
        actual = _parse(step.output)
        diff = (expected - actual).simplify()
        if diff != 0 and not (hasattr(diff, "equals") and diff.equals(0)):
            try:
                if abs(float(diff)) < 1e-9:
                    return VerificationResult(valid=True)
            except (TypeError, ValueError):
                pass
            return VerificationResult(
                valid=False,
                step_id=step.id,
                message=f"evaluate_bounds: expected {expected}, got {step.output!r}",
            )
        return VerificationResult(valid=True)
    except Exception as e:
        return VerificationResult(valid=False, step_id=step.id, message=f"verify evaluate_bounds: {e!s}")


def verify_step(step: SolutionStep) -> VerificationResult:
    """Verify a single solution step. Fail fast with detailed message if invalid."""
    handlers = {
        "solve": _verify_step_solve,
        "derivative": _verify_step_derivative,
        "integrate": _verify_step_integrate,
        "evaluate_bounds": _verify_step_evaluate_bounds,
    }
    fn = handlers.get(step.operation)
    if fn is None:
        return VerificationResult(
            valid=False,
            step_id=step.id,
            message=f"unknown operation: {step.operation!r}. Supported: {list(handlers)}",
        )
    return fn(step)


def verify_blueprint(blueprint: SolutionBlueprint) -> VerificationResult:
    """
    Verify every step of a SolutionBlueprint with SymPy.
    Returns VerificationResult(valid=True) if all steps pass; otherwise fail fast
    with the first failing step and detailed message.
    """
    for step in blueprint.solution_steps:
        result = verify_step(step)
        if not result.valid:
            return result
    # Optionally verify final_answer matches last step output or is consistent
    if blueprint.solution_steps and blueprint.final_answer:
        last = blueprint.solution_steps[-1]
        last_output = last.output or last.expression
        if last_output:
            if last.operation == "solve":
                # Comma-separated solutions: compare as normalized strings (order may differ)
                a = ",".join(s.strip() for s in sorted(blueprint.final_answer.split(",")))
                b = ",".join(s.strip() for s in sorted(last_output.split(",")))
                if a != b:
                    return VerificationResult(
                        valid=False,
                        step_id=last.id,
                        message=f"final_answer {blueprint.final_answer!r} does not match last step output {last_output!r}",
                    )
            elif not _expressions_equal(blueprint.final_answer, last_output):
                return VerificationResult(
                    valid=False,
                    step_id=last.id,
                    message=f"final_answer {blueprint.final_answer!r} does not match last step output {last_output!r}",
                )
    return VerificationResult(valid=True)

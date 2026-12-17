"""
Solution Blueprint Layer: math problem (text/LaTeX) -> structured JSON solution steps.
This layer produces a SolutionBlueprint; it does NOT verify correctness (that is the Verification Layer).
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from typing import Any

from sympy import Integral, Integer, diff, integrate, solve, sympify
from sympy.parsing.latex import parse_latex

from .schemas import ProblemType, SolutionBlueprint, SolutionStep


@dataclass
class DefiniteIntegralParseResult:
    """Structured result of parsing a definite-integral LaTeX string."""

    integrand_str: str
    variable: str
    lower: float
    upper: float
    problem_latex: str


def _normalize_latex_to_sympy(s: str) -> str:
    """Convert common LaTeX fragments to SymPy-friendly form (for parsing)."""
    s = s.strip()
    # Replace \frac{a}{b} with (a)/(b) for simple cases
    s = re.sub(r"\\frac\{([^{}]+)\}\{([^{}]+)\}", r"(\1)/(\2)", s)
    s = s.replace("^", "**")
    s = s.replace(r"\cdot", "*")
    s = s.replace(r"\times", "*")
    s = s.replace(r"\left", "")
    s = s.replace(r"\right", "")
    return s


def _parse_expression(expr: str):
    """Parse expression string (LaTeX or plain) to SymPy. Prefer sympify; fallback parse_latex."""
    expr_clean = _normalize_latex_to_sympy(expr)
    try:
        return sympify(expr_clean)
    except Exception:
        try:
            return parse_latex(expr_clean)
        except Exception:
            return sympify(expr_clean)


def _symbols_from_expression(expr_str: str) -> list[str]:
    """Extract variable names that look like single letters (e.g. x, t)."""
    expr = _parse_expression(expr_str)
    return [str(s) for s in expr.free_symbols]


# ---------------------------------------------------------------------------
# Definite integral: LaTeX parsing and structured solution steps
# ---------------------------------------------------------------------------


def _normalize_definite_integral_latex(s: str) -> str:
    """Normalize LaTeX for definite-integral parsing (e.g. \\, to space, preserve \\int)."""
    s = s.strip()
    s = s.replace(r"\,", " ")
    s = s.replace(r"\;", " ")
    s = s.replace(r"\quad", " ")
    return s


def _bound_to_float(s: str) -> float | None:
    """Convert a bound string (e.g. '0', '1', '\\pi') to float for definite integral limits."""
    s = s.strip()
    # LaTeX \pi -> SymPy name 'pi' so sympify yields the constant
    s = s.replace(r"\pi", "pi")
    try:
        return float(sympify(s))
    except (TypeError, ValueError):
        return None


def _parse_definite_integral_via_sympy(latex_str: str) -> DefiniteIntegralParseResult | None:
    """
    Parse definite integral LaTeX using SymPy parse_latex when it returns an Integral
    with numeric or symbolic limits. Returns None if parsing fails or result is not
    a single definite integral.
    """
    normalized = _normalize_definite_integral_latex(latex_str)
    try:
        parsed = parse_latex(normalized)
    except Exception:
        return None
    if not isinstance(parsed, Integral):
        return None
    limits = list(parsed.limits)
    if len(limits) != 1:
        return None
    (var_sym, lower_sym, upper_sym) = limits[0]
    if lower_sym is None or upper_sym is None:
        return None
    try:
        lower_f = float(sympify(lower_sym))
        upper_f = float(sympify(upper_sym))
    except (TypeError, ValueError):
        return None
    integrand_str = str(parsed.function)
    variable = str(var_sym)
    return DefiniteIntegralParseResult(
        integrand_str=integrand_str,
        variable=variable,
        lower=lower_f,
        upper=upper_f,
        problem_latex=latex_str,
    )


def _parse_definite_integral_via_regex(latex_str: str) -> DefiniteIntegralParseResult | None:
    """
    Fallback: parse common LaTeX forms like \\int_0^1 x^2 \\, dx or \\int_{0}^{1} x^2 dx.
    Supports \\int _{lower} ^{upper} ... d var and \\int_lower^upper ... d var.
    """
    s = _normalize_definite_integral_latex(latex_str)
    # Match \int optional _ { lower } or _lower, optional ^ { upper } or ^upper
    int_match = re.match(r"\\int\s*", s, re.IGNORECASE)
    if not int_match:
        return None
    rest = s[int_match.end() :]
    # Subscript: _ { a } or _ a
    lower_val: str | None = None
    upper_val: str | None = None
    sub = re.match(r"_\s*\{([^{}]+)\}\s*", rest)
    if sub:
        lower_val = sub.group(1).strip()
        rest = rest[sub.end() :]
    else:
        sub = re.match(r"_(\d+(?:\.\d+)?)\s*", rest)
        if sub:
            lower_val = sub.group(1)
            rest = rest[sub.end() :]
    # Superscript: ^ { b } or ^ b
    sup = re.match(r"\^\s*\{([^{}]+)\}\s*", rest)
    if sup:
        upper_val = sup.group(1).strip()
        rest = rest[sup.end() :]
    else:
        sup = re.match(r"\^(\d+(?:\.\d+)?)\s*", rest)
        if sup:
            upper_val = sup.group(1)
            rest = rest[sup.end() :]
    if lower_val is None or upper_val is None:
        return None
    lower_f = _bound_to_float(lower_val)
    upper_f = _bound_to_float(upper_val)
    if lower_f is None or upper_f is None:
        return None
    # Rest: integrand then \ d var or d var (variable of integration)
    d_var = re.search(r"\\?\s*d\s*(\w+)\s*$", rest, re.IGNORECASE)
    if not d_var:
        return None
    variable = d_var.group(1).strip().lower()
    integrand_part = rest[: d_var.start()].strip()
    if not integrand_part:
        return None
    integrand_str = _normalize_latex_to_sympy(integrand_part)
    return DefiniteIntegralParseResult(
        integrand_str=integrand_str,
        variable=variable,
        lower=lower_f,
        upper=upper_f,
        problem_latex=latex_str,
    )


def parse_definite_integral_latex(latex_str: str) -> DefiniteIntegralParseResult:
    """
    Parse a definite-integral LaTeX string into integrand, variable, and bounds.
    Tries SymPy parse_latex first, then regex fallback.
    Raises ValueError if the string cannot be parsed as a definite integral.
    """
    result = _parse_definite_integral_via_sympy(latex_str)
    if result is not None:
        return result
    result = _parse_definite_integral_via_regex(latex_str)
    if result is not None:
        return result
    raise ValueError(
        f"Cannot parse as definite integral: {latex_str!r}. "
        "Expected forms: \\int_a^b f(x) dx or \\int_{{a}}^{{b}} f(x) \\, dx"
    )


def build_blueprint_definite_integral_from_latex(problem_latex: str) -> SolutionBlueprint:
    """
    Build a SolutionBlueprint for a definite integral from LaTeX input only.
    Parses the LaTeX to obtain integrand, variable, and bounds, then produces
    structured solution steps (integrate step + evaluate_bounds step).
    """
    parsed = parse_definite_integral_latex(problem_latex)
    return build_blueprint_definite_integral(
        problem_latex=parsed.problem_latex,
        expression_str=parsed.integrand_str,
        lower=parsed.lower,
        upper=parsed.upper,
        variable=parsed.variable,
    )


def build_blueprint_solve(problem_latex: str, equation_str: str) -> SolutionBlueprint:
    """
    Build a solution blueprint for solving an equation.
    equation_str: e.g. "x**2 - 4 = 0" or "2*x + 1 = 5"
    """
    if "=" in equation_str:
        left, right = equation_str.split("=", 1)
        left_e = _parse_expression(_normalize_latex_to_sympy(left.strip()))
        right_e = _parse_expression(_normalize_latex_to_sympy(right.strip()))
        eq_expr = left_e - right_e
    else:
        eq_expr = _parse_expression(_normalize_latex_to_sympy(equation_str))
    vars_list = [str(s) for s in eq_expr.free_symbols]
    if not vars_list:
        vars_list = ["x"]
    var_sym = sympify(vars_list[0])
    sol = solve(eq_expr, var_sym)
    steps = [
        SolutionStep(
            id="step_1",
            operation="solve",
            input=equation_str,
            output=", ".join(str(s) for s in sol) if sol else "",
        )
    ]
    final = ", ".join(str(s) for s in sol) if sol else ""
    return SolutionBlueprint(
        problem_latex=problem_latex,
        problem_type="solve",
        variables=vars_list,
        solution_steps=steps,
        final_answer=final,
    )


def build_blueprint_derivative(problem_latex: str, expression_str: str, variable: str = "x") -> SolutionBlueprint:
    """Build a solution blueprint for derivative of expression with respect to variable."""
    expr = _parse_expression(expression_str)
    var = sympify(variable)
    result = diff(expr, var)
    steps = [
        SolutionStep(
            id="step_1",
            operation="derivative",
            input=expression_str,
            output=str(result),
        )
    ]
    return SolutionBlueprint(
        problem_latex=problem_latex,
        problem_type="derivative",
        variables=[variable],
        solution_steps=steps,
        final_answer=str(result),
    )


def build_blueprint_indefinite_integral(
    problem_latex: str, expression_str: str, variable: str = "x"
) -> SolutionBlueprint:
    """Build a solution blueprint for indefinite integral."""
    expr = _parse_expression(expression_str)
    var = sympify(variable)
    result = integrate(expr, var)
    steps = [
        SolutionStep(
            id="step_1",
            operation="integrate",
            input=expression_str,
            output=str(result),
        )
    ]
    return SolutionBlueprint(
        problem_latex=problem_latex,
        problem_type="integrate",
        variables=[variable],
        solution_steps=steps,
        final_answer=str(result),
    )


def build_blueprint_definite_integral(
    problem_latex: str,
    expression_str: str,
    lower: float,
    upper: float,
    variable: str = "x",
) -> SolutionBlueprint:
    """Build a solution blueprint for definite integral int_lower^upper expr dx."""
    expr = _parse_expression(expression_str)
    var = sympify(variable)
    antiderivative = integrate(expr, var)
    # Use Integer bounds when whole numbers so result stays exact (e.g. 1/3 not 0.333...)
    if lower == int(lower) and upper == int(upper):
        lower_val = Integer(int(lower))
        upper_val = Integer(int(upper))
    else:
        lower_val = sympify(str(lower))
        upper_val = sympify(str(upper))
    result = antiderivative.subs(var, upper_val) - antiderivative.subs(var, lower_val)
    steps = [
        SolutionStep(
            id="step_1",
            operation="integrate",
            input=expression_str,
            output=str(antiderivative),
        ),
        SolutionStep(
            id="step_2",
            operation="evaluate_bounds",
            expression=str(antiderivative),
            lower=float(lower_val),
            upper=float(upper_val),
            output=str(result),
        ),
    ]
    return SolutionBlueprint(
        problem_latex=problem_latex,
        problem_type="definite_integral",
        variables=[variable],
        solution_steps=steps,
        final_answer=str(result),
    )


def blueprint_to_json(blueprint: SolutionBlueprint) -> str:
    """Serialize SolutionBlueprint to JSON string."""
    return json.dumps(blueprint.model_dump_json_serializable(), indent=2)


def blueprint_from_json(data: str | dict[str, Any]) -> SolutionBlueprint:
    """Deserialize JSON (string or dict) to SolutionBlueprint."""
    if isinstance(data, str):
        data = json.loads(data)
    return SolutionBlueprint.model_validate(data)

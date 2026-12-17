"""
Animation Specification Layer: convert verified SolutionBlueprint into
an AnimationSpec (animation intent only; no Manim API here).
Describes coordinate system, functions, formulas, animated objects.
"""

from __future__ import annotations

import re
from typing import Any, Literal

from sympy import sympify

from .audio.audio_spec import STEP_AREA, STEP_AXES, STEP_CURVE, STEP_MOVING_DOT
from .schemas import (
    AnimatedObjectSpec,
    AnimationSpec,
    AxesSpec,
    BeatAnimationDescriptor,
    BeatAnimationType,
    BeatSpec,
    CoordinateSystemSpec,
    FormulaStepSpec,
    FunctionSpec,
    FunctionVisualizationSpec,
    NarrationSegment,
    NarratedAnimationSpec,
    SolutionBlueprint,
)


def _expr_to_manim_safe(expr_str: str) -> str:
    """Convert expression to form safe for Manim (e.g. x**2 for plotting)."""
    s = expr_str.strip().replace("^", "**")
    s = re.sub(r"\b(\d+)/(\d+)\b", r"(\1)/(\2)", s)
    return s


def _suggest_ranges(expr_str: str, lower: float | None, upper: float | None) -> tuple[tuple[float, float], tuple[float, float]]:
    """Suggest x_range and y_range for a function and optional bounds."""
    try:
        x = sympify("x")
        expr = sympify(_expr_to_manim_safe(expr_str))
        if lower is not None and upper is not None:
            x_min = min(lower, upper) - 0.5
            x_max = max(lower, upper) + 0.5
        else:
            x_min, x_max = -2.0, 2.0
        xs = [x_min + (x_max - x_min) * i / 20 for i in range(21)]
        ys = [float(expr.subs(x, xi)) for xi in xs if abs(xi) < 1e9]
        if not ys:
            y_min, y_max = -1.0, 1.0
        else:
            y_min, y_max = min(ys), max(ys)
            pad = max((y_max - y_min) * 0.1, 0.2)
            y_min -= pad
            y_max += pad
        return (x_min, x_max), (y_min, y_max)
    except Exception:
        return (-1.5, 1.5), (-0.2, 1.2)


def blueprint_to_animation_spec(blueprint: SolutionBlueprint) -> AnimationSpec:
    """
    Convert a verified SolutionBlueprint into an AnimationSpec (intent only).
    Chooses scene_type and fills coordinate_system, functions, animated_objects,
    formula_steps as appropriate. No Manim API is used here.
    """
    problem_type: str = blueprint.problem_type
    steps = blueprint.solution_steps

    if problem_type == "definite_integral":
        # Function visualization with moving dot / area from lower to upper
        integrand_str = None
        lower_val = upper_val = None
        for s in steps:
            if s.operation == "integrate" and s.input:
                integrand_str = s.input
            if s.operation == "evaluate_bounds" and s.lower is not None and s.upper is not None:
                lower_val, upper_val = s.lower, s.upper
        integrand_str = integrand_str or "x**2"
        lower_val = lower_val if lower_val is not None else 0.0
        upper_val = upper_val if upper_val is not None else 1.0
        x_range, y_range = _suggest_ranges(integrand_str, lower_val, upper_val)
        coord = CoordinateSystemSpec(x_range=x_range, y_range=y_range)
        func_expr = _expr_to_manim_safe(integrand_str)
        functions = [FunctionSpec(expression=func_expr, color="BLUE")]
        animated_objects = [
            AnimatedObjectSpec(type="moving_dot", function=func_expr, from_=lower_val, to=upper_val),
            AnimatedObjectSpec(type="area_under_curve", function=func_expr, from_=lower_val, to=upper_val),
        ]
        formula_steps = [
            FormulaStepSpec(latex=step.input or step.expression or step.output or "", label=step.id)
            for step in steps
        ]
        if blueprint.final_answer:
            formula_steps.append(FormulaStepSpec(latex=f"\\Rightarrow \\quad {blueprint.final_answer}", label="final"))
        # 讲解音频：与动画步骤顺序一致（axes → curve → moving_dot → area）
        narration_segments = [
            NarrationSegment(step_id=STEP_AXES, text="先画出坐标轴，标出积分区间。"),
            NarrationSegment(step_id=STEP_CURVE, text="再画出被积函数的曲线。"),
            NarrationSegment(step_id=STEP_MOVING_DOT, text="动点从积分下限移动到上限，表示积分变量变化。"),
            NarrationSegment(step_id=STEP_AREA, text="曲线下方、区间内的面积就是定积分的几何意义。"),
        ]
        return AnimationSpec(
            scene_type="function_visualization",
            coordinate_system=coord,
            functions=functions,
            animated_objects=animated_objects,
            formula_steps=formula_steps,
            title=blueprint.problem_latex[:60] + ("..." if len(blueprint.problem_latex) > 60 else ""),
            narration_segments=narration_segments,
        )

    if problem_type == "integrate":
        # Indefinite integral: formula derivation
        formula_steps = []
        for step in steps:
            formula_steps.append(FormulaStepSpec(latex=step.input or "", label=f"Integrate: {step.id}"))
            formula_steps.append(FormulaStepSpec(latex=step.output or "", label=""))
        if blueprint.final_answer:
            formula_steps.append(FormulaStepSpec(latex=f"\\Rightarrow \\quad {blueprint.final_answer}", label="final"))
        return AnimationSpec(
            scene_type="formula_derivation",
            formula_steps=formula_steps,
            title=blueprint.problem_latex[:60] + ("..." if len(blueprint.problem_latex) > 60 else ""),
        )

    if problem_type == "derivative":
        formula_steps = []
        for step in steps:
            formula_steps.append(FormulaStepSpec(latex=step.input or "", label=step.id))
            formula_steps.append(FormulaStepSpec(latex=step.output or "", label=""))
        if blueprint.final_answer:
            formula_steps.append(FormulaStepSpec(latex=f"\\Rightarrow \\quad {blueprint.final_answer}", label="final"))
        return AnimationSpec(
            scene_type="formula_derivation",
            formula_steps=formula_steps,
            title=blueprint.problem_latex[:60] + ("..." if len(blueprint.problem_latex) > 60 else ""),
        )

    if problem_type == "solve":
        formula_steps = []
        for step in steps:
            formula_steps.append(FormulaStepSpec(latex=step.input or "", label=step.id))
            formula_steps.append(FormulaStepSpec(latex=step.output or "", label=""))
        if blueprint.final_answer:
            formula_steps.append(FormulaStepSpec(latex=f"x = {blueprint.final_answer}", label="final"))
        return AnimationSpec(
            scene_type="formula_derivation",
            formula_steps=formula_steps,
            title=blueprint.problem_latex[:60] + ("..." if len(blueprint.problem_latex) > 60 else ""),
        )

    # Fallback: formula derivation with all steps
    formula_steps = [
        FormulaStepSpec(latex=(s.input or s.expression or s.output or ""), label=s.id)
        for s in steps
    ]
    if blueprint.final_answer:
        formula_steps.append(FormulaStepSpec(latex=blueprint.final_answer, label="final"))
    return AnimationSpec(
        scene_type="formula_derivation",
        formula_steps=formula_steps,
        title=blueprint.problem_latex[:50] or "Solution",
    )


# ---------------------------------------------------------------------------
# Beat 卡点：AnimationSpec → NarratedAnimationSpec（一句讲解 = 一个 beat）
# ---------------------------------------------------------------------------

_STEP_TO_ANIMATION_TYPE: dict[str, BeatAnimationType] = {
    STEP_AXES: "axes",
    STEP_CURVE: "curve",
    STEP_MOVING_DOT: "moving_dot",
    STEP_AREA: "area",
}


def animation_spec_to_narrated_spec(spec: AnimationSpec) -> NarratedAnimationSpec | None:
    """
    从 AnimationSpec（含 narration_segments + 函数可视化数据）派生 NarratedAnimationSpec。
    每个 narration_segment 对应一个 BeatSpec；Blueprint/Spec 层只生成「讲什么 + 画什么」，
    Scene 层只负责「什么时候播 + 怎么播」。
    若 spec 无 narration_segments 或无可用的 axes/function 数据，返回 None。
    """
    segments = spec.narration_segments or []
    if not segments:
        return None
    fv: FunctionVisualizationSpec | None = spec.function_visualization
    coord = spec.coordinate_system
    axes_spec: AxesSpec | None = None
    func_expr: str | None = None
    moving_from, moving_to = None, None
    area_from, area_to = None, None
    func_color = "BLUE"
    if fv and fv.axes:
        axes_spec = fv.axes
        if fv.functions:
            func_expr = fv.functions[0].expression
            func_color = getattr(fv.functions[0], "color", "BLUE") or "BLUE"
        for md in fv.moving_dots or []:
            moving_from, moving_to = md.from_, md.to
            if func_expr is None:
                func_expr = md.function
            break
    if coord and axes_spec is None:
        axes_spec = AxesSpec(x_range=coord.x_range, y_range=coord.y_range)
    if coord and not func_expr and spec.functions:
        func_expr = spec.functions[0].expression
        func_color = getattr(spec.functions[0], "color", "BLUE") or "BLUE"
    for obj in spec.animated_objects or []:
        if obj.type == "moving_dot" and moving_from is None:
            moving_from, moving_to = obj.from_, obj.to
            if func_expr is None:
                func_expr = obj.function
        elif obj.type == "area_under_curve" and area_from is None:
            area_from, area_to = obj.from_, obj.to
            if func_expr is None:
                func_expr = obj.function
    if axes_spec is None or func_expr is None:
        return None
    if moving_from is None:
        moving_from, moving_to = 0.0, 1.0
    if area_from is None:
        area_from, area_to = moving_from, moving_to
    beats: list[BeatSpec] = []
    for i, seg in enumerate(segments):
        step_id = (seg.step_id or "").strip()
        anim_type = _STEP_TO_ANIMATION_TYPE.get(step_id)
        if anim_type is None:
            continue
        params: dict[str, Any] = {}
        if anim_type == "curve":
            params = {"expression": func_expr, "color": func_color}
        elif anim_type == "moving_dot":
            params = {"from": moving_from, "to": moving_to, "function": func_expr}
        elif anim_type == "area":
            params = {"from": area_from, "to": area_to, "function": func_expr}
        beats.append(
            BeatSpec(
                beat_id=f"beat_{i}",
                narration_text=seg.text or "",
                audio_file=None,
                animations=[BeatAnimationDescriptor(type=anim_type, params=params)],
            )
        )
    if not beats:
        return None
    return NarratedAnimationSpec(
        scene_type="narrated_function_visualization",
        beats=beats,
        axes_config=axes_spec,
        function_expression=func_expr,
        title=spec.title,
    )

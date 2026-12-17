"""
三阶段架构 - 阶段二：镜头执行规划（受限生成）。

输入：Storyboard Plan（JSON）
输出：Scene Execution Plan（JSON），仍为抽象指令，不写 Manim 代码。
"""

from __future__ import annotations

import re
from pathlib import Path

from ..schemas import (
    AxesSpec,
    ExecutionAction,
    ExecutionBeat,
    ExecutionZoneType,
    LayoutConfig,
    SceneExecutionPlan,
    StoryboardBeat,
    StoryboardPlan,
)


def _infer_visual_type(visual_intent: str) -> str:
    """从 visual_intent 推断左侧图形类型。"""
    h = (visual_intent or "").lower()
    if "坐标" in h or "轴" in h or "axes" in h:
        return "axes"
    if "曲线" in h or "函数" in h or "curve" in h or "图" in h:
        return "curve"
    if "面积" in h or "阴影" in h or "area" in h or "积分" in h:
        return "area"
    if "动点" in h or "点" in h or "移动" in h or "dot" in h:
        return "moving_dot"
    return "none"


def _parse_function_and_interval(plan: StoryboardPlan) -> tuple[str, float, float]:
    """从 problem_title 与 beats 的 visual_intent/step_update 解析函数与区间。"""
    text = (plan.problem_title or "") + " " + " ".join(
        b.visual_intent + " " + b.step_update for b in plan.beats
    )
    low, high = 0.0, 1.0
    m = re.search(r"\[?\s*([0-9.]+)\s*[,，]\s*([0-9.]+)\s*\]?", text)
    if m:
        try:
            low = float(m.group(1))
            high = float(m.group(2))
        except ValueError:
            pass
    low, high = min(low, high), max(low, high)
    expr = "x**2"
    if "x**3" in text or "x^3" in text or "x³" in text:
        expr = "x**3"
    elif "sin" in text or "sinx" in text:
        expr = "sin(x)"
    return expr, low, high


def storyboard_to_execution_plan(plan: StoryboardPlan) -> SceneExecutionPlan:
    """
    将 Storyboard Plan 转为 Scene Execution Plan（规则映射）。
    不写 Manim 代码，只生成抽象动作：add/update/clear + target_zone + object_type + params。
    """
    func_expr, low, high = _parse_function_and_interval(plan)
    x_min = min(low, high) - 0.5
    x_max = max(low, high) + 0.5
    y_max = max(1.0, (x_max - x_min) ** 2 * 0.5)
    axes_config = AxesSpec(x_range=(x_min, x_max), y_range=(-0.2, y_max))

    left_state: list[str] = []  # 已添加的左侧对象类型，用于 inherit_previous 与 add/update
    execution_beats: list[ExecutionBeat] = []

    for i, beat in enumerate(plan.beats):
        vtype = _infer_visual_type(beat.visual_intent)
        left_actions: list[ExecutionAction] = []

        if vtype == "axes":
            left_actions.append(ExecutionAction(
                action="add",
                target_zone="left",
                object_type="axes",
                params={"x_range": [x_min, x_max], "y_range": [-0.2, y_max]},
            ))
            left_state.append("axes")
        elif vtype == "curve":
            left_actions.append(ExecutionAction(
                action="add",
                target_zone="left",
                object_type="curve",
                params={"expression": func_expr, "color": "BLUE"},
            ))
            left_state.append("curve")
        elif vtype == "moving_dot":
            left_actions.append(ExecutionAction(
                action="add",
                target_zone="left",
                object_type="moving_dot",
                params={"from": low, "to": high, "function": func_expr},
            ))
            left_state.append("moving_dot")
        elif vtype == "area":
            left_actions.append(ExecutionAction(
                action="add",
                target_zone="left",
                object_type="area",
                params={"from": low, "to": high, "function": func_expr},
            ))
            left_state.append("area")

        right_actions: list[ExecutionAction] = []
        if beat.step_update:
            right_actions.append(ExecutionAction(
                action="add",
                target_zone="right",
                object_type="step_text",
                params={"text": beat.step_update, "highlight": False},
            ))

        inherit = i > 0 and (vtype == "none" or vtype in ("curve", "moving_dot", "area"))
        execution_beats.append(ExecutionBeat(
            beat_id=beat.beat_id,
            narration_text=beat.narration_text,
            audio_file=None,
            audio_duration=None,
            left_actions=left_actions,
            right_actions=right_actions,
            bottom_content=beat.narration_text,
            inherit_previous=inherit,
        ))

    return SceneExecutionPlan(
        problem_title=plan.problem_title or "数学题",
        beats=execution_beats,
        layout_config=LayoutConfig(subtitle_max_width_ratio=0.8, left_width_ratio=0.5, right_width_ratio=0.5),
        axes_config=axes_config,
        function_expression=func_expr,
    )

"""
讲解音频与动画步骤对齐的 step_id 常量（供模板管道与 Scene 共用）。
不包含 TTS 逻辑，仅数据约定。
"""

from __future__ import annotations

# 函数可视化场景中与动画顺序一致的 step_id
STEP_AXES = "axes"
STEP_CURVE = "curve"
STEP_MOVING_DOT = "moving_dot"
STEP_AREA = "area"

# 公式推导场景可按 step_0, step_1, ... 或 formula_0, formula_1
STEP_FORMULA_PREFIX = "step_"

FUNCTION_VISUALIZATION_STEP_ORDER = [STEP_AXES, STEP_CURVE, STEP_MOVING_DOT, STEP_AREA]

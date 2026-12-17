"""
Manim 入口：供 manim CLI 直接加载，避免相对导入导致 ModuleNotFoundError。
在项目根目录执行：manim -q l manim_scenes.py FunctionVisualizationScene
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from edu_math.manim_templates.scenes import (
    FixedLayoutScene as _FixedLayoutScene,
    FormulaDerivationScene as _FormulaDerivationScene,
    FunctionVisualizationScene as _FunctionVisualizationScene,
    NarratedFunctionVisualizationScene as _NarratedFunctionVisualizationScene,
)


# Manim 只认“在本模块内定义”的 Scene 子类，所以用本地子类再暴露一次
class FormulaDerivationScene(_FormulaDerivationScene):
    pass


class FunctionVisualizationScene(_FunctionVisualizationScene):
    pass


class NarratedFunctionVisualizationScene(_NarratedFunctionVisualizationScene):
    pass


class FixedLayoutScene(_FixedLayoutScene):
    """三阶段架构：固定版式（Top 标题 / Left 图 / Right 步骤 / Bottom 字幕），纯执行层。"""
    pass


__all__ = [
    "FormulaDerivationScene",
    "FunctionVisualizationScene",
    "NarratedFunctionVisualizationScene",
    "FixedLayoutScene",
]

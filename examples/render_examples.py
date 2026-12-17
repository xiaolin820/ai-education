"""
画图示例：跑几条数学题管道，生成 AnimationSpec 并调用 Manim 渲染。

在项目根目录执行（需已安装 manim）：
    python examples/render_examples.py

会依次渲染 3 个用例：定积分（函数图+动点）、解方程（公式推导）、求导（公式推导）。
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

# 项目根目录、src 加入 path，便于 import edu_math
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
OUTPUT = Path(__file__).resolve().parent / "output"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from edu_math.pipeline import run_pipeline, write_animation_spec_to_json  # noqa: E402
from edu_math.schemas import AnimationSpec  # noqa: E402


def run_manim(spec_path: Path, scene_class: str) -> bool:
    """用指定 spec 文件跑 Manim 渲染。返回是否成功。"""
    env = os.environ.copy()
    env["EDU_MATH_SPEC_JSON"] = str(spec_path.resolve())
    env["PYTHONPATH"] = str(SRC)
    # 用根目录入口脚本，避免 manim 直接加载 scenes.py 时相对导入失败
    scene_file = str(ROOT / "manim_scenes.py")
    cmd = [
        sys.executable, "-m", "manim",
        "-q", "l",  # 低质量快速预览（新版 Manim 用 -q l 替代 -ql）
        scene_file,
        scene_class,
    ]
    print(f"  执行: EDU_MATH_SPEC_JSON={spec_path.name} manim -q l ... {scene_class}")
    r = subprocess.run(cmd, env=env, cwd=ROOT)
    return r.returncode == 0


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    cases = [
        {
            "name": "definite_integral_x2",
            "title": "定积分 ∫₀¹ x² dx = 1/3",
            "kwargs": {
                "problem_type": "definite_integral",
                "problem_latex": r"\int_0^1 x^2 \, dx",
                "expression": "x**2",
                "variable": "x",
                "lower": 0.0,
                "upper": 1.0,
            },
            "scene": "FunctionVisualizationScene",
        },
        {
            "name": "solve_quadratic",
            "title": "解方程 x² - 4 = 0",
            "kwargs": {
                "problem_type": "solve",
                "problem_latex": "x^2 - 4 = 0",
                "equation": "x**2 - 4 = 0",
            },
            "scene": "FormulaDerivationScene",
        },
        {
            "name": "derivative_x3",
            "title": "求导 d/dx(x³) = 3x²",
            "kwargs": {
                "problem_type": "derivative",
                "problem_latex": r"\frac{d}{dx} x^3",
                "expression": "x**3",
                "variable": "x",
            },
            "scene": "FormulaDerivationScene",
        },
        {
            "name": "definite_integral_sinx",
            "title": "定积分 ∫₀^π sin x dx = 2",
            "kwargs": {
                "problem_type": "definite_integral",
                "problem_latex": r"\int_0^{\pi} \sin x \, dx",
                "expression": "sin(x)",
                "variable": "x",
                "lower": 0.0,
                "upper": 3.141592653589793,  # pi
            },
            "scene": "FunctionVisualizationScene",
        },
    ]

    for i, case in enumerate(cases, 1):
        name = case["name"]
        title = case["title"]
        kwargs = case["kwargs"]
        scene_class = case["scene"]
        spec_path = OUTPUT / f"spec_{name}.json"
        print(f"\n[{i}/{len(cases)}] {title}")
        bp, result, spec = run_pipeline(**kwargs)
        if not result.valid:
            print(f"  验证失败: {result.message}")
            continue
        if spec is None:
            print("  未生成动画 spec")
            continue
        write_animation_spec_to_json(spec, spec_path)
        print(f"  已写入: {spec_path}")
        ok = run_manim(spec_path, scene_class)
        print(f"  渲染: {'成功' if ok else '失败'}")

    print("\n完成。视频在 media/ 或项目 manim 输出目录。")


if __name__ == "__main__":
    main()

"""
最小可运行示例：定积分 + 2–3 段讲解音频 → 带旁白的 Manim 视频。

流程：模板管道生成 AnimationSpec（含 narration_segments 文本）
      → narration_generator 用 TTS 生成 .mp3 并回填 audio_file
      → 写回 spec JSON → Manim FunctionVisualizationScene 按步骤播放音频。

在项目根目录执行（需 manim；可选 pip install edge-tts 以生成真实语音）：
    python examples/render_with_narration.py

未安装 edge-tts 时使用 NoOpTTSEngine（不报错，仅生成空音频文件，视频无声音）。
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
OUTPUT = Path(__file__).resolve().parent / "output"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from edu_math.audio import generate_narration_audio, get_default_tts_engine
from edu_math.pipeline import run_pipeline, write_animation_spec_to_json


def run_manim(spec_path: Path, scene_class: str) -> bool:
    env = os.environ.copy()
    env["EDU_MATH_SPEC_JSON"] = str(spec_path.resolve())
    env["PYTHONPATH"] = str(SRC)
    scene_file = str(ROOT / "manim_scenes.py")
    cmd = [
        sys.executable, "-m", "manim",
        "-q", "l",
        scene_file,
        scene_class,
    ]
    print(f"  执行: manim -q l ... {scene_class}")
    r = subprocess.run(cmd, env=env, cwd=ROOT)
    return r.returncode == 0


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    name = "definite_integral_x2_narration"
    spec_path = OUTPUT / f"spec_{name}.json"

    print("1. 模板管道：定积分 ∫₀¹ x² dx → 蓝图 → 验证 → AnimationSpec（含讲解文本）")
    bp, result, spec = run_pipeline(
        problem_type="definite_integral",
        problem_latex=r"\int_0^1 x^2 \, dx",
        expression="x**2",
        variable="x",
        lower=0.0,
        upper=1.0,
    )
    if not result.valid:
        print(f"  验证失败: {result.message}")
        return
    if spec is None:
        print("  未生成 spec")
        return
    segments = spec.narration_segments or []
    print(f"  讲解段落数: {len(segments)}")

    print("2. 讲解音频：TTS 生成 .mp3，回填 audio_file")
    tts = get_default_tts_engine()
    print(f"  TTS 引擎: {type(tts).__name__}")
    spec = generate_narration_audio(spec, OUTPUT, tts=tts, file_ext=".mp3")
    write_animation_spec_to_json(spec, spec_path)
    print(f"  已写入: {spec_path}（含 audio_file）")

    print("3. Manim 渲染（带旁白）")
    ok = run_manim(spec_path, "FunctionVisualizationScene")
    print("  渲染: " + ("成功" if ok else "失败"))
    print("\n完成。视频在 media/ 或 Manim 输出目录；若已安装 edge-tts 则带讲解语音。")


if __name__ == "__main__":
    main()



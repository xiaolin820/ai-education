"""
最小可运行示例：方案一 音频驱动 Beat（Audio-Driven Beat），音画严格同步。

- 一个函数图像 y=x² + 动点（0→1）
- ≥3 个 beat：坐标轴 → 曲线 → 动点（+ 可选 area）
- 每个 beat = 一句讲解 + 一个动画；run_time 唯一来自音频文件时长，禁止手写 run_time
- Scene 仅通过 play_beat(beat) 执行，一个 beat 内只允许一次 play；字幕与音频同生命周期

流程：
  1. 构建 NarratedAnimationSpec（beats 含 narration_text、animations；无 run_time/audio_duration）
  2. generate_beat_audio：每句 TTS → beat_00.mp3, ...，回填 audio_file（时长运行时从文件读取）
  3. 写入 narrated_spec.json
  4. Manim NarratedFunctionVisualizationScene 仅调用 play_beat(beat)：读音频时长 → 字幕 → add_sound → 一次 play(run_time=音频时长) → 去字幕

在项目根目录执行（需 manim；可选 pip install edge-tts）：
    python examples/render_beat_narration.py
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

from edu_math.animation_spec import animation_spec_to_narrated_spec
from edu_math.audio import generate_beat_audio, get_default_tts_engine
from edu_math.pipeline import run_pipeline, write_narrated_spec_to_json


def run_manim_narrated(spec_path: Path, scene_class: str = "NarratedFunctionVisualizationScene") -> bool:
    env = os.environ.copy()
    env["EDU_MATH_NARRATED_SPEC_JSON"] = str(spec_path.resolve())
    env["PYTHONPATH"] = str(SRC)
    scene_file = str(ROOT / "manim_scenes.py")
    cmd = [
        sys.executable, "-m", "manim",
        "-q", "l",
        scene_file,
        scene_class,
    ]
    print(f"  Running: manim -q l ... {scene_class}")
    r = subprocess.run(cmd, env=env, cwd=ROOT)
    return r.returncode == 0


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    name = "beat_narration_x2"
    spec_path = OUTPUT / f"narrated_spec_{name}.json"

    print("1. Template pipeline: definite integral -> AnimationSpec -> NarratedAnimationSpec (3 beats)")
    _, result, anim_spec = run_pipeline(
        problem_type="definite_integral",
        problem_latex=r"\int_0^1 x^2 \, dx",
        expression="x**2",
        variable="x",
        lower=0.0,
        upper=1.0,
    )
    if not result.valid or anim_spec is None:
        print("  Validation failed or no spec; using hand-written NarratedAnimationSpec")
        from edu_math.schemas import (
            AxesSpec,
            BeatAnimationDescriptor,
            BeatSpec,
            NarratedAnimationSpec,
        )
        narrated_spec = NarratedAnimationSpec(
            scene_type="narrated_function_visualization",
            beats=[
                BeatSpec(
                    beat_id="beat_0",
                    narration_text="先画出坐标轴，标出积分区间。",
                    animations=[BeatAnimationDescriptor(type="axes", params={})],
                ),
                BeatSpec(
                    beat_id="beat_1",
                    narration_text="再画出被积函数 y 等于 x 平方的曲线。",
                    animations=[BeatAnimationDescriptor(type="curve", params={"expression": "x**2", "color": "BLUE"})],
                ),
                BeatSpec(
                    beat_id="beat_2",
                    narration_text="动点从积分下限移动到上限，表示积分变量变化。",
                    animations=[BeatAnimationDescriptor(type="moving_dot", params={"from": 0, "to": 1, "function": "x**2"})],
                ),
            ],
            axes_config=AxesSpec(x_range=(-0.5, 1.5), y_range=(-0.2, 1.2)),
            function_expression="x**2",
            title=r"\int_0^1 x^2 \, dx",
        )
    else:
        narrated_spec = animation_spec_to_narrated_spec(anim_spec)
        if narrated_spec is None:
            print("  animation_spec_to_narrated_spec returned None, exit")
            return
        # 只保留前 3 个 beat 作为最小示例（axes, curve, moving_dot）
        narrated_spec = narrated_spec.model_copy(
            update={"beats": narrated_spec.beats[:3]}
        )
    print(f"  beats count: {len(narrated_spec.beats)}")

    print("2. Beat audio: TTS per beat -> beat_00.mp3, ... (fill audio_file; duration at runtime from file)")
    tts = get_default_tts_engine()
    print(f"  TTS engine: {type(tts).__name__}")
    narrated_spec = generate_beat_audio(narrated_spec, OUTPUT, tts=tts, file_ext=".mp3")
    write_narrated_spec_to_json(narrated_spec, spec_path)
    print(f"  Written: {spec_path}")

    print("3. Manim render (NarratedFunctionVisualizationScene: play_beat only, run_time=audio duration)")
    ok = run_manim_narrated(spec_path)
    print("  Render: " + ("OK" if ok else "FAIL"))
    print("\nDone. Video in media/videos/ or Manim output dir; audio and animation synced by beat.")


if __name__ == "__main__":
    main()

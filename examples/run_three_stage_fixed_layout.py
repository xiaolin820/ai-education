"""
三阶段架构示例：固定版式（Top 标题 / Left 图 / Right 步骤 / Bottom 字幕），音画同步。

不调用 LLM，使用手写 Storyboard Plan，便于本地直接运行。
流程：StoryboardPlan → SceneExecutionPlan → TTS → 写 JSON → Manim FixedLayoutScene → MP4。

在项目根目录执行（需 manim、ffmpeg；可选 edge-tts）：
    python examples/run_three_stage_fixed_layout.py

输出：examples/output/three_stage_fixed_layout/ 下的 scene_execution_plan.json、narration_full.mp3、
以及 media/videos/manim_scenes/.../FixedLayoutScene.mp4。
"""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
OUTPUT = ROOT / "examples" / "output" / "three_stage_fixed_layout"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from edu_math.schemas import StoryboardBeat, StoryboardPlan
from edu_math.experimental.execution_planning import storyboard_to_execution_plan
from edu_math.experimental.three_stage_pipeline import (
    generate_audio_for_execution_plan,
    concatenate_execution_plan_audio,
    write_execution_plan_to_json,
    run_manim_fixed_layout,
)
from edu_math.experimental.llm_manim_pipeline import get_rendered_video_path
from edu_math.audio import get_default_tts_engine


def build_example_storyboard() -> StoryboardPlan:
    """手写分镜规划：定积分 y=x² 在 [0,1]，≥3 个 beat。"""
    return StoryboardPlan(
        problem_title="求 y = x² 在区间 [0, 1] 上的定积分",
        beats=[
            StoryboardBeat(
                beat_id="beat_0",
                teaching_goal="理解题意：求曲线下面积",
                narration_text="我们要求函数 y 等于 x 平方在零到一区间上的定积分，也就是这段曲线下的面积。",
                visual_intent="画出直角坐标系与函数曲线",
                step_update="题目：∫₀¹ x² dx",
            ),
            StoryboardBeat(
                beat_id="beat_1",
                teaching_goal="看到积分区间与动点",
                narration_text="在区间零到一上，我们用动点从零移动到一来表示积分区间。",
                visual_intent="在曲线上从 0 到 1 移动的点",
                step_update="积分区间 [0, 1]",
            ),
            StoryboardBeat(
                beat_id="beat_2",
                teaching_goal="看到曲边梯形面积",
                narration_text="曲线与 x 轴围成的曲边梯形面积就是定积分的几何意义。",
                visual_intent="标出积分区间下的阴影面积",
                step_update="面积 = ∫₀¹ x² dx = 1/3",
            ),
        ],
    )


def main() -> None:
    OUTPUT.mkdir(parents=True, exist_ok=True)
    print("1. Storyboard Plan (definite integral x^2 [0,1], 3 beats)")
    storyboard = build_example_storyboard()
    print(f"   title length: {len(storyboard.problem_title)}, beats: {len(storyboard.beats)}")

    print("2. Stage 2: Storyboard -> Scene Execution Plan")
    plan = storyboard_to_execution_plan(storyboard)
    print(f"   execution beats: {len(plan.beats)}")

    print("3. TTS + concat single track")
    tts = get_default_tts_engine()
    plan = generate_audio_for_execution_plan(plan, OUTPUT, tts=tts, file_ext=".mp3")
    concatenate_execution_plan_audio(plan, OUTPUT)
    plan_path = OUTPUT / "scene_execution_plan.json"
    write_execution_plan_to_json(plan, plan_path)
    print(f"   written: {plan_path}")

    print("4. Manim FixedLayoutScene (top title / left graph / right steps / bottom subtitle)")
    ok, err = run_manim_fixed_layout(
        plan_path,
        project_root=ROOT,
        quality="l",
        timeout_seconds=120,
    )
    if not ok:
        print("   render failed:", err)
        sys.exit(1)
    video_path = get_rendered_video_path(ROOT / "manim_scenes.py", "FixedLayoutScene")
    if video_path and video_path.exists():
        print(f"   video: {video_path}")
    else:
        print("   video path not found; check media/videos/manim_scenes/")


if __name__ == "__main__":
    main()

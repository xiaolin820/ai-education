"""
三阶段管道：分镜规划 → 执行规划 → Manim 渲染。

禁止 LLM 直接生成 Manim 代码；Manim 仅作固定版式执行层。
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

from ..schemas import ExecutionBeat, SceneExecutionPlan
from ..audio.beat_audio import MERGED_NARRATION_FILENAME
from ..audio.duration import get_audio_duration
from ..audio.tts_engine import TTSEngine, get_default_tts_engine
from .storyboard_planning import run_storyboard_planning, StoryboardResult
from .execution_planning import storyboard_to_execution_plan
from .llm_manim_pipeline import get_rendered_video_path


def generate_audio_for_execution_plan(
    plan: SceneExecutionPlan,
    output_dir: str | Path,
    *,
    tts: TTSEngine | None = None,
    file_ext: str = ".mp3",
) -> SceneExecutionPlan:
    """为 ExecutionPlan 的每个 beat 生成 TTS 并回填 audio_file、audio_duration。"""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    beats = list(plan.beats)
    if not beats:
        return plan
    engine = tts or get_default_tts_engine()
    new_beats: list[ExecutionBeat] = []
    for i, beat in enumerate(beats):
        text = (beat.narration_text or "").strip()
        if not text:
            new_beats.append(beat.model_copy(update={"audio_file": None, "audio_duration": None}))
            continue
        filename = f"beat_{i:02d}{file_ext}"
        out_path = output_dir / filename
        try:
            engine.generate(text, out_path)
            duration = get_audio_duration(out_path, default_seconds=1.0)
            new_beats.append(
                beat.model_copy(update={"audio_file": filename, "audio_duration": duration})
            )
        except Exception:
            new_beats.append(beat.model_copy(update={"audio_file": None, "audio_duration": None}))
    return plan.model_copy(update={"beats": new_beats})


def concatenate_execution_plan_audio(
    plan: SceneExecutionPlan,
    output_dir: str | Path,
    *,
    merged_filename: str = MERGED_NARRATION_FILENAME,
) -> Path | None:
    """将 ExecutionPlan 各 beat 的音频按顺序拼接成单轨，供 FixedLayoutScene 使用。"""
    output_dir = Path(output_dir)
    paths: list[Path] = []
    for beat in (plan.beats or []):
        if not beat.audio_file:
            continue
        p = output_dir / beat.audio_file
        if p.exists() and p.stat().st_size > 0:
            paths.append(p.resolve())
    if not paths:
        return None
    out_path = output_dir / merged_filename
    list_path = output_dir / "_concat_list.txt"
    try:
        list_path.write_text(
            "\n".join(f"file '{p.as_posix()}'" for p in paths),
            encoding="utf-8",
        )
        r = subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-f", "concat",
                "-safe", "0",
                "-i", str(list_path),
                "-c", "copy",
                str(out_path),
            ],
            capture_output=True,
            text=True,
            timeout=60,
        )
        if r.returncode != 0 or not out_path.exists():
            return None
        return out_path
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return None
    finally:
        try:
            if list_path.exists():
                list_path.unlink(missing_ok=True)
        except OSError:
            pass


def write_execution_plan_to_json(plan: SceneExecutionPlan, path: str | Path) -> None:
    """将 SceneExecutionPlan 写入 JSON。"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(plan.model_dump(mode="json"), f, indent=2, ensure_ascii=False)


def run_manim_fixed_layout(
    plan_json_path: str | Path,
    *,
    project_root: str | Path | None = None,
    quality: str = "l",
    timeout_seconds: int = 120,
) -> tuple[bool, str]:
    """运行 Manim FixedLayoutScene，使用 EDU_MATH_EXECUTION_PLAN_JSON。返回 (success, stderr_or_empty)。"""
    plan_json_path = Path(plan_json_path).resolve()
    if not plan_json_path.exists():
        return False, f"Plan file not found: {plan_json_path}"
    root = Path(project_root).resolve() if project_root else Path(__file__).resolve().parents[2]
    scene_script = root / "manim_scenes.py"
    if not scene_script.exists():
        return False, f"manim_scenes.py not found: {scene_script}"
    env = os.environ.copy()
    env["EDU_MATH_EXECUTION_PLAN_JSON"] = str(plan_json_path)
    cmd = [
        sys.executable, "-m", "manim",
        "-q", quality,
        str(scene_script),
        "FixedLayoutScene",
    ]
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(root),
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            env=env,
        )
        if proc.returncode != 0:
            return False, proc.stderr or proc.stdout or "manim failed"
        return True, ""
    except subprocess.TimeoutExpired:
        return False, f"manim timed out after {timeout_seconds}s"
    except Exception as e:
        return False, str(e)


def run_three_stage_pipeline(
    problem: str,
    output_dir: str | Path,
    *,
    api_key: str | None = None,
    config_path: str | Path | None = None,
    run_manim: bool = True,
    manim_quality: str = "l",
    manim_timeout: int = 120,
    project_root: str | Path | None = None,
    tts: Any = None,
) -> tuple[StoryboardResult, SceneExecutionPlan | None, Path | None, Path | None]:
    """
    三阶段管道：Stage1 分镜规划 → Stage2 执行规划 → TTS → 写 JSON → (可选) Manim 渲染。
    返回 (StoryboardResult, SceneExecutionPlan 或 None, plan JSON Path 或 None, 视频 Path 或 None)。
    """
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    sb_result = run_storyboard_planning(
        problem,
        api_key=api_key,
        config_path=config_path,
    )
    if not sb_result.success or sb_result.plan is None:
        return sb_result, None, None, None
    plan = storyboard_to_execution_plan(sb_result.plan)
    plan = generate_audio_for_execution_plan(plan, output_dir, tts=tts, file_ext=".mp3")
    concatenate_execution_plan_audio(plan, output_dir)
    plan_path = output_dir / "scene_execution_plan.json"
    write_execution_plan_to_json(plan, plan_path)
    if not run_manim:
        return sb_result, plan, plan_path, None
    root = Path(project_root).resolve() if project_root else Path(__file__).resolve().parents[2]
    ok, err = run_manim_fixed_layout(
        plan_path,
        project_root=root,
        quality=manim_quality,
        timeout_seconds=manim_timeout,
    )
    if not ok:
        return sb_result, plan, plan_path, None
    video_path = get_rendered_video_path(root / "manim_scenes.py", "FixedLayoutScene")
    return sb_result, plan, plan_path, video_path

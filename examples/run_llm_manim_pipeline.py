"""
实验性管道示例：给定数学题 → [阶段一] LLM 分析题目（解题步骤+讲解步骤）→ [阶段二] LLM 写 Manim 渲染代码 → 保存 .py → 子进程渲染。

默认使用两阶段：先分析、再写代码，不混在一起。
  --single-stage：旧版单阶段（一道题一次 LLM 直接出代码）。
  --with-narration：带讲解（分析 → NarratedAnimationSpec → TTS 音频 → 音画同步视频）。

API Key：项目根 config.json（deepseek_api_key 或 openai_api_key）或环境变量 DEEPSEEK_API_KEY。
API 文档：https://api-docs.deepseek.com/

在项目根目录执行：
    python examples/run_llm_manim_pipeline.py "求 y = x^2 在 [0,1] 上的定积分"
    python examples/run_llm_manim_pipeline.py "题目" --no-render   # 只生成脚本不渲染
    python examples/run_llm_manim_pipeline.py "题目" --single-stage   # 单阶段（一次 LLM 出代码）
    python examples/run_llm_manim_pipeline.py "题目" --with-narration   # 带讲解（音画同步视频）
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from edu_math.experimental.llm_manim_pipeline import (
    run_pipeline_generate_and_render,
    run_pipeline_two_stage,
    run_pipeline_two_stage_then_add_narration,
)


def _print_analysis(analysis) -> None:
    """打印阶段一的分析结果（解题步骤、讲解步骤）。"""
    if analysis is None:
        return
    print("\n--- 阶段一 分析结果 ---")
    print("题目摘要:", (analysis.problem_summary or "")[:200])
    if analysis.solution_steps:
        print("解题步骤（含画图建议）:")
        for s in analysis.solution_steps:
            step = s.get("step", "")
            content = (s.get("content") or s.get("description") or "")[:100]
            visual = s.get("visual_hint") or s.get("画图建议") or ""
            print(f"  步骤 {step}: {content}...")
            if visual:
                print(f"    画图建议: {visual[:120]}...")
    if analysis.explanation_steps:
        print("讲解步骤（含画图建议）:")
        for e in analysis.explanation_steps:
            step = e.get("step", "")
            point = (e.get("teaching_point") or "")[:80]
            visual = e.get("visual_hint") or e.get("画图建议") or ""
            print(f"  讲解 {step}: {point}...")
            if visual:
                print(f"    画图建议: {visual[:120]}...")
    print("---\n")


def main() -> None:
    parser = argparse.ArgumentParser(description="数学题 → LLM 分析 → LLM 写 Manim 代码 → 渲染")
    parser.add_argument(
        "problem",
        nargs="?",
        default="求函数 y = x^2 在区间 [0, 1] 上的定积分，并写出解题步骤与讲解要点",
        help="数学题目描述",
    )
    parser.add_argument(
        "-o", "--output",
        default="examples/output/generated_manim.py",
        help="生成的 .py 保存路径",
    )
    parser.add_argument(
        "--no-render",
        action="store_true",
        help="仅生成代码，不执行 manim",
    )
    parser.add_argument(
        "--single-stage",
        action="store_true",
        help="单阶段：一次 LLM 直接根据题目生成代码（不先分析）",
    )
    parser.add_argument(
        "--with-narration",
        action="store_true",
        help="带讲解：分析 → NarratedAnimationSpec → TTS 音频 → 音画同步视频（不生成 .py 代码）",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=120,
        help="manim 子进程超时（秒）",
    )
    args = parser.parse_args()

    problem = args.problem
    config_file = ROOT / "config.json"
    if not config_file.exists():
        print("错误: 未找到配置文件", config_file)
        print("请复制 config.example.json 为 config.json，并填入你的 DeepSeek API Key。")
        print("获取 Key: https://platform.deepseek.com/api_keys")
        sys.exit(1)
    output_path = ROOT / args.output if not Path(args.output).is_absolute() else Path(args.output)
    print("题目:", problem[:100] + ("..." if len(problem) > 100 else ""))
    print("输出脚本:", output_path)

    if args.with_narration:
        print("模式: 原视频 + 配音（两阶段得到原视频 → TTS 讲解音轨 → ffmpeg 混流）")
        output_script_path = ROOT / "examples" / "output" / "generated_with_narration.py"
        out_video_path = ROOT / "examples" / "output" / "video_with_narration.mp4"
        print("阶段一：LLM 分析题目；阶段二：生成 Manim 代码并渲染原视频；随后生成 TTS 并混流...")
        analyze_result, video_src, video_with_narration, scene_name, err_msg = run_pipeline_two_stage_then_add_narration(
            problem,
            output_script_path=output_script_path,
            output_video_path=out_video_path,
            config_path=config_file,
            manim_timeout=args.timeout,
        )
        if analyze_result.analysis is not None:
            _print_analysis(analyze_result.analysis)
        if video_with_narration is None or not video_with_narration.exists():
            print("原视频或配音混流失败:", err_msg or "")
            sys.exit(1)
        print("原视频路径:", video_src)
        print("带配音视频路径:", video_with_narration)
    elif args.single_stage:
        print("模式: 单阶段（一次 LLM 生成代码）")
        print("调用 DeepSeek API 生成 Manim 代码...")
        gen, path, run_result, scene_name = run_pipeline_generate_and_render(
            problem,
            output_script_path=output_path,
            config_path=config_file,
            run_manim=not args.no_render,
            manim_timeout=args.timeout,
        )
        if not gen.success:
            print("生成失败:", gen.error)
            sys.exit(1)
        print("代码已保存:", path)
    else:
        print("模式: 两阶段（先分析题目，再根据分析写渲染代码）")
        print("阶段一：LLM 分析题目，给出解题步骤与讲解步骤...")
        analyze_result, gen, path, run_result, scene_name = run_pipeline_two_stage(
            problem,
            output_script_path=output_path,
            config_path=config_file,
            run_manim=not args.no_render,
            manim_timeout=args.timeout,
        )
        if analyze_result.analysis is not None:
            _print_analysis(analyze_result.analysis)
        if analyze_result.analysis is None:
            print("阶段一未返回可用的分析结果。", analyze_result.error or "")
            sys.exit(1)
        if not analyze_result.success and analyze_result.error:
            print("阶段一提示:", analyze_result.error)
        if not gen.success:
            print("阶段二失败:", gen.error)
            sys.exit(1)
        print("阶段二：已根据分析生成 Manim 代码。")
        print("代码已保存:", path)

    if not args.with_narration and run_result is not None:
        if run_result.success:
            print("Manim 渲染成功。视频名（问题浓缩+时间）:", scene_name)
            print("视频在 media/videos/ 或脚本所在目录下，文件名:", scene_name + ".mp4")
        else:
            print("Manim 渲染失败 (returncode=%s):" % run_result.returncode)
            print(run_result.stderr or run_result.stdout)
            sys.exit(1)


if __name__ == "__main__":
    main()

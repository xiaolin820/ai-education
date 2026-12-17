"""
实验性功能：数学题 → [阶段一] LLM 分析（解题+讲解）→ [阶段二] LLM 写 Manim 代码 → 保存 .py → 子进程渲染。

与主流程的「模板驱动、不生成任意代码」原则分离，仅供试验使用。
提供方可在固定路径放置 config.json 配置 deepseek_api_key（或 openai_api_key 兼容）。
API 文档：https://api-docs.deepseek.com/
"""

from .code_validation import (
    CodeValidationResult,
    validate_manim_code,
)
from .execution_planning import storyboard_to_execution_plan
from .llm_manim_pipeline import (
    DEEPSEEK_BASE_URL,
    DEEPSEEK_DEFAULT_MODEL,
    AnalysisResult,
    AnalyzeResult,
    get_openai_api_key,
    get_rendered_video_path,
    load_llm_config,
    run_manim_safe,
    run_pipeline_analyze_problem,
    run_pipeline_generate_and_render,
    run_pipeline_generate_manim_from_analysis,
    run_pipeline_generate_only,
    run_pipeline_two_stage,
)
from .storyboard_planning import run_storyboard_planning, StoryboardResult
from .three_stage_pipeline import run_three_stage_pipeline

__all__ = [
    "storyboard_to_execution_plan",
    "run_storyboard_planning",
    "StoryboardResult",
    "run_three_stage_pipeline",
    "CodeValidationResult",
    "validate_manim_code",
    "DEEPSEEK_BASE_URL",
    "DEEPSEEK_DEFAULT_MODEL",
    "AnalysisResult",
    "AnalyzeResult",
    "get_openai_api_key",
    "get_rendered_video_path",
    "load_llm_config",
    "run_manim_safe",
    "run_pipeline_analyze_problem",
    "run_pipeline_generate_only",
    "run_pipeline_generate_manim_from_analysis",
    "run_pipeline_generate_and_render",
    "run_pipeline_two_stage",
    "run_three_stage_pipeline",
]

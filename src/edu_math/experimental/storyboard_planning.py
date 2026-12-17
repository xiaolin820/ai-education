"""
三阶段架构 - 阶段一：教学与分镜规划（LLM 只做这一层）。

输入：数学题目（自然语言或 LaTeX）
输出：Storyboard Plan（JSON），禁止 Manim API / 坐标 / 时间控制。
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ..schemas import StoryboardBeat, StoryboardPlan

# 复用 LLM 管道中的 API 与配置
from .llm_manim_pipeline import (
    get_openai_api_key,
    load_llm_config,
    DEEPSEEK_BASE_URL,
    DEEPSEEK_DEFAULT_MODEL,
)


SYSTEM_PROMPT_STORYBOARD = """你是一位数学教学专家。你的任务是对给定的数学题目做**分镜规划**，输出结构化的 Storyboard Plan（JSON）。

【必须遵守】
1. **禁止**出现任何 Manim API、Python 代码、坐标数值、像素位置、run_time、wait 等。
2. 每个分镜（beat）只包含：教学意图、一句讲解、视觉意图（抽象描述「画什么」）、右侧步骤区要显示的内容。
3. 视觉意图用自然语言描述，例如：「画出直角坐标系」「画出函数曲线」「标出积分区间下的面积」「在曲线上从 a 到 b 移动的点」。
4. 分镜数量建议 3～6 个，覆盖：先出标题与题意 → 坐标轴/图形 → 关键步骤 → 结论。

【输出格式】严格按以下 JSON，不要用 markdown 代码块包裹：
{
  "problem_title": "题目标题，一句话",
  "beats": [
    {
      "beat_id": "beat_0",
      "teaching_goal": "这一镜头想让学生理解什么",
      "narration_text": "一句完整讲解（用于配音与字幕）",
      "visual_intent": "抽象描述本镜头画什么，不涉及任何 API",
      "step_update": "本镜头右侧解题步骤区要新增或高亮的一行/多行内容"
    }
  ]
}

只输出上述 JSON，不要前后加其他文字。"""


USER_PROMPT_STORYBOARD = """请对以下数学题目做分镜规划，输出 Storyboard Plan（JSON）。每个分镜包含 teaching_goal、narration_text、visual_intent、step_update。禁止出现 Manim、坐标、时间控制。

数学题目：
{problem}
"""


@dataclass
class StoryboardResult:
    """阶段一分镜规划结果。"""
    success: bool
    plan: StoryboardPlan | None = None
    error: str = ""


def _parse_storyboard_json(text: str) -> StoryboardPlan | None:
    """从 LLM 回复中解析 Storyboard Plan JSON。"""
    text = text.strip()
    m = re.search(r"```(?:json)?\s*\n?(.*?)```", text, re.DOTALL)
    if m:
        text = m.group(1).strip()
    try:
        data = json.loads(text)
        title = data.get("problem_title") or ""
        beats_raw = data.get("beats") or []
        beats: list[StoryboardBeat] = []
        for i, b in enumerate(beats_raw):
            if not isinstance(b, dict):
                continue
            beats.append(StoryboardBeat(
                beat_id=b.get("beat_id") or f"beat_{i}",
                teaching_goal=(b.get("teaching_goal") or "").strip() or "讲解",
                narration_text=(b.get("narration_text") or "").strip() or "下一步",
                visual_intent=(b.get("visual_intent") or "").strip() or "展示图形",
                step_update=(b.get("step_update") or "").strip() or "",
            ))
        if not beats:
            return None
        return StoryboardPlan(problem_title=title or "数学题", beats=beats)
    except Exception:
        return None


def run_storyboard_planning(
    problem: str,
    *,
    api_key: str | None = None,
    config_path: str | Path | None = None,
    model: str | None = None,
    base_url: str | None = None,
) -> StoryboardResult:
    """
    阶段一：LLM 只做分镜规划，输出 Storyboard Plan（JSON）。
    禁止 LLM 输出 Manim 代码、坐标、时间控制。
    """
    try:
        from openai import OpenAI
    except ImportError:
        return StoryboardResult(success=False, error="openai package not installed. pip install openai")
    key = api_key or get_openai_api_key(api_key=None, config_path=config_path)
    if not key:
        return StoryboardResult(
            success=False,
            error="API key not set. Set DEEPSEEK_API_KEY or add deepseek_api_key in config.json.",
        )
    cfg = load_llm_config(config_path) if config_path else {}
    resolved_base = base_url or cfg.get("base_url") or DEEPSEEK_BASE_URL
    resolved_model = model or cfg.get("model") or DEEPSEEK_DEFAULT_MODEL
    client = OpenAI(api_key=key, base_url=resolved_base)
    user_prompt = USER_PROMPT_STORYBOARD.format(problem=problem.strip())
    try:
        resp = client.chat.completions.create(
            model=resolved_model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT_STORYBOARD},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
        )
        content = (resp.choices[0].message.content or "").strip()
        plan = _parse_storyboard_json(content)
        if plan is None:
            return StoryboardResult(
                success=False,
                error="分镜规划 JSON 解析失败，请检查 LLM 输出格式。",
            )
        return StoryboardResult(success=True, plan=plan)
    except Exception as e:
        return StoryboardResult(success=False, error=str(e))

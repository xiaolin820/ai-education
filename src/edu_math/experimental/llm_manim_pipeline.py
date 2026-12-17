"""
实验性管道：自然语言数学问题 → [阶段一] LLM 分析题目与解题/讲解 → [阶段二] LLM 生成 Manim 脚本 → 保存 .py → 子进程安全渲染。

两阶段分离：先由 LLM 分析题目、给出解题步骤和讲解步骤（纯文本/JSON）；再交给另一个 LLM 根据该分析编写视频渲染代码。
DeepSeek API 与 OpenAI 兼容，使用 OpenAI SDK + base_url 调用。见 https://api-docs.deepseek.com/
"""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any, Literal

from ..schemas import AxesSpec, BeatAnimationDescriptor, BeatAnimationType, BeatSpec, NarratedAnimationSpec

from .code_validation import validate_manim_code

# ---------------------------------------------------------------------------
# DeepSeek API（兼容 OpenAI 格式）
# ---------------------------------------------------------------------------

DEEPSEEK_BASE_URL = "https://api.deepseek.com"
DEEPSEEK_DEFAULT_MODEL = "deepseek-chat"

# ---------------------------------------------------------------------------
# 固定 API Key 配置（提供给用户时由部署方配置一次）
# ---------------------------------------------------------------------------

# 默认从项目根目录或当前工作目录查找配置文件
CONFIG_FILENAMES = ("config.json", ".env.json", "edu_math_config.json")
ENV_FILENAME = ".env"


def _find_config_path() -> Path | None:
    """查找 JSON 配置文件：先当前目录，再上级目录。"""
    cwd = Path.cwd()
    for candidate in (cwd, cwd.parent, Path(__file__).resolve().parents[2]):
        for name in CONFIG_FILENAMES:
            p = candidate / name
            if p.exists():
                return p
    return None


def _find_env_path() -> Path | None:
    """查找 .env 文件。"""
    cwd = Path.cwd()
    for candidate in (cwd, cwd.parent, Path(__file__).resolve().parents[2]):
        p = candidate / ENV_FILENAME
        if p.exists():
            return p
    return None


def _read_key_from_env_file(path: Path) -> str | None:
    """从 .env 中读取 DEEPSEEK_API_KEY 或 OPENAI_API_KEY（简单解析，无额外依赖）。"""
    try:
        deepseek_key: str | None = None
        openai_key: str | None = None
        for line in path.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            if "=" in line:
                k, _, v = line.partition("=")
                k = k.strip().upper()
                val = v.strip().strip('"').strip("'") or None
                if k == "DEEPSEEK_API_KEY" and val:
                    deepseek_key = val
                elif k == "OPENAI_API_KEY" and val:
                    openai_key = val
        return deepseek_key or openai_key
    except Exception:
        pass
    return None


def get_openai_api_key(
    *,
    api_key: str | None = None,
    config_path: str | Path | None = None,
) -> str | None:
    """
    解析 LLM API Key（优先 DeepSeek），用于调用 DeepSeek/OpenAI 兼容接口。
    优先级：传入 api_key > 显式 config_path > 自动 config.json > .env > 环境变量。
    config.json 支持：deepseek_api_key、openai_api_key（兼容旧配置）。
    环境变量：DEEPSEEK_API_KEY、OPENAI_API_KEY。
    """
    if api_key and api_key.strip():
        return api_key.strip()
    # 显式指定配置文件路径（仅支持 JSON）
    if config_path:
        path = Path(config_path)
        if path.exists():
            suf = path.suffix.lower()
            if suf == ".json":
                try:
                    data = json.loads(path.read_text(encoding="utf-8"))
                    key = (
                        data.get("deepseek_api_key")
                        or data.get("DEEPSEEK_API_KEY")
                        or data.get("openai_api_key")
                        or data.get("OPENAI_API_KEY")
                    )
                    if key and isinstance(key, str):
                        return key.strip()
                except Exception:
                    pass
            elif path.name == ENV_FILENAME:
                return _read_key_from_env_file(path)
    # 自动查找 JSON 配置文件
    found = _find_config_path()
    if found:
        try:
            data = json.loads(found.read_text(encoding="utf-8"))
            key = (
                data.get("deepseek_api_key")
                or data.get("DEEPSEEK_API_KEY")
                or data.get("openai_api_key")
                or data.get("OPENAI_API_KEY")
            )
            if key and isinstance(key, str):
                return key.strip()
        except Exception:
            pass
    # 自动查找 .env
    env_path = _find_env_path()
    if env_path:
        key = _read_key_from_env_file(env_path)
        if key:
            return key
    return os.environ.get("DEEPSEEK_API_KEY") or os.environ.get("OPENAI_API_KEY") or None


def load_llm_config(config_path: str | Path | None) -> dict[str, Any]:
    """
    从 config.json 读取 LLM 配置。用于 DeepSeek API，见 https://api-docs.deepseek.com/
    返回含 api_key、base_url、model 的字典；缺失项为 None，调用方用默认值。
    """
    out: dict[str, Any] = {"api_key": None, "base_url": None, "model": None}
    if not config_path:
        return out
    path = Path(config_path)
    if not path.exists() or path.suffix.lower() != ".json":
        return out
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        out["api_key"] = (
            data.get("deepseek_api_key")
            or data.get("DEEPSEEK_API_KEY")
            or data.get("openai_api_key")
            or data.get("OPENAI_API_KEY")
        )
        if isinstance(out["api_key"], str):
            out["api_key"] = out["api_key"].strip() or None
        out["base_url"] = data.get("base_url") or data.get("BASE_URL")
        if isinstance(out["base_url"], str):
            out["base_url"] = out["base_url"].strip() or None
        out["model"] = data.get("model")
        if isinstance(out["model"], str):
            out["model"] = out["model"].strip() or None
    except Exception:
        pass
    return out


# ---------------------------------------------------------------------------
# 阶段一：题目分析（解题步骤 + 讲解步骤）
# ---------------------------------------------------------------------------

@dataclass
class AnalysisResult:
    """阶段一 LLM 输出：题目分析、解题步骤、讲解步骤。"""
    problem_summary: str
    solution_steps: list[dict[str, str]]  # 每项如 {"step": "1", "content": "..."}
    explanation_steps: list[dict[str, str]]  # 每项如 {"step": "1", "teaching_point": "...", "content": "..."}
    raw_text: str = ""  # 原始回复，解析失败时用作文本传给阶段二

    def to_text_for_manim(self) -> str:
        """格式化为阶段二 LLM 的输入：解题、讲解与画图建议的完整文本。"""
        lines = [
            "## 题目摘要",
            self.problem_summary,
            "",
            "## 解题步骤（含画图建议）",
        ]
        for s in self.solution_steps:
            step = s.get("step", "")
            content = s.get("content", s.get("description", ""))
            visual = s.get("visual_hint", s.get("画图建议", ""))
            lines.append(f"步骤 {step}: {content}")
            if visual:
                lines.append(f"  画图建议: {visual}")
        lines.extend(["", "## 讲解步骤（含画图建议）"])
        for e in self.explanation_steps:
            step = e.get("step", "")
            point = e.get("teaching_point", "")
            content = e.get("content", "")
            visual = e.get("visual_hint", e.get("画图建议", ""))
            lines.append(f"讲解 {step}: {point} — {content}")
            if visual:
                lines.append(f"  画图建议: {visual}")
        return "\n".join(lines).strip() or self.raw_text


SYSTEM_PROMPT_ANALYZE = """你是一位数学教学专家。你的任务是对给定的数学题目做分析，并输出结构化的解题步骤、讲解步骤，以及**每一步的画图建议**，便于后续做成带图示的视频讲解。

要求：
1. 先简要概括题目（题目摘要）。
2. 解题步骤：按顺序写出每一步的数学推导或计算，每步要清晰可执行；**每步必须附带 visual_hint（画图建议）**，说明这一步适合在视频里画什么图来配合讲解（例如：坐标轴与函数曲线、阴影面积、关键点标注、公式逐行出现、几何图形、数轴等）。
3. 讲解步骤：针对每一步写出教学要点和讲解话术；**每步也必须附带 visual_hint**，说明讲解时画面应如何配合（例如：先出公式再出文字、高亮某一部分、箭头指向、分步动画等）。

画图建议要**具体、可执行**，方便后续用 Manim 画出图示解释。例如："画出直角坐标系和 y=x^2 曲线，用阴影标出 [0,1] 区间下的面积"、"公式 ∫x²dx = x³/3 逐行出现，等号后高亮"、"在数轴上标出解 x=2 和 x=-2"、"用箭头指向关键项并配简短 Text 说明"。每步都应有画图建议，尽可能用图形辅助讲解。

请严格按照以下 JSON 格式输出（不要输出其他说明，不要用 markdown 代码块包裹）：
{
  "problem_summary": "一两句话概括题目",
  "solution_steps": [
    {"step": "1", "content": "第一步的具体内容", "visual_hint": "这一步建议画的图：例如坐标轴、曲线、阴影、标注等"},
    {"step": "2", "content": "第二步的具体内容", "visual_hint": "这一步建议画的图"}
  ],
  "explanation_steps": [
    {"step": "1", "teaching_point": "本步教学要点", "content": "讲解话术或板书内容", "visual_hint": "讲解时画面建议：例如公式逐行、高亮、箭头等"},
    {"step": "2", "teaching_point": "本步教学要点", "content": "讲解话术或板书内容", "visual_hint": "讲解时画面建议"}
  ]
}

solution_steps 与 explanation_steps 的步数应一一对应；每一步的 visual_hint 必填，用于指导视频渲染。只输出上述 JSON，不要前后加其他文字。"""

USER_PROMPT_ANALYZE_TEMPLATE = """请分析以下数学题目，给出解题步骤、讲解步骤，以及**每一步的画图建议**（visual_hint）。画图建议要尽可能具体，便于后续用 Manim 做成「以图为主」的讲解视频（坐标轴、曲线、阴影、标注、箭头、公式逐行等）。输出为规定的 JSON 格式。

数学题目：
{problem}
"""


@dataclass
class AnalyzeResult:
    """阶段一调用结果：成功时带 AnalysisResult，失败时带 error。"""
    success: bool
    analysis: AnalysisResult | None = None
    error: str = ""


def run_pipeline_analyze_problem(
    problem: str,
    *,
    api_key: str | None = None,
    config_path: str | Path | None = None,
    model: str | None = None,
    base_url: str | None = None,
) -> AnalyzeResult:
    """
    阶段一：LLM 分析数学题目，输出解题步骤和讲解步骤（纯 JSON）。
    不写代码、不渲染。返回 AnalyzeResult(success, analysis, error)。
    """
    try:
        from openai import OpenAI
    except ImportError:
        return AnalyzeResult(success=False, error="openai package not installed. pip install openai")
    key = api_key or get_openai_api_key(api_key=None, config_path=config_path)
    if not key:
        return AnalyzeResult(
            success=False,
            error="API key not set. Set DEEPSEEK_API_KEY or add deepseek_api_key in config.json.",
        )
    cfg = load_llm_config(config_path) if config_path else {}
    resolved_base = base_url or cfg.get("base_url") or DEEPSEEK_BASE_URL
    resolved_model = model or cfg.get("model") or DEEPSEEK_DEFAULT_MODEL
    client = OpenAI(api_key=key, base_url=resolved_base)
    user_prompt = USER_PROMPT_ANALYZE_TEMPLATE.format(problem=problem.strip())
    try:
        resp = client.chat.completions.create(
            model=resolved_model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT_ANALYZE},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
        )
        content = (resp.choices[0].message.content or "").strip()
        analysis = _parse_analysis_json(content)
        if analysis is None:
            return AnalyzeResult(
                success=False,
                analysis=AnalysisResult(
                    problem_summary=problem[:200],
                    solution_steps=[],
                    explanation_steps=[],
                    raw_text=content,
                ),
                error="阶段一返回内容无法解析为 JSON，已保留原文供阶段二使用。",
            )
        return AnalyzeResult(success=True, analysis=analysis)
    except Exception as e:
        return AnalyzeResult(success=False, error=str(e))


def _parse_analysis_json(text: str) -> AnalysisResult | None:
    """从阶段一 LLM 回复中解析 JSON，失败返回 None。"""
    text = text.strip()
    # 去掉可能的 markdown 代码块
    m = re.search(r"```(?:json)?\s*\n?(.*?)```", text, re.DOTALL)
    if m:
        text = m.group(1).strip()
    try:
        data = json.loads(text)
        summary = data.get("problem_summary") or ""
        sol = data.get("solution_steps") or []
        exp = data.get("explanation_steps") or []
        return AnalysisResult(
            problem_summary=summary,
            solution_steps=[x if isinstance(x, dict) else {"step": str(i), "content": str(x)} for i, x in enumerate(sol, 1)],
            explanation_steps=[x if isinstance(x, dict) else {"step": str(i), "teaching_point": "", "content": str(x)} for i, x in enumerate(exp, 1)],
            raw_text=text,
        )
    except Exception:
        return None


# ---------------------------------------------------------------------------
# AnalysisResult → NarratedAnimationSpec（用于「带讲解」的渲染管道）
# ---------------------------------------------------------------------------

def _infer_animation_type_from_visual_hint(hint: str) -> BeatAnimationType:
    """从画图建议推断 beat 动画类型。"""
    h = (hint or "").lower()
    if "坐标轴" in h or "轴" in h or "axes" in h:
        return "axes"
    if "曲线" in h or "函数" in h or "曲线" in h or "curve" in h or "图" in h:
        return "curve"
    if "面积" in h or "阴影" in h or "area" in h:
        return "area"
    if "动点" in h or "点" in h or "dot" in h or "移动" in h:
        return "moving_dot"
    return "formula_line"


def _parse_function_and_interval(analysis: AnalysisResult) -> tuple[str, float, float]:
    """从分析结果中解析函数表达式与积分/观察区间，用于 axes 与 beat 参数。"""
    text = (analysis.problem_summary or "") + " " + " ".join(
        (s.get("content") or "") for s in analysis.solution_steps
    )
    # 区间 [a,b] 或 [a, b]
    interval_match = re.search(r"\[?\s*([0-9.]+)\s*[,，]\s*([0-9.]+)\s*\]?", text)
    low, high = 0.0, 1.0
    if interval_match:
        try:
            low = float(interval_match.group(1))
            high = float(interval_match.group(2))
        except ValueError:
            pass
    # 函数 x^2, x**2, x²
    expr = "x**2"
    for pat in [r"x\s*\*\*\s*2", r"x\^2", r"x²", r"x\*\*2", r"y\s*=\s*x\^2", r"x\s*\^?\s*2"]:
        if re.search(pat, text, re.IGNORECASE):
            expr = "x**2"
            break
    if "x**3" in text or "x^3" in text or "x³" in text:
        expr = "x**3"
    return expr, min(low, high), max(low, high)


def analysis_result_to_narrated_spec(
    analysis: AnalysisResult,
    *,
    title: str | None = None,
) -> NarratedAnimationSpec:
    """
    从阶段一分析结果构建 NarratedAnimationSpec，用于带讲解的 Manim 渲染。
    每个 explanation_step 对应一个 beat；动画类型由 visual_hint 推断，区间与函数从分析中解析。
    """
    expr, low, high = _parse_function_and_interval(analysis)
    x_min = min(low, high) - 0.5
    x_max = max(low, high) + 0.5
    axes_config = AxesSpec(x_range=(x_min, x_max), y_range=(-0.2, max(1.0, (x_max - x_min) ** 2 * 0.5)))
    steps = analysis.explanation_steps or []
    if not steps:
        # 至少一个 beat，避免空时间轴
        steps = [{"step": "1", "teaching_point": analysis.problem_summary or "讲解", "content": "", "visual_hint": "坐标轴"}]
    beats: list[BeatSpec] = []
    for i, e in enumerate(steps):
        content = (e.get("content") or e.get("teaching_point") or "").strip()
        visual = (e.get("visual_hint") or e.get("画图建议") or "").strip()
        anim_type = _infer_animation_type_from_visual_hint(visual)
        params: dict[str, Any] = {}
        if anim_type in ("moving_dot", "area"):
            params = {"from": low, "to": high, "function": expr}
        elif anim_type == "curve":
            params = {"expression": expr, "color": "BLUE"}
        narration = content or (e.get("teaching_point") or "").strip() or "下一步"
        beats.append(
            BeatSpec(
                beat_id=f"beat_{i}",
                narration_text=narration,
                audio_file=None,
                animations=[BeatAnimationDescriptor(type=anim_type, params=params)],
            )
        )
    # 若第一个 beat 不是 axes，在开头插入一个 axes beat
    if beats and beats[0].animations and beats[0].animations[0].type != "axes":
        first_axes = next((b for b in beats if b.animations and b.animations[0].type == "axes"), None)
        if first_axes is None:
            beats.insert(
                0,
                BeatSpec(
                    beat_id="beat_axes",
                    narration_text="先画出坐标轴。",
                    audio_file=None,
                    animations=[BeatAnimationDescriptor(type="axes", params={})],
                ),
            )
    return NarratedAnimationSpec(
        scene_type="narrated_function_visualization",
        beats=beats,
        axes_config=axes_config,
        function_expression=expr,
        title=title or (analysis.problem_summary or "")[:80],
    )


# ---------------------------------------------------------------------------
# 提示词设计（阶段二：直接根据题目生成 Manim，或根据分析生成）
# ---------------------------------------------------------------------------

SYSTEM_PROMPT = """You are a Manim Community expert. Your task is to convert a math problem description into a complete, runnable Manim Community Edition Python script.

Rules:
1. Use only Manim Community API (from manim import *, or explicit imports like Scene, Axes, etc.).
2. Code must run with: manim -q l script.py (low quality, one scene).
3. Include exactly one Scene class that implements the requested visualization.
4. Add clear English comments for each animation step.
5. Output ONLY the Python code: no markdown fences, no explanation before or after. Start with the first line of code (e.g. "from manim import *" or "\\"\\"\\"docstring\\"\\"\\"").
6. Use Python 3.10+ syntax. Assume variable 'x' for functions when the problem says f(x).
7. For derivative highlighting: show the function graph and its derivative (or tangent/slope) with distinct colors or labels.
8. IMPORTANT: Do NOT use get_axis_labels(), Tex(), MathTex(), or any LaTeX rendering for axis or text labels. Many environments (e.g. Windows) do not have LaTeX installed. Use Text("x"), Text("y") for axis labels and place them with next_to() or similar. Use Axes without axis labels, or add simple Text labels manually.
9. **White background (视频白底):** Set self.camera.background_color = WHITE at the start of construct(), or config.background_color = WHITE at module level, so the video has a white background.
10. **No duplicate keyword arguments:** In each function call, pass each keyword at most once (e.g. only one color= per Text() or other call).
11. **Do NOT index Text with [] by character position:** Never use text_obj[6], text_obj[12], etc. to point arrows at "the 7th character". Text submobject count does not match string length (Unicode, subscripts), so this causes IndexError. Use the full Text for Arrow start/end, or create separate Text mobjects for each part you want to point at."""

USER_PROMPT_TEMPLATE = """Convert the following math problem into a single, runnable Manim Community Python script. Output only the code.

Math problem:
{problem}

Remember: one Scene class, detailed English comments, output code only (no markdown)."""


# 阶段二专用：根据「题目分析」（含画图建议）只写 Manim 可视化代码，尽可能用画图解释
SYSTEM_PROMPT_MANIM_FROM_ANALYSIS = """You are a Manim Community expert. You are given a math problem and its **already-computed** analysis: solution steps, explanation steps, and **visual_hint (画图建议)** for each step. Your task is to write ONLY a Manim script that **visualizes** these steps with as much **graphical explanation** as possible. Follow each step's visual_hint to draw axes, curves, shaded areas, labels, arrows. Do NOT solve the problem again; just render the given steps and their suggested visuals.

Rules:
1. Use only Manim Community API (from manim import *, or Scene, Axes, Text, etc.). Code must run with: manim -q l script.py. One Scene class.
2. **White background (视频白底):** Set white background. At the start of construct() add: self.camera.background_color = WHITE (or at module level after imports: config.background_color = WHITE). So the video has a white background, not black.
3. Do NOT use get_axis_labels(), Tex(), MathTex(), or LaTeX. Use Text() for all text and axis labels (e.g. Text("x"), Text("y")).

4. **讲解步骤和图一一对应 (step–figure alignment):** Use a strict loop: for step i in 1..N: (a) draw/update the **figure** for step i (from visual_hint), (b) show **only** the explanation text for step i (same step), (c) then FadeOut that text or clear it before step i+1. Do NOT show all figures first then all texts. Each step's text must appear **immediately after** that step's figure so the viewer sees "figure for step i" and "text for step i" together.

5. **文字不超出视频边缘 (keep text inside frame):** Default config.frame_width is about 14.2, frame height about 8. Always position text with .to_edge(DOWN), .to_edge(UP), .to_corner(DL), or .next_to(mobj, DOWN, buff=0.3). For any Text that might be long: use text.scale(0.6) or text.scale(0.5), or use Text(..., width=12) to wrap, or split into multiple lines with VGroup and arrange. Before adding text, you can use text.scale_to_fit_width(config.frame_width - 2) to ensure it stays inside. Never use large shift() (e.g. shift(15*RIGHT)) that pushes content off-screen.

6. **文字不重叠 (no overlapping text):** Use a **single fixed zone** for step explanation text (e.g. bottom of screen). Before showing the next step's text: call self.play(FadeOut(prev_explanation_text)) or self.remove(prev_explanation_text), then self.play(Create(new_explanation_text)). So at any time only one "step explanation" text block is visible. Do not add new Text without removing or FadeOut-ing the previous step's explanation.

7. **No duplicate keyword arguments:** In each function call, pass each keyword at most once (e.g. only one color= per Text() or other call). To highlight, use color=RED or color=GREEN once; do not write color=BLACK, ..., color=RED in the same call.

8. **Do NOT index Text with [] by character position:** Never use func_text[6], func_text[12], text_obj[i] etc. to point arrows at "the nth character". In Manim, Text submobject count does not match string length (Unicode, ², /, etc.), so this causes IndexError. Use the full Text for Arrow start/end (e.g. Arrow(..., end=func_text.get_center())), or create separate Text mobjects for each term and point arrows at those.

9. Output ONLY the Python code: no markdown fences, no explanation. Start with the first line of code."""

USER_PROMPT_MANIM_FROM_ANALYSIS_TEMPLATE = """Write a single, runnable Manim Community Python script that **visualizes** the following problem analysis with 画图解释. Follow each step's 画图建议 to draw figures; show explanation text for that step only, then clear it before the next step.

**Must satisfy:**
0. **视频白底 (white background):** In construct() start with self.camera.background_color = WHITE (or set config.background_color = WHITE at top of file).
1. **讲解与图一一对应:** For each step i: (1) draw the figure for step i, (2) show the explanation text for step i in a fixed zone (e.g. bottom), (3) FadeOut that text, (4) then step i+1. Never show text for step j when the figure on screen is for step i (i != j).
2. **文字不超出画面:** Position all Text with .to_edge(DOWN) or .to_corner(DL) or .next_to(..., DOWN). Use .scale(0.5) or .scale_to_fit_width(...) for long text so it never goes off the edge.
3. **文字不重叠:** Keep only one step explanation on screen at a time. Always self.play(FadeOut(prev_text)) before self.play(Create(next_text)) for step explanations.
4. **禁止对 Text 用下标索引:** 不要写 func_text[6]、func_text[12] 等，否则会 IndexError。用整段 Text 定位箭头，或为每一项单独建 Text 再指过去。

Original problem:
{problem}

---
Analysis (solution steps + explanation steps + 画图建议):
{analysis_text}
---

Remember: one Scene; strict step loop (figure i → text i → FadeOut text → next i); text in frame and non-overlapping; output code only (no markdown)."""


def build_user_prompt(problem: str) -> str:
    """根据数学问题描述构建用户提示。"""
    return USER_PROMPT_TEMPLATE.format(problem=problem.strip())


def build_user_prompt_from_analysis(problem: str, analysis: AnalysisResult) -> str:
    """阶段二：根据题目 + 分析结果构建用户提示。"""
    return USER_PROMPT_MANIM_FROM_ANALYSIS_TEMPLATE.format(
        problem=problem.strip(),
        analysis_text=analysis.to_text_for_manim(),
    )


# ---------------------------------------------------------------------------
# 调用 DeepSeek API（OpenAI 兼容），返回纯代码
# ---------------------------------------------------------------------------

@dataclass
class GenerateResult:
    """生成结果：代码与是否成功。"""
    code: str
    success: bool
    error: str = ""


def _extract_code_from_response(content: str) -> str:
    """从模型返回中提取纯 Python 代码（去掉 markdown 代码块等）。"""
    text = content.strip()
    # 在全文任意位置查找 ```python ... ``` 或 ``` ... ```，不要求整段仅为一块
    m = re.search(r"```(?:python)?\s*\n?(.*?)```", text, re.DOTALL | re.IGNORECASE)
    if m:
        code = m.group(1).strip()
    else:
        code = text
    # 兜底：若仍以 ``` 开头（如无闭合的代码块），去掉首行围栏
    if code.startswith("```"):
        first_newline = code.find("\n")
        if first_newline != -1:
            code = code[first_newline + 1 :].lstrip()
        else:
            code = ""
    return code


def _sanitize_duplicate_kwargs(code: str) -> str:
    """移除同一行中重复的关键字参数（如 color= 出现两次），保留最后一次，避免 SyntaxError: keyword argument repeated。"""
    # 匹配 ", color=IDENTIFIER" 或 ", color='...'" 或 ', color="..."'
    color_kw_re = re.compile(
        r",\s*color=(?:[A-Za-z_][A-Za-z0-9_]*|'[^']*'|\"[^\"]*\")"
    )
    lines = code.split("\n")
    out = []
    for line in lines:
        if line.count("color=") >= 2:
            line = color_kw_re.sub("", line, count=1)
        out.append(line)
    return "\n".join(out)


def run_pipeline_generate_only(
    problem: str,
    *,
    api_key: str | None = None,
    config_path: str | Path | None = None,
    model: str | None = None,
    base_url: str | None = None,
) -> GenerateResult:
    """
    仅生成：调用 DeepSeek API（OpenAI 兼容），将数学问题转为 Manim 代码字符串。
    不写文件、不执行。默认 base_url=https://api.deepseek.com，model=deepseek-chat。
    若传 config_path，可从 config.json 读取 base_url、model（可选）。
    API Key：config 中 deepseek_api_key 或 openai_api_key，或环境变量 DEEPSEEK_API_KEY。
    文档：https://api-docs.deepseek.com/
    """
    try:
        from openai import OpenAI
    except ImportError:
        return GenerateResult(
            code="",
            success=False,
            error="openai package not installed. pip install openai",
        )
    key = api_key or get_openai_api_key(api_key=None, config_path=config_path)
    if not key:
        config_hint = ""
        if config_path:
            p = Path(config_path)
            if not p.exists():
                config_hint = f" 配置文件不存在: {p}。请复制 config.example.json 为 config.json 并填入 deepseek_api_key。"
            else:
                config_hint = f" 请在 {p} 中填写 deepseek_api_key 或 openai_api_key，或设置环境变量 DEEPSEEK_API_KEY。"
        return GenerateResult(
            code="",
            success=False,
            error="API key not set." + config_hint if config_hint else " Set DEEPSEEK_API_KEY or add deepseek_api_key in config.json.",
        )
    cfg = load_llm_config(config_path) if config_path else {}
    resolved_base = base_url or cfg.get("base_url") or DEEPSEEK_BASE_URL
    resolved_model = model or cfg.get("model") or DEEPSEEK_DEFAULT_MODEL
    client = OpenAI(api_key=key, base_url=resolved_base)
    user_prompt = build_user_prompt(problem)
    try:
        resp = client.chat.completions.create(
            model=resolved_model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
        )
        content = resp.choices[0].message.content or ""
        code = _extract_code_from_response(content)
        code = _sanitize_duplicate_kwargs(code)
        return GenerateResult(code=code, success=bool(code.strip()))
    except Exception as e:
        return GenerateResult(code="", success=False, error=str(e))


def run_pipeline_generate_manim_from_analysis(
    problem: str,
    analysis: AnalysisResult,
    *,
    api_key: str | None = None,
    config_path: str | Path | None = None,
    model: str | None = None,
    base_url: str | None = None,
) -> GenerateResult:
    """
    阶段二：根据「题目 + 分析结果」（解题步骤、讲解步骤）只生成 Manim 可视化代码。
    不再次解题，只做渲染脚本。返回 GenerateResult(code, success, error)。
    """
    try:
        from openai import OpenAI
    except ImportError:
        return GenerateResult(code="", success=False, error="openai package not installed. pip install openai")
    key = api_key or get_openai_api_key(api_key=None, config_path=config_path)
    if not key:
        return GenerateResult(code="", success=False, error="API key not set.")
    cfg = load_llm_config(config_path) if config_path else {}
    resolved_base = base_url or cfg.get("base_url") or DEEPSEEK_BASE_URL
    resolved_model = model or cfg.get("model") or DEEPSEEK_DEFAULT_MODEL
    client = OpenAI(api_key=key, base_url=resolved_base)
    user_prompt = build_user_prompt_from_analysis(problem, analysis)
    try:
        resp = client.chat.completions.create(
            model=resolved_model,
            messages=[
                {"role": "system", "content": SYSTEM_PROMPT_MANIM_FROM_ANALYSIS},
                {"role": "user", "content": user_prompt},
            ],
            temperature=0.2,
        )
        content = resp.choices[0].message.content or ""
        code = _extract_code_from_response(content)
        code = _sanitize_duplicate_kwargs(code)
        return GenerateResult(code=code, success=bool(code.strip()))
    except Exception as e:
        return GenerateResult(code="", success=False, error=str(e))


# ---------------------------------------------------------------------------
# 视频名：问题浓缩版 + 时间（注入到生成的 Scene 类名）
# ---------------------------------------------------------------------------

def make_scene_name_from_problem(problem: str) -> str:
    """
    生成合法的 Python 类名（仅 ASCII）：问题浓缩版 + 时间。
    用于 Manim 输出视频文件名（与 Scene 类名一致），保证各系统兼容。
    例如：y_x2_20250129_143052
    """
    s = (problem or "").strip()[:50]
    s = re.sub(r"\s+", "_", s)
    # 只保留英文、数字、下划线，便于做文件名和类名
    s = re.sub(r"[^a-zA-Z0-9_]", "_", s)
    s = re.sub(r"_+", "_", s).strip("_")
    condensed = (s[:25] if s else "").strip("_") or "math"
    if condensed and condensed[0].isdigit():
        condensed = "M" + condensed
    time_str = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{condensed}_{time_str}"


def inject_scene_name(code: str, scene_name: str) -> str:
    """
    将生成脚本中的第一个 Scene 类名替换为 scene_name，
    使 Manim 输出视频文件名为 scene_name（问题浓缩+时间）。
    """
    # 匹配 class XXX(Scene) 或 class XXX( 换行 ... Scene ...
    match = re.search(r"class\s+(\w+)\s*\(\s*Scene\s*\)", code)
    if match:
        old_name = match.group(1)
        return code.replace(f"class {old_name}(Scene)", f"class {scene_name}(Scene)", 1)
    return code


# ---------------------------------------------------------------------------
# 将代码保存为 .py 文件
# ---------------------------------------------------------------------------

def save_generated_script(code: str, output_path: str | Path) -> Path:
    """
    将生成的代码保存为 .py 文件。
    output_path: 目标路径（如 generated_file.py 或 output/generated_file.py）。
    """
    path = Path(output_path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(code, encoding="utf-8")
    return path


# ---------------------------------------------------------------------------
# 安全子进程中运行 manim -q l generated_file.py
# ---------------------------------------------------------------------------

@dataclass
class RunManimResult:
    """manim 子进程执行结果。"""
    returncode: int
    stdout: str
    stderr: str
    success: bool


def run_manim_safe(
    script_path: str | Path,
    *,
    quality: str = "l",
    timeout_seconds: int = 120,
    cwd: str | Path | None = None,
    scene_name: str | None = None,
) -> RunManimResult:
    """
    在安全子进程中执行 manim -q <quality> <script_path> [scene_name]，渲染视频并捕获输出。
    scene_name：指定要渲染的 Scene 类名，输出视频文件名为该名（问题浓缩+时间时由调用方传入）。
    quality 为单字符：l(ow), m, h, p, k（新版 Manim 不再支持 ql）。
    不在主进程执行生成的代码，避免注入风险。
    """
    script_path = Path(script_path).resolve()
    if not script_path.exists():
        return RunManimResult(
            returncode=-1,
            stdout="",
            stderr=f"Script not found: {script_path}",
            success=False,
        )
    cwd = Path(cwd).resolve() if cwd else script_path.parent
    # 新版 Manim：-q 只接受单字符 l/m/h/p/k；若指定 scene_name 则只渲染该场景，输出视频名为 scene_name
    cmd = [
        sys.executable, "-m", "manim",
        "-q", quality,
        str(script_path),
    ]
    if scene_name:
        cmd.append(scene_name)
    try:
        proc = subprocess.run(
            cmd,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=timeout_seconds,
            env=os.environ.copy(),
        )
        return RunManimResult(
            returncode=proc.returncode,
            stdout=proc.stdout or "",
            stderr=proc.stderr or "",
            success=proc.returncode == 0,
        )
    except subprocess.TimeoutExpired:
        return RunManimResult(
            returncode=-1,
            stdout="",
            stderr=f"manim timed out after {timeout_seconds}s",
            success=False,
        )
    except Exception as e:
        return RunManimResult(
            returncode=-1,
            stdout="",
            stderr=str(e),
            success=False,
        )


def get_rendered_video_path(script_path: str | Path, scene_name: str | None = None) -> Path | None:
    """
    在 Manim 渲染脚本所在目录下查找生成的 .mp4 文件。
    Manim CE 默认输出到 media/videos/<script_stem>/<resolution>/<scene>.mp4。
    若提供 scene_name 则优先匹配含该名的文件；否则返回该脚本下找到的任意一个 .mp4。
    """
    base = Path(script_path).resolve().parent
    media = base / "media" / "videos"
    if not media.exists():
        return None
    stem = Path(script_path).stem
    script_media = media / stem
    if not script_media.exists():
        return None
    candidates = list(script_media.rglob("*.mp4"))
    if not candidates:
        return None
    if scene_name:
        for p in candidates:
            if scene_name in p.stem or p.stem == scene_name:
                return p
    return max(candidates, key=lambda p: p.stat().st_mtime)


# ---------------------------------------------------------------------------
# 原视频 + 配音：两阶段得到原视频后，用 TTS 生成讲解音轨并混流
# ---------------------------------------------------------------------------

def generate_narration_audio_from_analysis(
    analysis: AnalysisResult,
    output_dir: str | Path,
    *,
    tts: Any = None,
) -> Path | None:
    """
    从阶段一分析结果的 explanation_steps 生成讲解音频（每步 TTS 后拼接成一条音轨）。
    返回 output_dir 下的 narration_full.mp3 路径；失败返回 None。
    """
    from ..audio.beat_audio import (
        MERGED_NARRATION_FILENAME,
        concatenate_beat_audio,
        generate_beat_audio,
    )

    steps = analysis.explanation_steps or []
    if not steps:
        text = (analysis.problem_summary or "讲解").strip() or "下一步"
        steps = [{"step": "1", "content": text, "teaching_point": text}]
    beats = [
        BeatSpec(
            beat_id=f"step_{i}",
            narration_text=(e.get("content") or e.get("teaching_point") or "").strip() or "下一步",
            animations=[BeatAnimationDescriptor(type="formula_line", params={})],
        )
        for i, e in enumerate(steps)
    ]
    spec = NarratedAnimationSpec(
        scene_type="narrated_function_visualization",
        beats=beats,
        axes_config=AxesSpec(x_range=(0.0, 1.0), y_range=(0.0, 1.0)),
        function_expression="x",
        title=(analysis.problem_summary or "")[:80],
    )
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    spec_with_audio = generate_beat_audio(spec, output_dir, tts=tts, file_ext=".mp3")
    merged = concatenate_beat_audio(spec_with_audio, output_dir)
    if merged is not None:
        return merged
    return output_dir / MERGED_NARRATION_FILENAME if (output_dir / MERGED_NARRATION_FILENAME).exists() else None


def add_narration_to_video(
    video_path: str | Path,
    narration_audio_path: str | Path,
    output_path: str | Path,
) -> Path | None:
    """
    将讲解音轨混入原视频：ffmpeg -i video -i narration -c:v copy -map 0:v:0 -map 1:a:0 -shortest -c:a aac output。
    返回 output_path；失败返回 None。
    """
    video_path = Path(video_path).resolve()
    narration_audio_path = Path(narration_audio_path).resolve()
    output_path = Path(output_path).resolve()
    if not video_path.exists() or not narration_audio_path.exists():
        return None
    output_path.parent.mkdir(parents=True, exist_ok=True)
    try:
        r = subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i", str(video_path),
                "-i", str(narration_audio_path),
                "-c:v", "copy",
                "-map", "0:v:0",
                "-map", "1:a:0",
                "-shortest",
                "-c:a", "aac",
                str(output_path),
            ],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if r.returncode != 0 or not output_path.exists():
            return None
        return output_path
    except (FileNotFoundError, subprocess.TimeoutExpired, OSError):
        return None


def run_pipeline_two_stage_then_add_narration(
    problem: str,
    output_script_path: str | Path = "generated_manim.py",
    output_video_path: str | Path | None = None,
    *,
    api_key: str | None = None,
    config_path: str | Path | None = None,
    model: str | None = None,
    base_url: str | None = None,
    manim_quality: str = "l",
    manim_timeout: int = 120,
    tts: Any = None,
) -> tuple[AnalyzeResult, Path | None, Path | None, str, str | None]:
    """
    基于原视频加配音：先跑两阶段得到原 LLM 视频，再根据分析结果生成 TTS 讲解音轨并混流。
    返回 (AnalyzeResult, 原视频 Path 或 None, 带配音视频 Path 或 None, scene_name, 失败时错误信息或 None)。
    """
    scene_name = make_scene_name_from_problem(problem)
    analyze_result = run_pipeline_analyze_problem(
        problem,
        api_key=api_key,
        config_path=config_path,
        model=model,
        base_url=base_url,
    )
    if analyze_result.analysis is None:
        return analyze_result, None, None, scene_name, analyze_result.error or "阶段一未返回可用的分析结果"
    gen = run_pipeline_generate_manim_from_analysis(
        problem,
        analyze_result.analysis,
        api_key=api_key,
        config_path=config_path,
        model=model,
        base_url=base_url,
    )
    if not gen.success:
        return analyze_result, None, None, scene_name, gen.error or "阶段二生成代码失败"
    code = inject_scene_name(gen.code, scene_name)
    validation = validate_manim_code(code)
    if not validation.valid:
        return (
            analyze_result,
            None,
            None,
            scene_name,
            "校验未通过: " + validation.error_message(),
        )
    path = save_generated_script(code, output_script_path)
    run_result = run_manim_safe(
        path,
        quality=manim_quality,
        timeout_seconds=manim_timeout,
        cwd=path.parent,
        scene_name=scene_name,
    )
    if not run_result.success:
        return analyze_result, None, None, scene_name, run_result.stderr or "Manim 渲染失败"
    video_src = get_rendered_video_path(path, scene_name)
    if not video_src or not video_src.exists():
        return analyze_result, video_src, None, scene_name, "未找到渲染出的视频文件"
    out_dir = Path(output_script_path).resolve().parent
    narration_path = generate_narration_audio_from_analysis(
        analyze_result.analysis,
        out_dir,
        tts=tts,
    )
    if narration_path is None or not narration_path.exists():
        return analyze_result, video_src, None, scene_name, "讲解音频生成失败"
    out_video = output_video_path or (out_dir / f"{scene_name}_with_narration.mp4")
    out_video = Path(out_video).resolve()
    final = add_narration_to_video(video_src, narration_path, out_video)
    if final is None:
        return analyze_result, video_src, None, scene_name, "配音混流失败"
    return analyze_result, video_src, final, scene_name, None


# ---------------------------------------------------------------------------
# 两阶段管道：问题 → 阶段一分析 → 阶段二写 Manim 代码 → 保存 → 可选渲染
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# 带讲解管道：分析 → NarratedAnimationSpec → 生成音频 → 写 JSON → Manim 渲染
# ---------------------------------------------------------------------------

def run_manim_narrated(
    spec_path: str | Path,
    *,
    project_root: str | Path | None = None,
    quality: str = "l",
    timeout_seconds: int = 120,
) -> RunManimResult:
    """
    使用 NarratedAnimationSpec JSON 渲染带讲解视频。
    设置 EDU_MATH_NARRATED_SPEC_JSON 后执行 manim -q <quality> manim_scenes.py NarratedFunctionVisualizationScene。
    project_root：项目根目录（含 manim_scenes.py），默认为本包上级两级目录。
    """
    spec_path = Path(spec_path).resolve()
    if not spec_path.exists():
        return RunManimResult(
            returncode=-1,
            stdout="",
            stderr=f"Spec file not found: {spec_path}",
            success=False,
        )
    root = Path(project_root).resolve() if project_root else Path(__file__).resolve().parents[2]
    scene_script = root / "manim_scenes.py"
    if not scene_script.exists():
        return RunManimResult(
            returncode=-1,
            stdout="",
            stderr=f"manim_scenes.py not found: {scene_script}",
            success=False,
        )
    env = os.environ.copy()
    env["EDU_MATH_NARRATED_SPEC_JSON"] = str(spec_path)
    cmd = [
        sys.executable, "-m", "manim",
        "-q", quality,
        str(scene_script),
        "NarratedFunctionVisualizationScene",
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
        return RunManimResult(
            returncode=proc.returncode,
            stdout=proc.stdout or "",
            stderr=proc.stderr or "",
            success=proc.returncode == 0,
        )
    except subprocess.TimeoutExpired:
        return RunManimResult(
            returncode=-1,
            stdout="",
            stderr=f"manim timed out after {timeout_seconds}s",
            success=False,
        )
    except Exception as e:
        return RunManimResult(
            returncode=-1,
            stdout="",
            stderr=str(e),
            success=False,
        )


def run_pipeline_two_stage_with_narration(
    problem: str,
    output_dir: str | Path,
    *,
    api_key: str | None = None,
    config_path: str | Path | None = None,
    model: str | None = None,
    base_url: str | None = None,
    run_manim: bool = True,
    manim_quality: str = "l",
    manim_timeout: int = 120,
    project_root: str | Path | None = None,
    tts: Any = None,
) -> tuple[
    AnalyzeResult,
    NarratedAnimationSpec | None,
    Path | None,
    RunManimResult | None,
    Path | None,
]:
    """
    两阶段 + 讲解：阶段一分析 → analysis_result_to_narrated_spec → generate_beat_audio → 写 JSON；
    若 run_manim 为 True 则 run_manim_narrated 渲染带讲解视频。
    返回 (AnalyzeResult, NarratedAnimationSpec 或 None, spec JSON Path 或 None, RunManimResult 或 None, 视频 Path 或 None)。
    """
    from ..audio.beat_audio import concatenate_beat_audio, generate_beat_audio
    from ..pipeline import write_narrated_spec_to_json

    analyze_result = run_pipeline_analyze_problem(
        problem,
        api_key=api_key,
        config_path=config_path,
        model=model,
        base_url=base_url,
    )
    if analyze_result.analysis is None:
        return (
            analyze_result,
            None,
            None,
            None,
            None,
        )
    spec = analysis_result_to_narrated_spec(
        analyze_result.analysis,
        title=(analyze_result.analysis.problem_summary or "")[:80],
    )
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    spec_with_audio = generate_beat_audio(spec, output_dir, tts=tts, file_ext=".mp3")
    # 合并为单轨，Scene 只调用一次 add_sound，避免音轨杂乱
    concatenate_beat_audio(spec_with_audio, output_dir)
    spec_path = output_dir / "narrated_spec.json"
    write_narrated_spec_to_json(spec_with_audio, spec_path)
    if not run_manim:
        return analyze_result, spec_with_audio, spec_path, None, None
    root = Path(project_root).resolve() if project_root else Path(__file__).resolve().parents[2]
    run_result = run_manim_narrated(
        spec_path,
        project_root=root,
        quality=manim_quality,
        timeout_seconds=manim_timeout,
    )
    video_path = get_rendered_video_path(root / "manim_scenes.py", "NarratedFunctionVisualizationScene") if run_result.success else None
    return analyze_result, spec_with_audio, spec_path, run_result, video_path


def run_pipeline_two_stage(
    problem: str,
    output_script_path: str | Path = "generated_manim.py",
    *,
    api_key: str | None = None,
    config_path: str | Path | None = None,
    model: str | None = None,
    base_url: str | None = None,
    run_manim: bool = True,
    manim_quality: str = "l",
    manim_timeout: int = 120,
) -> tuple[AnalyzeResult, GenerateResult, Path | None, RunManimResult | None, str]:
    """
    两阶段管道：
    1. 阶段一：LLM 分析题目，输出解题步骤和讲解步骤（JSON）。
    2. 阶段二：LLM 根据分析结果只写 Manim 可视化代码（不再次解题）。
    3. 保存脚本（Scene 类名改为 问题浓缩+时间）；若 run_manim 为 True 则子进程渲染。

    返回 (AnalyzeResult, GenerateResult, 脚本 Path 或 None, RunManimResult 或 None, scene_name 视频名)。
    """
    scene_name = make_scene_name_from_problem(problem)
    analyze_result = run_pipeline_analyze_problem(
        problem,
        api_key=api_key,
        config_path=config_path,
        model=model,
        base_url=base_url,
    )
    if analyze_result.analysis is None:
        return (
            analyze_result,
            GenerateResult(code="", success=False, error=analyze_result.error or "阶段一未返回可用的分析结果"),
            None,
            None,
            scene_name,
        )
    gen = run_pipeline_generate_manim_from_analysis(
        problem,
        analyze_result.analysis,
        api_key=api_key,
        config_path=config_path,
        model=model,
        base_url=base_url,
    )
    if not gen.success:
        return analyze_result, gen, None, None, scene_name
    code = inject_scene_name(gen.code, scene_name)
    validation = validate_manim_code(code)
    if not validation.valid:
        return (
            analyze_result,
            GenerateResult(code=gen.code, success=False, error="校验未通过: " + validation.error_message()),
            None,
            None,
            scene_name,
        )
    path = save_generated_script(code, output_script_path)
    if not run_manim:
        return analyze_result, gen, path, None, scene_name
    run_result = run_manim_safe(
        path,
        quality=manim_quality,
        timeout_seconds=manim_timeout,
        cwd=path.parent,
        scene_name=scene_name,
    )
    return analyze_result, gen, path, run_result, scene_name


# ---------------------------------------------------------------------------
# 单阶段管道（兼容旧用法）：问题 → 一次 LLM 生成代码 → 保存 → 可选渲染
# ---------------------------------------------------------------------------

def run_pipeline_generate_and_render(
    problem: str,
    output_script_path: str | Path = "generated_manim.py",
    *,
    api_key: str | None = None,
    config_path: str | Path | None = None,
    model: str | None = None,
    base_url: str | None = None,
    run_manim: bool = True,
    manim_quality: str = "l",
    manim_timeout: int = 120,
) -> tuple[GenerateResult, Path | None, RunManimResult | None, str]:
    """
    完整实验管道：
    1. 用 DeepSeek API 将数学问题转为 Manim 代码（默认 deepseek-chat）
    2. 将代码保存为 output_script_path（Scene 类名改为 问题浓缩+时间）
    3. 若 run_manim 为 True，在子进程中执行 manim -q l <script> <scene_name> 并返回结果

    API Key：config.json 中 deepseek_api_key 或 openai_api_key，或环境变量 DEEPSEEK_API_KEY。
    返回 (生成结果, 保存后的脚本 Path 或 None, manim 运行结果或 None, scene_name 视频名)。
    """
    scene_name = make_scene_name_from_problem(problem)
    gen = run_pipeline_generate_only(
        problem,
        api_key=api_key,
        config_path=config_path,
        model=model,
        base_url=base_url,
    )
    if not gen.success:
        return gen, None, None, scene_name
    code = inject_scene_name(gen.code, scene_name)
    validation = validate_manim_code(code)
    if not validation.valid:
        return (
            GenerateResult(code=gen.code, success=False, error="校验未通过: " + validation.error_message()),
            None,
            None,
            scene_name,
        )
    path = save_generated_script(code, output_script_path)
    if not run_manim:
        return gen, path, None, scene_name
    run_result = run_manim_safe(
        path,
        quality=manim_quality,
        timeout_seconds=manim_timeout,
        cwd=path.parent,
        scene_name=scene_name,
    )
    return gen, path, run_result, scene_name

"""
JSON-serializable schemas for all data exchanged between layers.
Uses Pydantic for validation and serialization.
"""

from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, Field


# ---------------------------------------------------------------------------
# Solution Blueprint Layer
# ---------------------------------------------------------------------------

ProblemType = Literal["solve", "integrate", "derivative", "definite_integral"]


class SolutionStep(BaseModel):
    """A single step in a solution blueprint."""

    id: str = Field(..., description="Unique step identifier, e.g. step_1")
    operation: str = Field(..., description="e.g. integrate, derivative, evaluate_bounds, solve")
    input: str | None = Field(None, description="Input expression (LaTeX or plain)")
    output: str | None = Field(None, description="Output expression")
    expression: str | None = Field(None, description="Expression when operation uses it (e.g. evaluate_bounds)")
    lower: float | None = Field(None, description="Lower bound for definite integral")
    upper: float | None = Field(None, description="Upper bound for definite integral")


class SolutionBlueprint(BaseModel):
    """Structured output of the Solution Blueprint Layer."""

    problem_latex: str = Field(..., description="Original problem in LaTeX")
    problem_type: ProblemType = Field(..., description="Type of math operation")
    variables: list[str] = Field(default_factory=list, description="Variables used, e.g. ['x']")
    solution_steps: list[SolutionStep] = Field(default_factory=list)
    final_answer: str = Field(..., description="Final answer as string")

    def model_dump_json_serializable(self) -> dict[str, Any]:
        """Return a dict that is safe for json.dumps (no non-serializable types)."""
        return self.model_dump(mode="json")


# ---------------------------------------------------------------------------
# Animation Specification Layer (no Manim API, intent only)
# ---------------------------------------------------------------------------

SceneType = Literal[
    "formula_derivation",
    "function_visualization",
    "narrated_function_visualization",
]

# Beat 类型：与 Manim 动画一一对应，不包含 Manim 对象
BeatAnimationType = Literal["axes", "curve", "moving_dot", "area", "formula_line"]


# -------- Function visualization: axes and moving dots --------
#
# Example JSON for function_visualization (axes + moving dots):
#
#   {
#     "scene_type": "function_visualization",
#     "function_visualization": {
#       "axes": { "x_range": [-0.5, 1.5], "y_range": [-0.2, 1.2] },
#       "functions": [ { "expression": "x**2", "color": "BLUE" } ],
#       "moving_dots": [ { "function": "x**2", "from": 0, "to": 1 } ]
#     }
#   }


class AxesSpec(BaseModel):
    """
    Axis bounds for a 2D coordinate system (function visualization).
    All values JSON-serializable; no Manim API.
    """

    x_range: tuple[float, float] = Field(
        ...,
        description="(x_min, x_max) for the horizontal axis",
        examples=[(-0.5, 1.5), (0.0, 2.0)],
    )
    y_range: tuple[float, float] = Field(
        ...,
        description="(y_min, y_max) for the vertical axis",
        examples=[(-0.2, 1.2), (-1.0, 4.0)],
    )


class MovingDotSpec(BaseModel):
    """
    Spec for a dot that moves along a function curve from one x-value to another.
    Used in function_visualization scenes (e.g. definite integral from a to b).
    """

    function: str = Field(
        ...,
        description="Expression in x that the dot follows, e.g. 'x**2' or 'x^2'",
    )
    from_: float = Field(
        ...,
        alias="from",
        description="Start x-coordinate (e.g. lower bound of integral)",
    )
    to: float = Field(
        ...,
        description="End x-coordinate (e.g. upper bound of integral)",
    )

    model_config = {"populate_by_name": True}


class FunctionVisualizationSpec(BaseModel):
    """
    Animation specification for function visualization: axes and moving dots.
    Describes what to draw (axes, curves, dots) without any Manim API.
    All data is JSON-serializable.
    """

    axes: AxesSpec = Field(..., description="Coordinate system (x and y ranges)")
    functions: list["FunctionSpec"] = Field(
        default_factory=list,
        description="Functions to plot on the axes (expression + color)",
    )
    moving_dots: list[MovingDotSpec] = Field(
        default_factory=list,
        description="Dots that move along a function from one x to another",
    )


# -------- Shared / generic animation specs --------

class CoordinateSystemSpec(BaseModel):
    """Coordinate system description for axes (alias for AxesSpec semantics)."""

    x_range: tuple[float, float] = Field(..., description="(min, max) for x axis")
    y_range: tuple[float, float] = Field(..., description="(min, max) for y axis")


class FunctionSpec(BaseModel):
    """A function to plot on axes."""

    expression: str = Field(..., description="Expression in x, e.g. x**2 or x^2")
    color: str = Field("BLUE", description="Manim color name (e.g. BLUE, RED)")


class AnimatedObjectSpec(BaseModel):
    """Spec for an animated object (e.g. moving dot or area under curve)."""

    type: Literal["moving_dot", "area_under_curve"]
    function: str = Field(..., description="Expression the object follows")
    from_: float = Field(..., alias="from", description="Start value (e.g. lower bound)")
    to: float = Field(..., description="End value (e.g. upper bound)")

    model_config = {"populate_by_name": True}


class FormulaStepSpec(BaseModel):
    """A formula line in a derivation scene."""

    latex: str = Field(..., description="LaTeX string for the formula")
    label: str | None = Field(None, description="Optional step label")


# ---------------------------------------------------------------------------
# Narration (voiceover) for template + LLM pipelines
# ---------------------------------------------------------------------------


class NarrationSegment(BaseModel):
    """
    与动画步骤对齐的一段讲解：文本 + 可选生成的音频文件路径。
    音频由 audio 模块的 TTS 生成，不写在 Scene 里。
    """

    step_id: str = Field(..., description="与动画步骤对齐，如 step_0、axes、curve、area")
    text: str = Field(..., description="讲解文本（用于 TTS 或仅展示）")
    audio_file: str | None = Field(None, description="生成的 .wav/.mp3 路径，TTS 后填入")


class AnimationSpec(BaseModel):
    """
    Top-level animation intent: what to show, not how to render in Manim.
    For function_visualization, use either:
    - function_visualization (axes + functions + moving_dots), or
    - coordinate_system + functions + animated_objects (flat, legacy).
    """

    scene_type: SceneType = Field(..., description="Which template scene to use")
    function_visualization: FunctionVisualizationSpec | None = Field(
        None,
        description="When scene_type is function_visualization: axes and moving dots",
    )
    coordinate_system: CoordinateSystemSpec | None = Field(
        None, description="For function_visualization (flat form)"
    )
    functions: list[FunctionSpec] = Field(default_factory=list)
    animated_objects: list[AnimatedObjectSpec] = Field(default_factory=list)
    formula_steps: list[FormulaStepSpec] = Field(
        default_factory=list, description="For formula_derivation"
    )
    title: str | None = Field(None, description="Optional scene title")
    narration_segments: list[NarrationSegment] | None = Field(
        None,
        description="Optional voiceover per step; audio_file filled by narration_generator",
    )

    def model_dump_json_serializable(self) -> dict[str, Any]:
        return self.model_dump(mode="json", by_alias=True)


# ---------------------------------------------------------------------------
# Beat 对齐：方案一 音频驱动 Beat（Audio-Driven Beat）
# 一句讲解 = 一个 Beat = 一个时间片；时长唯一来自音频文件，禁止 run_time/duration 字段。
# ---------------------------------------------------------------------------


class BeatAnimationDescriptor(BaseModel):
    """单条抽象动画描述，供 compile_animations 编译为 Manim 动画。"""

    type: BeatAnimationType = Field(..., description="动画类型：axes/curve/moving_dot/area/formula_line")
    params: dict[str, Any] = Field(default_factory=dict, description="抽象参数，如 from/to、expression")


class BeatSpec(BaseModel):
    """
    单拍（音频驱动）：一句讲解 + 一个动画镜头。可 JSON 序列化，无 Manim 对象。
    - 禁止 run_time / duration / start_offset / wait_after；duration 由运行时从 audio_file 读取。
    - 一个 beat 内只允许一次 play，通过 play_beat() 统一执行。
    """

    beat_id: str = Field(..., description="唯一标识，如 beat_0、beat_1")
    narration_text: str = Field(..., description="单句讲解（用于 TTS 与字幕）")
    audio_file: str | None = Field(None, description="本拍音频路径 .wav/.mp3（相对 spec 目录），TTS 后填入")
    animations: list[BeatAnimationDescriptor] = Field(
        default_factory=list,
        description="抽象动画描述列表，本拍内编译为一次 play(*animations, run_time=音频时长)",
    )


class NarratedAnimationSpec(BaseModel):
    """
    整片时间轴：按顺序的 beat 列表 + 公共配置。
    Scene 严格按 beat 顺序执行：add_sound → play(run_time=audio_duration) → wait(wait_after)。
    """

    scene_type: Literal["narrated_function_visualization", "narrated_formula_derivation"] = Field(
        ..., description="场景类型"
    )
    beats: list[BeatSpec] = Field(..., description="按顺序的 beat，一个 Scene 一条时间轴")
    axes_config: AxesSpec | None = Field(None, description="函数可视化时的公共坐标轴")
    function_expression: str | None = Field(None, description="函数表达式，供 curve/moving_dot/area 使用")
    title: str | None = Field(None, description="可选标题")

    def model_dump_json_serializable(self) -> dict[str, Any]:
        return self.model_dump(mode="json", by_alias=True)


# ---------------------------------------------------------------------------
# 三阶段架构：分镜规划 → 执行规划 → Manim 渲染
# ---------------------------------------------------------------------------

# 阶段一：教学与分镜规划（LLM 只做这一层，禁止 Manim API / 坐标 / 时间控制）
class StoryboardBeat(BaseModel):
    """单个分镜：教学意图 + 讲解 + 视觉意图 + 右侧步骤更新。"""

    beat_id: str = Field(..., description="分镜唯一标识，如 beat_0、beat_1")
    teaching_goal: str = Field(..., description="这一镜头想让学生理解什么")
    narration_text: str = Field(..., description="一句完整讲解（用于 TTS 与字幕）")
    visual_intent: str = Field(..., description="抽象描述画什么，不涉及 Manim API")
    step_update: str = Field(..., description="本镜头右侧解题步骤区要新增或高亮的内容")


class StoryboardPlan(BaseModel):
    """阶段一输出：分镜规划（JSON），禁止出现 Manim / 坐标 / 时间。"""

    problem_title: str = Field(..., description="题目标题，用于顶部区域")
    beats: list[StoryboardBeat] = Field(..., description="按顺序的分镜列表")

    def model_dump_json_serializable(self) -> dict[str, Any]:
        return self.model_dump(mode="json", by_alias=True)


# 阶段二：镜头执行规划（抽象动作描述，不写 Manim 代码）
ExecutionZoneType = Literal["top", "left", "right", "bottom"]
ExecutionActionType = Literal["add", "update", "clear", "highlight"]


class ExecutionAction(BaseModel):
    """可执行动画指令：动作 + 目标区域 + 对象类型 + 参数（仍为抽象）。"""

    action: ExecutionActionType = Field(..., description="add / update / clear / highlight")
    target_zone: ExecutionZoneType = Field(..., description="top / left / right / bottom")
    object_type: str = Field(..., description="如 axes, curve, moving_dot, area, step_text, subtitle")
    params: dict[str, Any] = Field(default_factory=dict, description="抽象参数，如 expression, from, to, text")


class ExecutionBeat(BaseModel):
    """阶段二单个 beat：左/右/底动作 + 字幕内容 + 音频信息（TTS 后填入）。"""

    beat_id: str = Field(..., description="与 StoryboardBeat 对应")
    narration_text: str = Field(..., description="讲解文本，用于 TTS 与字幕")
    audio_file: str | None = Field(None, description="本拍音频文件名（相对 spec 目录），TTS 后填入")
    audio_duration: float | None = Field(None, description="音频时长（秒），TTS 后填入")
    left_actions: list[ExecutionAction] = Field(default_factory=list, description="左侧图形区动作")
    right_actions: list[ExecutionAction] = Field(default_factory=list, description="右侧步骤区动作")
    bottom_content: str = Field(..., description="本拍字幕内容（通常与 narration_text 一致）")
    inherit_previous: bool = Field(True, description="是否继承上一镜头的视觉状态（左/右区是否保留）")


class LayoutConfig(BaseModel):
    """固定布局配置：区域比例、字幕最大宽度等。"""

    subtitle_max_width_ratio: float = Field(0.8, description="字幕区域最大宽度占画面比例，如 0.8")
    left_width_ratio: float = Field(0.5, description="左侧图形区宽度占画面比例")
    right_width_ratio: float = Field(0.5, description="右侧步骤区宽度占画面比例")


class SceneExecutionPlan(BaseModel):
    """阶段二输出：场景执行计划（JSON），供 Manim 纯执行层读取。"""

    problem_title: str = Field(..., description="题目标题，用于顶部区域")
    beats: list[ExecutionBeat] = Field(..., description="按顺序的执行 beat")
    layout_config: LayoutConfig | None = Field(None, description="可选布局配置，默认使用内置值")
    # 函数可视化公共参数（从 visual_intent 解析得到）
    axes_config: AxesSpec | None = Field(None, description="坐标轴范围，用于 left 区 axes/curve/area")
    function_expression: str | None = Field(None, description="函数表达式，用于 curve/moving_dot/area")

    def model_dump_json_serializable(self) -> dict[str, Any]:
        return self.model_dump(mode="json", by_alias=True)


# Resolve forward refs for FunctionVisualizationSpec -> FunctionSpec
FunctionVisualizationSpec.model_rebuild()

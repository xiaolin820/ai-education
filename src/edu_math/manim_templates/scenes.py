"""
Fixed Manim Scene templates. Accept structured parameters only (AnimationSpec).
No eval, no exec, no dynamic code generation. Expression strings are converted
to callables via SymPy lambdify only.
"""

from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any

from sympy import Symbol, lambdify, sympify

from ..audio.audio_spec import STEP_AREA, STEP_AXES, STEP_CURVE, STEP_MOVING_DOT
from ..audio.beat_audio import MERGED_NARRATION_FILENAME
from ..audio.duration import get_audio_duration
from ..schemas import (
    AnimationSpec,
    AnimatedObjectSpec,
    AxesSpec,
    BeatSpec,
    ExecutionAction,
    ExecutionBeat,
    FunctionSpec,
    FunctionVisualizationSpec,
    MovingDotSpec,
    NarratedAnimationSpec,
    SceneExecutionPlan,
)

# Optional: manim is a heavy dependency; import only when rendering
try:
    from manim import *
except ImportError:
    pass


def _expression_to_callable(expression: str):
    """
    Convert a single-variable expression string to a numerical callable.
    Uses SymPy only (no eval/exec). Safe for template-driven use.
    """
    x = Symbol("x")
    expr = sympify(expression.replace("^", "**"))
    return lambdify([x], expr, modules=["math"])


def _get_color_constant(name: str):
    """Resolve Manim color by name from a fixed whitelist. No arbitrary code."""
    from manim import BLUE, RED, GREEN, WHITE, YELLOW
    colors = {"BLUE": BLUE, "RED": RED, "GREEN": GREEN, "WHITE": WHITE, "YELLOW": YELLOW}
    return colors.get(name.upper(), BLUE)


# ---------------------------------------------------------------------------
# Spec injection: scenes read from this (set by orchestrator or load from file)
# ---------------------------------------------------------------------------

_current_spec: AnimationSpec | None = None
_spec_path: Path | None = None

# Narrated spec (beat-driven): one Scene = one full timeline
_current_narrated_spec: NarratedAnimationSpec | None = None
_narrated_spec_path: Path | None = None

# 三阶段：Scene Execution Plan（固定布局驱动）
_current_execution_plan: SceneExecutionPlan | None = None
_execution_plan_path: Path | None = None


def set_animation_spec(spec: AnimationSpec | dict[str, Any]) -> None:
    """Set the animation spec for the next scene run (orchestrator use)."""
    global _current_spec
    _current_spec = spec if isinstance(spec, AnimationSpec) else AnimationSpec.model_validate(spec)


def load_animation_spec_from_json(path: str | Path) -> None:
    """Load animation spec from a JSON file (orchestrator use)."""
    global _current_spec, _spec_path
    _spec_path = Path(path)
    with open(_spec_path, encoding="utf-8") as f:
        _current_spec = AnimationSpec.model_validate(json.load(f))


def get_spec_directory() -> Path | None:
    """Return the directory of the current spec file (for resolving narration audio paths)."""
    global _spec_path
    if _spec_path is not None:
        return _spec_path.parent.resolve()
    spec_path = os.environ.get("EDU_MATH_SPEC_JSON")
    if spec_path and Path(spec_path).exists():
        return Path(spec_path).resolve().parent
    return None


def get_animation_spec() -> AnimationSpec | None:
    """Return the current animation spec (from set_animation_spec or file)."""
    global _current_spec, _spec_path
    if _current_spec is not None:
        return _current_spec
    if _spec_path is not None and _spec_path.exists():
        with open(_spec_path, encoding="utf-8") as f:
            _current_spec = AnimationSpec.model_validate(json.load(f))
        return _current_spec
    # When run by manim CLI: try env var or default path so user can "画图" without in-process spec
    spec_path = os.environ.get("EDU_MATH_SPEC_JSON")
    if spec_path and Path(spec_path).exists():
        _spec_path = Path(spec_path).resolve()
        with open(spec_path, encoding="utf-8") as f:
            _current_spec = AnimationSpec.model_validate(json.load(f))
        return _current_spec
    default_path = Path("animation_spec.json")
    if default_path.exists():
        _spec_path = default_path.resolve()
        with open(default_path, encoding="utf-8") as f:
            _current_spec = AnimationSpec.model_validate(json.load(f))
        return _current_spec
    return None


def set_narrated_spec(spec: NarratedAnimationSpec | dict[str, Any]) -> None:
    """Set the narrated (beat) spec for the next scene run (orchestrator use)."""
    global _current_narrated_spec
    _current_narrated_spec = (
        spec if isinstance(spec, NarratedAnimationSpec) else NarratedAnimationSpec.model_validate(spec)
    )


def load_narrated_spec_from_json(path: str | Path) -> None:
    """Load narrated animation spec from a JSON file (orchestrator use)."""
    global _current_narrated_spec, _narrated_spec_path
    _narrated_spec_path = Path(path)
    with open(_narrated_spec_path, encoding="utf-8") as f:
        _current_narrated_spec = NarratedAnimationSpec.model_validate(json.load(f))


def get_narrated_spec() -> NarratedAnimationSpec | None:
    """Return the current narrated spec (from set_narrated_spec or EDU_MATH_NARRATED_SPEC_JSON)."""
    global _current_narrated_spec, _narrated_spec_path
    if _current_narrated_spec is not None:
        return _current_narrated_spec
    path_str = os.environ.get("EDU_MATH_NARRATED_SPEC_JSON")
    if path_str and Path(path_str).exists():
        _narrated_spec_path = Path(path_str).resolve()
        with open(_narrated_spec_path, encoding="utf-8") as f:
            _current_narrated_spec = NarratedAnimationSpec.model_validate(json.load(f))
        return _current_narrated_spec
    if _narrated_spec_path is not None and _narrated_spec_path.exists():
        with open(_narrated_spec_path, encoding="utf-8") as f:
            _current_narrated_spec = NarratedAnimationSpec.model_validate(json.load(f))
        return _current_narrated_spec
    default_path = Path("narrated_animation_spec.json")
    if default_path.exists():
        _narrated_spec_path = default_path.resolve()
        with open(default_path, encoding="utf-8") as f:
            _current_narrated_spec = NarratedAnimationSpec.model_validate(json.load(f))
        return _current_narrated_spec
    return None


def get_narrated_spec_directory() -> Path | None:
    """Return the directory of the current narrated spec file (for resolving beat audio paths)."""
    global _narrated_spec_path
    if _narrated_spec_path is not None:
        return _narrated_spec_path.parent.resolve()
    path_str = os.environ.get("EDU_MATH_NARRATED_SPEC_JSON")
    if path_str and Path(path_str).exists():
        return Path(path_str).resolve().parent
    default_path = Path("narrated_animation_spec.json")
    if default_path.exists():
        return default_path.resolve().parent
    return None


def set_execution_plan(plan: SceneExecutionPlan | dict[str, Any]) -> None:
    """Set the execution plan for the next FixedLayoutScene run."""
    global _current_execution_plan
    _current_execution_plan = (
        plan if isinstance(plan, SceneExecutionPlan) else SceneExecutionPlan.model_validate(plan)
    )


def load_execution_plan_from_json(path: str | Path) -> None:
    """Load scene execution plan from a JSON file."""
    global _current_execution_plan, _execution_plan_path
    _execution_plan_path = Path(path)
    with open(_execution_plan_path, encoding="utf-8") as f:
        _current_execution_plan = SceneExecutionPlan.model_validate(json.load(f))


def get_execution_plan() -> SceneExecutionPlan | None:
    """Return the current execution plan (from set/load or EDU_MATH_EXECUTION_PLAN_JSON)."""
    global _current_execution_plan, _execution_plan_path
    if _current_execution_plan is not None:
        return _current_execution_plan
    path_str = os.environ.get("EDU_MATH_EXECUTION_PLAN_JSON")
    if path_str and Path(path_str).exists():
        _execution_plan_path = Path(path_str).resolve()
        with open(_execution_plan_path, encoding="utf-8") as f:
            _current_execution_plan = SceneExecutionPlan.model_validate(json.load(f))
        return _current_execution_plan
    if _execution_plan_path is not None and _execution_plan_path.exists():
        with open(_execution_plan_path, encoding="utf-8") as f:
            _current_execution_plan = SceneExecutionPlan.model_validate(json.load(f))
        return _current_execution_plan
    default_path = Path("scene_execution_plan.json")
    if default_path.exists():
        _execution_plan_path = default_path.resolve()
        with open(default_path, encoding="utf-8") as f:
            _current_execution_plan = SceneExecutionPlan.model_validate(json.load(f))
        return _current_execution_plan
    return None


def get_execution_plan_directory() -> Path | None:
    """Return the directory of the current execution plan file (for audio paths)."""
    global _execution_plan_path
    if _execution_plan_path is not None:
        return _execution_plan_path.parent.resolve()
    path_str = os.environ.get("EDU_MATH_EXECUTION_PLAN_JSON")
    if path_str and Path(path_str).exists():
        return Path(path_str).resolve().parent
    if Path("scene_execution_plan.json").exists():
        return Path("scene_execution_plan.json").resolve().parent
    return None


def _resolve_function_visualization(spec: AnimationSpec) -> tuple[
    tuple[float, float], tuple[float, float], list[FunctionSpec], list[MovingDotSpec], list[AnimatedObjectSpec]
] | None:
    """
    Resolve axes, functions, moving dots (and flat-form area objects) from AnimationSpec.
    Prefers function_visualization; falls back to coordinate_system + functions + animated_objects.
    Returns (x_range, y_range, functions, moving_dots, area_objects) or None if no axes data.
    """
    fv: FunctionVisualizationSpec | None = spec.function_visualization
    if fv is not None and fv.axes is not None:
        ax = fv.axes
        x_range = (ax.x_range[0], ax.x_range[1])
        y_range = (ax.y_range[0], ax.y_range[1])
        funcs = list(fv.functions) if fv.functions else []
        moving = list(fv.moving_dots) if fv.moving_dots else []
        areas: list[AnimatedObjectSpec] = []
        return (x_range, y_range, funcs, moving, areas)
    coord = spec.coordinate_system
    if coord is None:
        return None
    x_range = (coord.x_range[0], coord.x_range[1])
    y_range = (coord.y_range[0], coord.y_range[1])
    funcs = list(spec.functions) if spec.functions else []
    moving = []
    areas = []
    for obj in spec.animated_objects or []:
        if obj.type == "moving_dot":
            moving.append(MovingDotSpec(function=obj.function, from_=obj.from_, to=obj.to))
        elif obj.type == "area_under_curve":
            areas.append(obj)
    return (x_range, y_range, funcs, moving, areas)


# ---------------------------------------------------------------------------
# FormulaDerivationScene: fixed template, structured params only
# ---------------------------------------------------------------------------

class FormulaDerivationScene(Scene):
    """
    Renders formula derivation steps from AnimationSpec.
    Accepts structured data only (formula_steps, optional title).
    """

    def construct(self) -> None:
        spec = get_animation_spec()
        if spec is None:
            self.add(Text("No animation spec provided.", font_size=36))
            return
        formula_steps = spec.formula_steps or []
        title_str = spec.title
        group = VGroup()
        if title_str:
            title = Text(title_str[:80], font_size=28)
            title.to_edge(UP)
            group.add(title)
        y_offset = 2.5 if title_str else 3.0
        for i, step in enumerate(formula_steps):
            try:
                tex = MathTex(step.latex)
            except Exception:
                tex = Text(step.latex[:60], font_size=24)
            tex.move_to([0, y_offset - i * 0.7, 0])
            group.add(tex)
            self.play(Write(tex), run_time=0.8)
        self.wait(1)


# ---------------------------------------------------------------------------
# FunctionVisualizationScene: consumes AnimationSpec (axes + functions + moving dots)
# ---------------------------------------------------------------------------

class FunctionVisualizationScene(Scene):
    """
    Consumes the animation specification for function_visualization: draws axes,
    plots functions, and animates moving dots (and optionally area under curve in flat form).
    When spec has narration_segments with audio_file, plays each clip at the matching step
    (axes → curve → moving_dot → area) via add_sound; audio is generated by audio module, not here.
    """

    def construct(self) -> None:
        spec = get_animation_spec()
        if spec is None:
            self.add(Text("No animation spec provided.", font_size=36))
            return
        resolved = _resolve_function_visualization(spec)
        if resolved is None:
            self.add(Text("Animation spec has no axes/function_visualization data.", font_size=36))
            return
        x_range, y_range, functions_specs, moving_dots_specs, area_objects = resolved
        x_min, x_max = x_range[0], x_range[1]
        y_min, y_max = y_range[0], y_range[1]
        x_step = (x_max - x_min) / 100
        spec_dir = get_spec_directory()
        narration_by_step = {}
        if spec.narration_segments and spec_dir:
            for seg in spec.narration_segments:
                if seg.audio_file and seg.step_id:
                    narration_by_step[seg.step_id] = seg
        current_time = 0.0

        # Step: axes
        seg_axes = narration_by_step.get(STEP_AXES)
        if spec_dir and seg_axes and seg_axes.audio_file:
            path = spec_dir / seg_axes.audio_file
            if path.exists():
                self.add_sound(str(path), time_offset=current_time)
        axes = Axes(
            x_range=[x_min, x_max, max((x_max - x_min) / 5, 0.5)],
            y_range=[y_min, y_max, max((y_max - y_min) / 5, 0.5)],
            x_length=10,
            y_length=6,
            tips=False,
        )
        self.play(Create(axes), run_time=1)
        current_time += 1

        # Step: curve(s)
        seg_curve = narration_by_step.get(STEP_CURVE)
        if spec_dir and seg_curve and seg_curve.audio_file:
            path = spec_dir / seg_curve.audio_file
            if path.exists():
                self.add_sound(str(path), time_offset=current_time)
        graphs: list[Any] = []
        for func_spec in functions_specs:
            try:
                f = _expression_to_callable(func_spec.expression)
                graph = axes.plot(
                    f,
                    x_range=[x_min, x_max, x_step],
                    use_smoothing=True,
                    color=_get_color_constant(func_spec.color),
                )
                graphs.append(graph)
                self.play(Create(graph), run_time=1)
                current_time += 1
            except Exception:
                pass
        first_graph = graphs[0] if graphs else None

        # Step: moving_dot (one narration before first dot)
        seg_md = narration_by_step.get(STEP_MOVING_DOT)
        if seg_md and seg_md.audio_file and spec_dir:
            path = spec_dir / seg_md.audio_file
            if path.exists():
                self.add_sound(str(path), time_offset=current_time)
        for md in moving_dots_specs:
            try:
                f = _expression_to_callable(md.function)
                self._animate_moving_dot(axes, f, md.from_, md.to)
                current_time += 2 + 1
            except Exception:
                continue

        # Step: area (one narration before first area)
        seg_area = narration_by_step.get(STEP_AREA)
        if area_objects and seg_area and seg_area.audio_file and spec_dir:
            path = spec_dir / seg_area.audio_file
            if path.exists():
                self.add_sound(str(path), time_offset=current_time)
        for obj in area_objects:
            if obj.type != "area_under_curve" or first_graph is None:
                continue
            try:
                self._animate_area(axes, first_graph, obj.from_, obj.to)
                current_time += 1
            except Exception:
                pass
        self.wait(1)

    def _animate_moving_dot(
        self,
        axes: "Axes",
        func_callable: Any,
        from_x: float,
        to_x: float,
    ) -> None:
        dot = Dot(radius=0.1, color=RED)
        dot.move_to(axes.c2p(from_x, func_callable(from_x)))
        self.play(FadeIn(dot))
        self.play(
            dot.animate.move_to(axes.c2p(to_x, func_callable(to_x))),
            run_time=2,
        )

    def _animate_area(
        self,
        axes: "Axes",
        graph: "VMobject",
        from_x: float,
        to_x: float,
    ) -> None:
        try:
            area = axes.get_area(graph, x_range=(from_x, to_x), color=BLUE_E, opacity=0.4)
            self.play(FadeIn(area), run_time=1)
        except Exception:
            pass


# ---------------------------------------------------------------------------
# 音频驱动 Beat：唯一执行入口 play_beat，禁止直接 self.play
# ---------------------------------------------------------------------------

class _PlayNotAllowedError(RuntimeError):
    """Scene 禁止直接调用 play；必须通过 play_beat 执行。"""


def _compile_animations_narrated(beat: BeatSpec, scene: "NarratedFunctionVisualizationScene") -> list:
    """
    将 beat.animations 编译为 Manim 动画列表，供单次 play(*anims, run_time=音频时长) 使用。
    会按需创建并挂到 scene 上的 axes/graph，不在此处 add/play。
    """
    from manim import Create, FadeIn

    anims: list = []
    axes_config = getattr(scene, "_axes_config", None)
    func_expr_str = getattr(scene, "_function_expression", None)
    axes_obj = getattr(scene, "_axes_obj", None)
    graph_obj = getattr(scene, "_graph_obj", None)
    f_callable = getattr(scene, "_f_callable", None)
    if axes_config is None or func_expr_str is None or f_callable is None:
        return anims
    x_min, x_max = axes_config.x_range[0], axes_config.x_range[1]
    y_min, y_max = axes_config.y_range[0], axes_config.y_range[1]
    x_step = (x_max - x_min) / 100
    for desc in beat.animations:
        atype = desc.type
        params = desc.params or {}
        if atype == "axes" and axes_obj is not None:
            anims.append(Create(axes_obj))
            continue
        if atype == "curve" and axes_obj is not None and graph_obj is not None:
            anims.append(Create(graph_obj))
            continue
        if atype == "moving_dot" and axes_obj is not None and f_callable is not None:
            from_x = float(params.get("from", 0))
            to_x = float(params.get("to", 1))
            dot = Dot(radius=0.1, color=RED)
            dot.move_to(axes_obj.c2p(from_x, f_callable(from_x)))
            scene.add(dot)
            anims.append(
                dot.animate.move_to(axes_obj.c2p(to_x, f_callable(to_x)))
            )
            continue
        if atype == "area" and axes_obj is not None and graph_obj is not None:
            from_x = float(params.get("from", 0))
            to_x = float(params.get("to", 1))
            area = axes_obj.get_area(graph_obj, x_range=(from_x, to_x), color=BLUE_E, opacity=0.4)
            anims.append(FadeIn(area))
            continue
    return anims


class AudioDrivenBeatScene(Scene):
    """
    音频驱动 Beat 基类：run_time 唯一来自音频时长，一个 beat 内只允许一次 play。
    Scene 禁止直接调用 self.play，必须通过 play_beat(self, beat) 执行。
    """

    _play_allowed: bool = False

    def _compile_animations(self, beat: BeatSpec) -> list:
        """子类实现：将 beat.animations 编译为 Manim 动画列表。一个 beat 只返回一次 play 所需的动画。"""
        raise NotImplementedError("子类必须实现 _compile_animations(beat)")

    def play(self, *args, **kwargs) -> None:
        if not self._play_allowed:
            raise _PlayNotAllowedError(
                "Manim Scene 禁止直接调用 play；必须通过 play_beat(beat) 执行。"
            )
        super().play(*args, **kwargs)

    def wait(self, duration: float = 1, stop_condition: Any = None) -> None:
        """允许 wait，用于非 beat 的短暂停顿（如占位）。"""
        super().wait(duration, stop_condition)

    def play_beat(self, beat: BeatSpec) -> None:
        """
        唯一允许的 beat 执行函数：1) 从音频文件取时长 2) 字幕与音频同生命周期 3) 一次 play。
        - 若存在 audio_file，run_time 必须来自该文件，禁止估算或常量。
        - 一个 beat 内只触发一次 play。
        """
        spec_dir = get_narrated_spec_directory()
        audio_path: Any = None
        if beat.audio_file and spec_dir:
            audio_path = spec_dir / beat.audio_file
            if not audio_path.exists():
                raise FileNotFoundError(
                    f"BeatSpec.audio_file 存在时 run_time 必须来自音频；找不到文件: {audio_path}"
                )
        if audio_path is not None:
            audio_duration = get_audio_duration(audio_path, default_seconds=1.0)
        else:
            audio_duration = 1.0
        try:
            fw = float(self.camera.frame_width) if hasattr(self.camera, "frame_width") else 14.2
        except Exception:
            fw = 14.2
        subtitle_max_width = fw * 0.8
        subtitle = Text(beat.narration_text or "", font_size=28, color=BLACK)
        subtitle.to_edge(DOWN, buff=0.35)
        subtitle.set_max_width(subtitle_max_width)
        self.add(subtitle)
        if audio_path is not None:
            self.add_sound(str(audio_path))
        anims = self._compile_animations(beat)
        if not anims:
            self.wait(audio_duration)
        else:
            self._play_allowed = True
            self.play(
                *anims,
                run_time=audio_duration,
                rate_func=linear,
            )
            self._play_allowed = False
        self.remove(subtitle)


# ---------------------------------------------------------------------------
# NarratedFunctionVisualizationScene: 音频驱动 Beat，仅通过 play_beat 执行
# ---------------------------------------------------------------------------

class NarratedFunctionVisualizationScene(AudioDrivenBeatScene):
    """
    按 BeatSpec 顺序仅通过 play_beat(beat) 执行：每个 beat 内一次 play，run_time=音频时长。
    字幕与音频同生命周期，禁止直接 self.play。
    """

    def _compile_animations(self, beat: BeatSpec) -> list:
        return _compile_animations_narrated(beat, self)

    def construct(self) -> None:
        spec = get_narrated_spec()
        if spec is None:
            self.add(Text("No narrated spec provided.", font_size=36))
            return
        beats = spec.beats or []
        if not beats:
            self.add(Text("No beats in narrated spec.", font_size=36))
            return
        axes_config = spec.axes_config
        func_expr_str = spec.function_expression
        if axes_config is None or not func_expr_str:
            self.add(Text("Narrated spec missing axes_config or function_expression.", font_size=36))
            return
        try:
            f_callable = _expression_to_callable(func_expr_str)
        except Exception:
            self.add(Text("Invalid function expression.", font_size=36))
            return
        x_min, x_max = axes_config.x_range[0], axes_config.x_range[1]
        y_min, y_max = axes_config.y_range[0], axes_config.y_range[1]
        x_step = (x_max - x_min) / 100
        self._axes_config = axes_config
        self._function_expression = func_expr_str
        self._f_callable = f_callable
        axes_obj = Axes(
            x_range=[x_min, x_max, max((x_max - x_min) / 5, 0.5)],
            y_range=[y_min, y_max, max((y_max - y_min) / 5, 0.5)],
            x_length=10,
            y_length=6,
            tips=False,
        )
        graph_obj = axes_obj.plot(
            f_callable,
            x_range=[x_min, x_max, x_step],
            use_smoothing=True,
            color=_get_color_constant("BLUE"),
        )
        self._axes_obj = axes_obj
        self._graph_obj = graph_obj
        for beat in beats:
            self.play_beat(beat)


# ---------------------------------------------------------------------------
# 三阶段架构：FixedLayoutScene（固定版式，纯执行层）
# ---------------------------------------------------------------------------

class FixedLayoutScene(Scene):
    """
    固定版式：Top 标题 / Left 图形 / Right 步骤 / Bottom 字幕。
    只读取 Scene Execution Plan，按 beat 执行；不参与内容规划，不生成讲解文本。
    """

    def construct(self) -> None:
        self.camera.background_color = WHITE
        plan = get_execution_plan()
        if plan is None:
            self.add(Text("No execution plan provided.", font_size=36))
            return
        beats = plan.beats or []
        if not beats:
            self.add(Text("No beats in execution plan.", font_size=36))
            return
        spec_dir = get_execution_plan_directory()
        layout = plan.layout_config
        sub_ratio = layout.subtitle_max_width_ratio if layout else 0.8
        try:
            fw = float(self.camera.frame_width) if hasattr(self.camera, "frame_width") else 14.2
            fh = float(self.camera.frame_height) if hasattr(self.camera, "frame_height") else 8.0
        except Exception:
            fw, fh = 14.2, 8.0
        subtitle_max_width = fw * sub_ratio

        # 1. 初始化固定占位区域（不画内容，只留位置）
        title_mob = Text(plan.problem_title or "", font_size=32, color=BLACK)
        title_mob.to_edge(UP, buff=0.3)
        self.add(title_mob)
        left_group = Group()
        left_group.move_to(LEFT * (fw * 0.25))
        self.add(left_group)
        right_group = Group()
        right_group.move_to(RIGHT * (fw * 0.25))
        self.add(right_group)
        subtitle_mob = Text("", font_size=28, color=BLACK)
        subtitle_mob.to_edge(DOWN, buff=0.35)
        subtitle_mob.set_max_width(subtitle_max_width)
        self.add(subtitle_mob)

        axes_config = plan.axes_config
        func_expr_str = plan.function_expression or "x**2"
        try:
            f_callable = _expression_to_callable(func_expr_str)
        except Exception:
            f_callable = lambda x: x * x
        x_min, x_max = (-0.5, 1.5)
        y_min, y_max = (-0.2, 1.2)
        if axes_config:
            x_min, x_max = axes_config.x_range[0], axes_config.x_range[1]
            y_min, y_max = axes_config.y_range[0], axes_config.y_range[1]
        x_step = (x_max - x_min) / 100

        # 单轨音频（优先）
        merged_audio = spec_dir / MERGED_NARRATION_FILENAME if spec_dir else None
        use_merged = merged_audio is not None and merged_audio.exists() and merged_audio.stat().st_size > 0
        if use_merged:
            try:
                self.add_sound(str(merged_audio), time_offset=0.0)
            except Exception:
                use_merged = False
        current_time = 0.0

        axes_obj = None
        graph_obj = None
        current_right_text = None
        for beat in beats:
            if not use_merged and spec_dir and beat.audio_file:
                path = spec_dir / beat.audio_file
                if path.exists() and path.stat().st_size > 0:
                    try:
                        self.add_sound(str(path), time_offset=current_time)
                    except Exception:
                        pass
            run_time = beat.audio_duration or 1.0

            # 左侧图形区：按 left_actions 执行
            for act in beat.left_actions:
                if act.target_zone != "left":
                    continue
                try:
                    if act.object_type == "axes":
                        axes_obj = Axes(
                            x_range=[x_min, x_max, max((x_max - x_min) / 5, 0.5)],
                            y_range=[y_min, y_max, max((y_max - y_min) / 5, 0.5)],
                            x_length=5,
                            y_length=3.5,
                            tips=False,
                        )
                        axes_obj.move_to(left_group.get_center())
                        self.play(Create(axes_obj), run_time=run_time * 0.4)
                        left_group.add(axes_obj)
                    elif act.object_type == "curve" and axes_obj is not None:
                        graph_obj = axes_obj.plot(
                            f_callable,
                            x_range=[x_min, x_max, x_step],
                            use_smoothing=True,
                            color=_get_color_constant("BLUE"),
                        )
                        self.play(Create(graph_obj), run_time=run_time * 0.4)
                        left_group.add(graph_obj)
                    elif act.object_type == "moving_dot" and axes_obj is not None:
                        from_x = float(act.params.get("from", 0))
                        to_x = float(act.params.get("to", 1))
                        dot = Dot(radius=0.08, color=RED)
                        dot.move_to(axes_obj.c2p(from_x, f_callable(from_x)))
                        left_group.add(dot)
                        self.play(
                            dot.animate.move_to(axes_obj.c2p(to_x, f_callable(to_x))),
                            run_time=run_time,
                        )
                    elif act.object_type == "area" and axes_obj is not None and graph_obj is not None:
                        from_x = float(act.params.get("from", 0))
                        to_x = float(act.params.get("to", 1))
                        area = axes_obj.get_area(graph_obj, x_range=(from_x, to_x), color=BLUE_E, opacity=0.4)
                        self.play(FadeIn(area), run_time=run_time * 0.5)
                        left_group.add(area)
                except Exception:
                    self.wait(run_time * 0.3)

            # 右侧步骤区：每 beat 只显示当前步骤（先移除上一步骤再添加）
            if current_right_text is not None:
                self.remove(current_right_text)
                current_right_text = None
            for act in beat.right_actions:
                if act.target_zone != "right":
                    continue
                try:
                    text = act.params.get("text", "")
                    if text:
                        step_text = Text(text, font_size=24, color=BLACK)
                        step_text.set_max_width(fw * 0.4)
                        step_text.move_to(RIGHT * (fw * 0.25))
                        self.add(step_text)
                        current_right_text = step_text
                        self.play(FadeIn(step_text), run_time=run_time * 0.3)
                except Exception:
                    pass

            # 底部字幕：更新内容
            try:
                self.remove(subtitle_mob)
                subtitle_mob = Text(beat.bottom_content or "", font_size=28, color=BLACK)
                subtitle_mob.to_edge(DOWN, buff=0.35)
                subtitle_mob.set_max_width(subtitle_max_width)
                self.add(subtitle_mob)
                self.play(FadeIn(subtitle_mob), run_time=run_time * 0.2)
            except Exception:
                pass

            self.wait(run_time)
            current_time += run_time

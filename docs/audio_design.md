# 讲解音频（旁白）设计方案

## 一、目标与约束

- **目标**：视频中同步播放讲解音频，解释解题步骤或动画含义；模板管道与 LLM 管道共用，优先模板管道。
- **约束**：不修改数学求解/验证/动画生成逻辑；音频生成与数学正确性解耦；音频与动画步骤对齐；TTS 可替换。

## 二、数据模型

- **NarrationSegment**（已在 `schemas.py`）：`step_id`（与动画步骤对齐）、`text`（讲解文本）、`audio_file`（TTS 生成的 .wav/.mp3 路径，可选）。
- **AnimationSpec** 扩展：`narration_segments: list[NarrationSegment] | None`。按顺序与动画步骤一一对应；`step_id` 用于模板内匹配（如 `axes`、`curve`、`moving_dot`、`area`）。

## 三、模块划分

| 模块 | 职责 |
|------|------|
| **audio/audio_spec.py** | 复用/重导出 NarrationSegment；可选扩展（如默认 step_id 常量）。 |
| **audio/tts_engine.py** | 抽象接口 `TTSEngine.generate(text, output_path)`；实现：Edge TTS（优先）或 pyttsx3。 |
| **audio/narration_generator.py** | 输入：带 `text` 的 NarrationSegment 列表 + 输出目录 + TTSEngine。对每段调用 TTS，写入文件，回填 `audio_file`。 |

## 四、模板管道接入

1. **生成讲解文本**：在 `blueprint_to_animation_spec` 中，对定积分等题型按步骤生成 `narration_segments`（仅 `step_id` + `text`），与公式/动画步骤顺序一致。
2. **生成音频**：管道层（或示例脚本）调用 `narration_generator.generate_for_spec(spec, output_dir, tts)`，在 `output_dir` 下生成 `narration_0.wav`、`narration_1.wav` 等，并写回 `spec.narration_segments[].audio_file`（相对路径，便于与 spec 同目录部署）。
3. **Manim 播放**：模板 Scene 内按固定步骤顺序执行（如 axes → curve → moving_dot → area）。每步前根据 `step_id` 在 `spec.narration_segments` 中查找；若存在且 `audio_file` 非空，将路径解析为相对 spec 文件所在目录的绝对路径，调用 `self.add_sound(path, time_offset=current_time)`，再执行该步动画并累加 `current_time`。不写死 TTS，只读入已生成的文件。

## 五、LLM 管道接入（次要）

- 阶段一已输出「讲解步骤」文本；可映射为 `NarrationSegment(text=..., step_id=step_i)`。
- 调用同一 `narration_generator` 生成音频；阶段二生成的 Manim 代码中，由后处理或提示插入「在对应步骤调用 add_sound(音频路径)」的逻辑（MVP 可仅完成模板管道）。

## 六、产物与路径

- **产物**：每段讲解一个 .wav（或 .mp3）；模板管道最终仍为单视频文件，Manim 在渲染时混音。
- **路径**：音频文件与 spec JSON 同目录（或 spec 同目录下 `narration/` 子目录）；spec 中 `audio_file` 存相对路径（如 `narration_0.wav`），Scene 内用 `Path(EDU_MATH_SPEC_JSON).parent / segment.audio_file` 解析。

## 七、非目标

- Manim 不生成讲解文本；TTS 不写在 Scene 里；不做复杂时间轴编辑。

---

## 八、MVP 完成项

- **schemas**：`NarrationSegment`、`AnimationSpec.narration_segments`。
- **audio/audio_spec.py**：step_id 常量（STEP_AXES、STEP_CURVE、STEP_MOVING_DOT、STEP_AREA）。
- **audio/tts_engine.py**：`TTSEngine` 抽象，`EdgeTTSEngine`（需 `pip install edge-tts`）、`NoOpTTSEngine`，`get_default_tts_engine()`。
- **audio/narration_generator.py**：`generate_narration_audio(spec, output_dir, tts)`，按 narration_segments 生成音频并回填 audio_file。
- **animation_spec**：定积分题型在 `blueprint_to_animation_spec` 中填充 4 段讲解文本（axes/curve/moving_dot/area）。
- **manim_templates/scenes.py**：`FunctionVisualizationScene` 按 step_id 在对应步骤前调用 `add_sound(audio_path, time_offset=current_time)`；`get_spec_directory()` 解析 spec 所在目录。
- **最小示例**：`python examples/render_with_narration.py`（定积分 + TTS → 带旁白视频；未装 edge-tts 时用 NoOp，视频无声音）。
- **测试**：`tests/test_audio.py`（audio_spec 常量、NoOpTTSEngine、generate_narration_audio）。

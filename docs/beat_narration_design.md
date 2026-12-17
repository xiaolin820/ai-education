# 音画逐字对齐（Beat 卡点）设计方案

## 整体架构

```
Blueprint / AnimationSpec (讲什么 + 画什么)
        ↓ animation_spec_to_narrated_spec()
NarratedAnimationSpec (beats 列表)
        ↓ generate_beat_audio()  [TTS 按 beat 生成音频，回填 audio_file / audio_duration]
JSON 文件 (narrated_spec.json + beat_00.mp3, beat_01.mp3, ...)
        ↓ EDU_MATH_NARRATED_SPEC_JSON
NarratedFunctionVisualizationScene (什么时候播 + 怎么播)
        ↓ 严格按 beat 顺序：add_sound → play(run_time=audio_duration) → wait
MP4 输出（音画严格同步）
```

- **Blueprint/Spec 层**：只生成「讲什么 + 画什么」（BeatSpec 的 narration_text、animation_type、animation_params）。
- **Scene 层**：只负责「什么时候播 + 怎么播」（add_sound、play run_time、wait），不生成讲解、不调用 TTS。

## 一、目标

- 每一句讲解对应一个明确的动画镜头（Animation beat）
- 音频播放与动画严格同步
- 动画节奏由「讲解文本」驱动

## 二、数据模型（已实现）

### BeatSpec（单拍）

- `beat_id`: 唯一标识（如 beat_0、beat_1）
- `narration_text`: 单句讲解（用于 TTS）
- `audio_file`: 本拍音频路径（相对 spec 目录），TTS 后填入
- `audio_duration`: 音频时长（秒），用于 `run_time`；TTS 或读文件后填入
- `animation_type`: 动画类型（axes / curve / moving_dot / area / formula_line）
- `animation_params`: 动画参数（如 from、to、expression），JSON 可序列化
- `run_time`: 本拍动画时长；null 时用 `audio_duration` 或默认
- `start_offset`: 本拍动画相对音频的起始偏移（秒），可选
- `wait_after`: 本拍结束后额外等待（秒）

### NarratedAnimationSpec（整片时间轴）

- `scene_type`: "narrated_function_visualization" | "narrated_formula_derivation"
- `beats`: 按顺序的 BeatSpec 列表
- `axes_config`: 函数可视化时的公共坐标轴（AxesSpec）
- `function_expression`: 函数表达式，供 curve / moving_dot / area 使用
- `title`: 可选标题

所有字段可 JSON 序列化，不包含 Manim 对象。

## 三、音频生成

1. 按 beat 拆分：每个 beat 一句 `narration_text`
2. 每个 beat 生成独立音频文件（如 `beat_00.mp3`）
3. 逻辑在 `audio/beat_audio.py`：`generate_beat_audio(spec, output_dir, tts)`，回填 `audio_file`、`audio_duration`
4. 时长读取：`audio/duration.py` 的 `get_audio_duration(path)`（支持 .mp3/.wav）

## 四、Manim Scene 行为

1. 加载 NarratedAnimationSpec（env `EDU_MATH_NARRATED_SPEC_JSON` 或默认 `narrated_animation_spec.json`）
2. 对每个 beat 严格顺序执行：
   - `self.add_sound(beat.audio_file, time_offset=current_time)`
   - `run_time = beat.run_time or beat.audio_duration or 1.0`
   - 根据 `beat.animation_type` 执行一组动画，`self.play(..., run_time=run_time)`
   - `current_time += run_time`
   - `self.wait(beat.wait_after)`
3. Scene 内不生成讲解文本、不调用 TTS
4. 一个 Scene 即一条完整讲解时间轴

## 五、模板管道接入

- 从 SolutionBlueprint（如 definite_integral）派生 NarratedAnimationSpec：每个 solution_step 或固定步骤（axes → curve → moving_dot → area）对应一句讲解，生成 BeatSpec 列表
- Blueprint/Spec 层只负责「讲什么 + 画什么」；Scene 层只负责「什么时候播 + 怎么播」

## 六、LLM 管道接入（后续）

- 阶段一 LLM 输出：解题步骤、逐句讲解文本、每句对应的画面意图
- 转为 BeatSpec 列表后，Manim 只消费 BeatSpec，不再推断节奏

## 七、非目标

- 不做字幕自动识别
- 不做复杂多轨音频
- 不让 Manim 推断节奏

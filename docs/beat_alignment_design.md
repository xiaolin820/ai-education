# 音画逐字对齐（Beat 对齐）架构设计

## 一、核心思想

- **以「讲解句子」为最小时间单位（beat）**：一个 beat = 一句 narration + 一组 Manim 动画。
- **节奏由讲解驱动**：先有讲解文本与对应画面意图，再生成音频与动画；Scene 严格按 beat 顺序执行。
- **时间控制全部在 Manim**：`add_sound(time_offset)`、`play(run_time=audio_duration)`、`wait(wait_after)`。

## 二、数据模型（JSON 可序列化）

### BeatSpec（单拍）

| 字段 | 类型 | 说明 |
|------|------|------|
| beat_id | str | 唯一标识，如 beat_0、beat_1 |
| narration_text | str | 单句讲解（用于 TTS） |
| audio_file | str \| null | 本拍音频路径（相对 spec 目录），TTS 后填入 |
| audio_duration | float \| null | 音频时长（秒），用于 run_time；TTS 或读文件后填入 |
| animation_type | str | 动画类型：axes / curve / moving_dot / area / formula_line |
| animation_params | object | 动画参数（如 from/to、expression），无 Manim 对象 |
| run_time | float \| null | 本拍动画时长；null 时用 audio_duration 或默认值 |
| wait_after | float | 本拍结束后额外等待（秒），默认 0 |

- 不包含任何 Manim 对象实例，仅意图与参数。
- 可由模板管道（从 Blueprint/AnimationSpec 派生）或 LLM 管道（从阶段一讲解步骤 + 画面意图）生成。

### NarratedAnimationSpec（整片时间轴）

| 字段 | 类型 | 说明 |
|------|------|------|
| scene_type | "narrated_function_visualization" \| "narrated_formula_derivation" | 场景类型 |
| beats | BeatSpec[] | 按顺序的 beat 列表，一个 Scene 一条时间轴 |
| axes_config | AxesSpec \| null | 函数可视化时的公共坐标轴（x_range, y_range） |
| function_expression | str \| null | 函数表达式（如 x**2），供 curve / moving_dot / area 使用 |
| title | str \| null | 可选标题 |

- 模板管道：从 SolutionBlueprint 按 solution_step 或按「步骤+画图建议」生成 beats。
- Scene 只消费 NarratedAnimationSpec，不生成讲解文本、不调用 TTS。

## 三、音频生成

1. 按 beat 拆分：每个 beat 一句 narration_text。
2. 每个 beat 生成一个独立音频文件：beat_00.wav / beat_01.mp3 等。
3. 逻辑在 audio 模块（tts_engine + narration_generator 或 beat_audio.py），不在 Scene 内。
4. 生成后写入 beat.audio_file，并可选写入 audio_duration（或由 Scene 侧读文件获取时长）。

## 四、Manim Scene 行为（严格按 beat）

1. 加载 NarratedAnimationSpec（beats 列表 + 公共配置）。
2. 维护当前时间 current_time。
3. 对每个 beat 顺序执行：
   - `self.add_sound(beat.audio_file, time_offset=current_time)`
   - run_time = beat.run_time ?? beat.audio_duration ?? 默认值
   - 根据 beat.animation_type 执行对应动画（如 axes / curve / moving_dot / area），`self.play(..., run_time=run_time)`
   - current_time += run_time + beat.wait_after
4. 禁止在 Scene 内生成讲解文本或调用 TTS；一个 Scene 即一条完整讲解时间轴。

## 五、模板管道接入

- 从 SolutionBlueprint 或 AnimationSpec 派生 beats：例如每个 solution_step 对应一句讲解 + 一个 animation_type（+ params）。
- Blueprint/Spec 层只产出「讲什么 + 画什么」；Scene 层只负责「什么时候播 + 怎么播」。

## 六、LLM 管道接入

- 阶段一 LLM 输出：解题步骤、逐句讲解文本、每句对应的画面意图。
- 将上述转为 BeatSpec 列表，再包装为 NarratedAnimationSpec。
- Manim 代码只消费 BeatSpec，不再推断节奏。

## 七、非目标

- 不做字幕自动识别、不做复杂多轨音频、不让 Manim 推断节奏。

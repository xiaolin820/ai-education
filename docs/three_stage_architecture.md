# 三阶段架构：分镜规划 → 执行规划 → Manim 渲染

## 目标

彻底解决「LLM 直接生成 Manim 代码」带来的：
- 分镜混乱
- 图层叠加
- 字幕拥挤

## 核心原则

1. **禁止** LLM 直接一次性生成 Manim 代码
2. **必须**采用三阶段：分镜规划 → 执行规划 → Manim 渲染
3. Manim **仅**作为渲染与时间轴执行器，不参与内容规划
4. 所有视频使用**固定版式布局**

---

## 一、固定画面版式（强制）

```
+--------------------------------------------------+
|  Top: 题目标题 (Problem Title)                    |
+------------------------+-------------------------+
|  Left: 数学图形        |  Right: 解题步骤         |
|  坐标轴 / 函数 / 几何   |  公式推导，逐步显示       |
|                        |                         |
+------------------------+-------------------------+
|  Bottom: 字幕（讲解文本，1～2 行，最大宽度 80%）   |
+--------------------------------------------------+
```

- 所有元素在 Scene **初始化时**创建占位区域
- 后续镜头**只更新区域内容**，不改变整体布局
- 字幕区域：最大宽度（如画面 80%），自动换行，样式全局统一
- **禁止**自由漂浮的 Text 对象

---

## 二、阶段一：教学与分镜规划（LLM 只做这一层）

**输入**：数学题目（自然语言或 LaTeX）

**输出**：Storyboard Plan（JSON）

### 数据结构：StoryboardBeat / StoryboardPlan

| 字段 | 说明 |
|------|------|
| `beat_id` | 分镜唯一标识 |
| `teaching_goal` | 这一镜头想让学生理解什么 |
| `narration_text` | 一句完整讲解（同时用于 TTS 与字幕） |
| `visual_intent` | 抽象描述「画什么」，不涉及 Manim API |
| `step_update` | 本镜头右侧「解题步骤区」要新增或高亮的内容 |

**禁止**：
- 出现 Manim API
- 出现坐标数值、像素位置
- 出现 run_time、wait 等时间控制

---

## 三、阶段二：镜头执行规划（受限生成）

**输入**：Storyboard Plan

**输出**：Scene Execution Plan（JSON）

**职责**：
- 将 `visual_intent` 翻译为可执行动画指令（仍为抽象指令）
- 明确每个 beat：需要 add / update / clear / highlight 哪些视觉元素，是否继承上一镜头状态
- 为字幕、步骤区、图形区生成统一格式的数据

**Execution Plan 中**：
- 不直接写 Manim 代码
- 不出现 play / Transform / Create 等 API
- 所有动画以「动作描述 + 目标对象」形式存在

### 数据结构：ExecutionAction / ExecutionBeat / SceneExecutionPlan

- **ExecutionAction**：`action`（add/update/clear/highlight）、`target_zone`（left/right/bottom/top）、`object_type`、`params`
- **ExecutionBeat**：beat_id、narration_text、audio_file、audio_duration、left_actions、right_actions、bottom_content、inherit_previous
- **SceneExecutionPlan**：problem_title、beats、可选 layout_config

---

## 四、阶段三：Manim 渲染（纯执行层）

**Manim Scene 职责**：
1. 初始化固定布局区域（Top 标题 / Left 图 / Right 步骤 / Bottom 字幕）
2. 读取 Scene Execution Plan（JSON）
3. 对每个 beat：
   - 播放对应讲解音频
   - 在 Left 执行图形动画（按 left_actions）
   - 在 Right 更新步骤内容（按 right_actions）
   - 在 Bottom 显示对应字幕
   - 动画时长 = 音频时长

**要求**：
- 一个 beat = 一个完整时间片
- 禁止跨 beat 的隐式状态修改
- 禁止在 Scene 内生成讲解文本或决定布局

---

## 五、音频与字幕（必须）

- `narration_text` → 生成独立音频文件 + 作为字幕内容
- 字幕显示与音频播放完全同步
- 字幕区域样式全局统一（字体、字号、最大宽度）

---

## 六、数据流概览

```
题目 (str)
    → [Stage 1: LLM] → StoryboardPlan (JSON)
    → [Stage 2: 规则/小模型] → SceneExecutionPlan (JSON)
    → [TTS] → 每 beat 音频 + 回填 audio_file / audio_duration
    → [Stage 3: Manim FixedLayoutScene] → 固定布局 + 按 beat 执行 → MP4
```

---

## 七、MVP 交付

- **示例脚本**：`examples/run_three_stage_fixed_layout.py`
- **题目**：定积分 y=x² 在 [0,1]，手写 Storyboard Plan（3 个 beat），无需 API Key
- **流程**：StoryboardPlan → SceneExecutionPlan → TTS → 写 JSON → Manim FixedLayoutScene → MP4
- **布局**：上标题 / 左图（坐标轴→曲线→动点→面积）/ 右步骤 / 下字幕，音画严格同步
- **运行**：项目根目录执行 `python examples/run_three_stage_fixed_layout.py`（需 manim、ffmpeg）

## 八、非目标

- 不做自由布局
- 不让 LLM 决定像素级位置
- 不在 Manim 中「临时补救画面」
- 不引入复杂时间轴编辑器

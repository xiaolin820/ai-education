# AIEdu

数学题解析与 Manim 可视化：从题目到解题步骤、讲解要点与动画脚本。

## 功能

- **模板管道**：数学题 → 结构化解题步骤（SymPy 验证）→ AnimationSpec JSON → 固定 Manim 模板渲染
- **实验管道（LLM）**：自然语言题目 → LLM 分析 → LLM 生成 Manim 代码 → 渲染视频（支持 DeepSeek API）

## 环境

- Python 3.10+
- 依赖见 `requirements.txt`（SymPy、Pydantic、Manim、可选 OpenAI 客户端）

```bash
pip install -r requirements.txt
```

## 使用

- **Web 前端**（推荐）：在项目根目录运行  
  `python web_app.py`  
  浏览器打开 <http://localhost:8000>，输入数学题后点击「生成视频」，等待约 1–2 分钟即可在页面中观看生成的讲解视频。
- **模板示例**（不调用 LLM）：在项目根目录运行  
  `python examples/render_examples.py`
- **LLM 两阶段管道**（命令行）：配置 `config.json`（或复制 `config.example.json`）中的 `deepseek_api_key`，然后运行  
  `python examples/run_llm_manim_pipeline.py "你的数学题"`

详见 `examples/README.md`。

## 仓库

<https://github.com/Ruoyi-Chen/AIEdu>

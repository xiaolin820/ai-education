# 画图示例

在**项目根目录**执行（需已安装 `manim`、`sympy`、`pydantic`）：

```bash
python examples/render_examples.py
```

脚本会依次：

1. **定积分 ∫₀¹ x² dx**：生成函数图 + 动点 + 面积 → 渲染 `FunctionVisualizationScene`
2. **解方程 x² - 4 = 0**：公式推导 → 渲染 `FormulaDerivationScene`
3. **求导 d/dx(x³)**：公式推导 → 渲染 `FormulaDerivationScene`
4. **定积分 ∫₀^π sin x dx**：函数图 + 动点 → 渲染 `FunctionVisualizationScene`

- 每个用例的 AnimationSpec 会写入 `examples/output/spec_<name>.json`（该目录已加入 .gitignore，运行后本地生成）
- Manim 使用 `-ql` 低质量快速预览；视频输出在项目下的 `media/` 或 Manim 默认目录
- 渲染通过项目根目录的 `manim_scenes.py` 入口调用，避免直接加载 `scenes.py` 时的相对导入错误

若只生成 JSON、不调 Manim，可注释掉脚本中的 `run_manim(...)` 调用。

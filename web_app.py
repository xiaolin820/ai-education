"""
Web 前端：输入数学题 → 后台生成 Manim 视频 → 页面展示视频。

在项目根目录运行：
    python web_app.py

浏览器请打开 http://127.0.0.1:8000 或 http://localhost:8000（不要用 http://0.0.0.0:8000，会 502）。

需已配置 config.json（deepseek_api_key）。
"""

from __future__ import annotations

import asyncio
import shutil
import sys
import uuid
from pathlib import Path
from typing import Any

# 项目根目录，保证可导入 edu_math
ROOT = Path(__file__).resolve().parent
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from edu_math.experimental.llm_manim_pipeline import (
    get_rendered_video_path,
    run_pipeline_two_stage,
    run_pipeline_two_stage_then_add_narration,
)

# 前端与视频输出目录
WEB_DIR = ROOT / "web"
VIDEOS_DIR = WEB_DIR / "videos"
VIDEOS_DIR.mkdir(parents=True, exist_ok=True)

# 内存中的任务状态：job_id -> { status, video_url?, error? }
jobs: dict[str, dict[str, Any]] = {}

app = FastAPI(title="AIEdu", description="数学题 → Manim 视频")


class GenerateRequest(BaseModel):
    problem: str
    with_narration: bool = False  # True 时使用「分析 → NarratedAnimationSpec → 音频 → 带讲解视频」


class GenerateResponse(BaseModel):
    job_id: str


class JobStatusResponse(BaseModel):
    job_id: str
    status: str  # pending, running, done, failed
    video_url: str | None = None
    error: str | None = None


def _run_pipeline(job_id: str, problem: str, with_narration: bool = False) -> None:
    """在后台线程中执行两阶段管道（可选带讲解），完成后更新 jobs[job_id]。"""
    config_path = ROOT / "config.json"
    try:
        jobs[job_id]["status"] = "running"
        if with_narration:
            output_script_path = ROOT / "examples" / "output" / f"generated_{job_id}.py"
            out_video_path = ROOT / "examples" / "output" / f"{job_id}_with_narration.mp4"
            _, _video_src, video_src, _scene_name, err_msg = run_pipeline_two_stage_then_add_narration(
                problem,
                output_script_path=output_script_path,
                output_video_path=out_video_path,
                config_path=config_path,
                manim_timeout=180,
            )
            if video_src is None or not video_src.exists():
                jobs[job_id]["status"] = "failed"
                jobs[job_id]["error"] = err_msg or "原视频渲染或配音混流失败"
                return
        else:
            output_script_path = ROOT / "examples" / "output" / f"generated_{job_id}.py"
            _, gen, path, run_result, scene_name = run_pipeline_two_stage(
                problem,
                output_script_path=output_script_path,
                config_path=config_path,
                run_manim=True,
                manim_timeout=180,
            )
            if not gen.success:
                jobs[job_id]["status"] = "failed"
                jobs[job_id]["error"] = gen.error or "生成代码失败"
                return
            if run_result is None or not run_result.success:
                jobs[job_id]["status"] = "failed"
                jobs[job_id]["error"] = (
                    run_result.stderr if run_result else "未执行 Manim"
                ) or "渲染失败"
                return
            video_src = get_rendered_video_path(output_script_path, scene_name)
        if not video_src or not video_src.exists():
            jobs[job_id]["status"] = "failed"
            jobs[job_id]["error"] = "未找到渲染出的视频文件"
            return
        dest = VIDEOS_DIR / f"{job_id}.mp4"
        shutil.copy2(video_src, dest)
        jobs[job_id]["status"] = "done"
        jobs[job_id]["video_url"] = f"/videos/{job_id}.mp4"
    except Exception as e:
        jobs[job_id]["status"] = "failed"
        jobs[job_id]["error"] = str(e)


@app.post("/api/generate", response_model=GenerateResponse)
async def api_generate(req: GenerateRequest):
    """提交题目，返回 job_id；前端轮询 /api/jobs/{job_id} 获取状态与视频地址。"""
    problem = (req.problem or "").strip()
    if not problem:
        raise HTTPException(status_code=400, detail="请输入数学题目")
    job_id = str(uuid.uuid4())
    jobs[job_id] = {"status": "pending", "video_url": None, "error": None}
    with_narration = getattr(req, "with_narration", False)
    loop = asyncio.get_event_loop()
    loop.run_in_executor(None, _run_pipeline, job_id, problem, with_narration)
    return GenerateResponse(job_id=job_id)


@app.get("/api/jobs/{job_id}", response_model=JobStatusResponse)
async def api_job_status(job_id: str):
    """查询任务状态；完成后含 video_url。"""
    if job_id not in jobs:
        raise HTTPException(status_code=404, detail="任务不存在")
    j = jobs[job_id]
    return JobStatusResponse(
        job_id=job_id,
        status=j["status"],
        video_url=j.get("video_url"),
        error=j.get("error"),
    )


# 静态视频目录（供 /videos/<job_id>.mp4 使用）
app.mount("/videos", StaticFiles(directory=str(VIDEOS_DIR)), name="videos")


@app.get("/", response_class=HTMLResponse)
async def index():
    """前端页面。"""
    html_path = WEB_DIR / "index.html"
    if not html_path.exists():
        raise HTTPException(status_code=500, detail="前端页面未找到")
    return HTMLResponse(content=html_path.read_text(encoding="utf-8"))


if __name__ == "__main__":
    import uvicorn
    # 默认 127.0.0.1，浏览器用 http://127.0.0.1:8000 或 http://localhost:8000 打开
    # 需外网访问时：uvicorn web_app:app --host 0.0.0.0 --port 8000
    print("AIEdu Web 已启动，请在浏览器打开: http://127.0.0.1:8000 或 http://localhost:8000")
    uvicorn.run(app, host="127.0.0.1", port=8000)

"""
TTS 引擎抽象与实现。与数学求解解耦，可替换为其他引擎（OpenAI TTS、pyttsx3 等）。
"""

from __future__ import annotations

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Any


class TTSEngine(ABC):
    """讲解文本 → 音频文件的抽象接口。"""

    @abstractmethod
    def generate(self, text: str, output_path: str | Path, **kwargs: Any) -> Path:
        """
        将一段讲解文本合成为音频文件。
        :param text: 讲解文本（中文或英文）
        :param output_path: 输出文件路径（.wav 或 .mp3）
        :return: 实际写入的 Path
        """
        ...


class EdgeTTSEngine(TTSEngine):
    """
    使用 edge-tts 合成语音。需 pip install edge-tts。
    默认中文语音；可扩展为从配置读取 voice。
    """

    def __init__(self, voice: str = "zh-CN-XiaoxiaoNeural"):
        self.voice = voice

    def generate(self, text: str, output_path: str | Path, **kwargs: Any) -> Path:
        try:
            import asyncio
            import edge_tts
        except ImportError as e:
            raise RuntimeError(
                "edge-tts not installed. pip install edge-tts"
            ) from e
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        if path.suffix.lower() not in (".mp3", ".wav"):
            path = path.with_suffix(".mp3")

        async def _run() -> None:
            communicate = edge_tts.Communicate(text, self.voice)
            await communicate.save(str(path))

        asyncio.run(_run())
        return path


class NoOpTTSEngine(TTSEngine):
    """不生成音频，仅用于测试或跳过 TTS。generate 不写文件，返回占位路径。"""

    def generate(self, text: str, output_path: str | Path, **kwargs: Any) -> Path:
        path = Path(output_path)
        path.parent.mkdir(parents=True, exist_ok=True)
        # 不写内容，仅保证路径存在（空文件），便于 Scene 不报错
        path.touch()
        return path


def get_default_tts_engine() -> TTSEngine:
    """优先 edge-tts；未安装则返回 NoOpTTSEngine（不报错，仅不发声）。"""
    try:
        import edge_tts  # noqa: F401
        return EdgeTTSEngine()
    except ImportError:
        return NoOpTTSEngine()

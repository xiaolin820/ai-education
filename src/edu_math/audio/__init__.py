"""
讲解音频：讲解文本 → TTS → 音频文件，与动画步骤对齐。
与数学求解/验证解耦；模板管道与 LLM 管道共用。
"""

from .audio_spec import (
    FUNCTION_VISUALIZATION_STEP_ORDER,
    STEP_AREA,
    STEP_AXES,
    STEP_CURVE,
    STEP_MOVING_DOT,
)
from .beat_audio import generate_beat_audio
from .narration_generator import generate_narration_audio
from .tts_engine import (
    EdgeTTSEngine,
    NoOpTTSEngine,
    TTSEngine,
    get_default_tts_engine,
)
from ..schemas import NarrationSegment

__all__ = [
    "EdgeTTSEngine",
    "FUNCTION_VISUALIZATION_STEP_ORDER",
    "NarrationSegment",
    "NoOpTTSEngine",
    "STEP_AREA",
    "STEP_AXES",
    "STEP_CURVE",
    "STEP_MOVING_DOT",
    "TTSEngine",
    "generate_beat_audio",
    "generate_narration_audio",
    "get_default_tts_engine",
]

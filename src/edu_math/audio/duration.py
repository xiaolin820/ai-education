"""
从音频文件读取时长（秒），用于 beat 对齐 run_time。不依赖 Manim。
"""

from __future__ import annotations

from pathlib import Path


def get_audio_duration(path: str | Path, default_seconds: float = 1.0) -> float:
    """
    返回音频文件时长（秒）。支持 .mp3、.wav。
    若无法读取或文件不存在，返回 default_seconds。
    """
    path = Path(path)
    if not path.exists() or not path.is_file():
        return default_seconds
    suffix = path.suffix.lower()
    try:
        if suffix == ".mp3":
            try:
                from mutagen.mp3 import MP3
                audio = MP3(path)
                return float(audio.info.length)
            except Exception:
                pass
        if suffix in (".wav", ".wave"):
            try:
                import wave
                with wave.open(str(path), "rb") as w:
                    return w.getnframes() / float(w.getframerate())
            except Exception:
                pass
        # mutagen FileType for other formats
        try:
            from mutagen import File as MutagenFile
            f = MutagenFile(path)
            if f is not None and f.info is not None and hasattr(f.info, "length"):
                return float(f.info.length)
        except Exception:
            pass
    except Exception:
        pass
    return default_seconds

"""全局路径与运行参数配置。

媒体资产随项目走：曲库放 `backend/music/`，音效与彩蛋视频放
`backend/assets/sfx/`。所有路径都从 `__file__` 推导，项目 clone 到任何
位置都能直接运行，不依赖本机绝对路径。

如资产放在外部目录，可通过 `JAY_MUSIC_DIR` / `JAY_SFX_DIR` 或
`JAY_LEGACY_DIR` 环境变量覆盖。
"""

from __future__ import annotations

import os
import shutil
from pathlib import Path

# backend/app/config.py -> backend/app -> backend -> <项目根>
BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_DIR = BACKEND_DIR.parent

# ---------------------------------------------------------------- 项目内资产
ASSETS_DIR = BACKEND_DIR / "assets"
BUNDLED_MUSIC_DIR = BACKEND_DIR / "music"
BUNDLED_SFX_DIR = ASSETS_DIR / "sfx"

# 允许的扩展名（曲库扫描与「曲库是否就绪」判定共用同一套）
AUDIO_EXTENSIONS = {".mp3", ".m4a", ".wav", ".flac"}

# /media/* 白名单放行的 4 个无剧透文件
SFX_FILENAMES = ("win.mp3", "lose.mp3", "jackpot1.mp4", "jackpot2.mp4")

# ---------------------------------------------------------------- 可选外部目录兜底
_raw_legacy = os.environ.get("JAY_LEGACY_DIR")
LEGACY_DIR: Path | None = Path(_raw_legacy).expanduser() if _raw_legacy else None


def _has_audio(directory: Path) -> bool:
    """目录存在且至少含一个音频文件；README 之类的文档不算数。"""
    if not directory.is_dir():
        return False
    return any(
        entry.is_file() and entry.suffix.lower() in AUDIO_EXTENSIONS
        for entry in directory.iterdir()
    )


def _resolve_dir(
    env_name: str,
    bundled: Path,
    legacy: Path | None,
    detect: tuple[str, ...] | None = None,
) -> Path:
    """目录优先级：环境变量 > 项目内 > 外部兜底目录 > 项目内（哪怕为空）。

    给出 `detect` 时改用「文件是否齐全」判定，避免把残缺目录当成有效资产。
    """
    explicit = os.environ.get(env_name)
    if explicit:
        return Path(explicit).expanduser()
    if detect is None:
        if _has_audio(bundled):
            return bundled
        if legacy is not None and _has_audio(legacy):
            return legacy
        return bundled
    if all((bundled / name).exists() for name in detect):
        return bundled
    if legacy is not None and all((legacy / name).exists() for name in detect):
        return legacy
    return bundled


# 曲库：歌名即文件名（去后缀）
MUSIC_DIR = _resolve_dir("JAY_MUSIC_DIR", BUNDLED_MUSIC_DIR, LEGACY_DIR / "总" if LEGACY_DIR else None)

# 音效与连胜彩蛋视频
SFX_DIR = _resolve_dir("JAY_SFX_DIR", BUNDLED_SFX_DIR, LEGACY_DIR, detect=SFX_FILENAMES)
VIDEO_DIR = SFX_DIR

# 前端构建产物（存在则由 FastAPI 直接托管，实现单端口部署）
FRONTEND_DIST = PROJECT_DIR / "frontend" / "dist"

# 难度 -> 切片秒数
DIFFICULTY_SECONDS: dict[str, int] = {"easy": 10, "normal": 5, "hard": 2}
DEFAULT_DIFFICULTY = "normal"

# 会话与切片缓存
SESSION_TTL_SECONDS = 3 * 60 * 60  # 3 小时无活动即回收
CLIP_TTL_SECONDS = 30 * 60  # 单条音频令牌存活时间
CLIP_CACHE_MAX = 256  # 内存中最多缓存的切片条数
MAX_LIVES = 3
BASE_SCORE_PER_COMBO = 10  # 单题得分 = BASE_SCORE_PER_COMBO * combo

# 连胜彩蛋触发点
JACKPOT_TRIGGERS: dict[int, str] = {10: "jackpot1", 20: "jackpot2"}


def _resolve_binary(env_name: str, name: str, fallbacks: tuple[str, ...]) -> str | None:
    """优先显式配置，其次 PATH，最后回落到常见安装位置。"""
    explicit = os.environ.get(env_name)
    if explicit and Path(explicit).exists():
        return explicit
    found = shutil.which(name)
    if found:
        return found
    for candidate in fallbacks:
        if Path(candidate).exists():
            return candidate
    return None


def _resolve_ffmpeg() -> str | None:
    return _resolve_binary(
        "FFMPEG_BINARY",
        "ffmpeg",
        (
            str(Path.home() / "miniconda3/bin/ffmpeg"),
            "/opt/homebrew/bin/ffmpeg",
            "/usr/local/bin/ffmpeg",
            "/usr/bin/ffmpeg",
        ),
    )


def _resolve_ffprobe() -> str | None:
    explicit = os.environ.get("FFPROBE_BINARY")
    if explicit and Path(explicit).exists():
        return explicit
    found = shutil.which("ffprobe")
    if found:
        return found
    ffmpeg = _resolve_ffmpeg()
    if ffmpeg:
        sibling = Path(ffmpeg).parent / "ffprobe"
        if sibling.exists():
            return str(sibling)
    for candidate in (
        str(Path.home() / "miniconda3/bin/ffprobe"),
        "/opt/homebrew/bin/ffprobe",
        "/usr/local/bin/ffprobe",
        "/usr/bin/ffprobe",
    ):
        if Path(candidate).exists():
            return candidate
    return None


FFMPEG_BINARY = _resolve_ffmpeg()
FFPROBE_BINARY = _resolve_ffprobe()


def library_ready() -> bool:
    return _has_audio(MUSIC_DIR)


def describe() -> dict[str, object]:
    return {
        "music_dir": str(MUSIC_DIR),
        "music_dir_exists": MUSIC_DIR.is_dir(),
        "music_dir_bundled": str(BUNDLED_MUSIC_DIR),
        "sfx_dir": str(SFX_DIR),
        "sfx_dir_bundled": str(BUNDLED_SFX_DIR),
        "ffmpeg": FFMPEG_BINARY,
        "ffprobe": FFPROBE_BINARY,
        "frontend_dist": str(FRONTEND_DIST),
        "frontend_dist_exists": FRONTEND_DIST.is_dir(),
    }

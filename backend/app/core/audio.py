"""音频切片与防剧透分发服务。

设计要点：
1. 每次出题生成一次性随机 token，前端 URL 里只有 token，抓包看不到歌名。
2. 切片优先走 ffmpeg 直出 MP3 字节流（比 pydub 全量解码快一个数量级），
   pydub 作为无 ffmpeg CLI 时的兜底实现，两者产出的都是 128kbps MP3。
3. 切片结果带 TTL 的内存 LRU 缓存，同一 token 重复请求直接命中内存。
"""

from __future__ import annotations

import os
import random
import subprocess
import threading
import time
import uuid
from collections import OrderedDict
from dataclasses import dataclass, field
from pathlib import Path

from .. import config

# 让 pydub 在 import 阶段就能通过 PATH 找到 ffmpeg（否则会打印 RuntimeWarning）
if config.FFMPEG_BINARY:
    _FFMPEG_DIR = str(Path(config.FFMPEG_BINARY).parent)
    if _FFMPEG_DIR not in os.environ.get("PATH", "").split(os.pathsep):
        os.environ["PATH"] = _FFMPEG_DIR + os.pathsep + os.environ.get("PATH", "")

try:  # pydub 兜底实现
    from pydub import AudioSegment

    if config.FFMPEG_BINARY:
        AudioSegment.converter = config.FFMPEG_BINARY
    if config.FFPROBE_BINARY:
        AudioSegment.ffprobe = config.FFPROBE_BINARY
    _HAS_PYDUB = True
except Exception:  # pragma: no cover - 环境缺依赖时降级
    AudioSegment = None  # type: ignore[assignment]
    _HAS_PYDUB = False


class AudioUnavailable(RuntimeError):
    """本机缺少可用的音频解码后端。"""


# 目标切片响度（EBU R128）：对齐标准流行曲响度与前端音效基准，避免不同歌/段落音量落差过大
CLIP_TARGET_LUFS = -11.5
CLIP_TRUE_PEAK_DBTP = -1.0
CLIP_LRA_LU = 11
INTRO_SKIP_MS = 3000
TAIL_MARGIN_MS = 800


@dataclass
class Clip:
    token: str
    song_name: str
    source: Path
    start_ms: int
    duration_ms: int
    data: bytes
    created_at: float = field(default_factory=time.time)

    @property
    def media_type(self) -> str:
        return "audio/mpeg"


class AudioService:
    """内存中的歌曲时长表 + 切片缓存。"""

    def __init__(
        self,
        ttl_seconds: int = config.CLIP_TTL_SECONDS,
        max_entries: int = config.CLIP_CACHE_MAX,
        bitrate: str = "128k",
    ) -> None:
        self._lock = threading.RLock()
        self._clips: OrderedDict[str, Clip] = OrderedDict()
        self._durations: dict[str, int] = {}
        self._ttl = ttl_seconds
        self._max_entries = max_entries
        self._bitrate = bitrate

    # ------------------------------------------------------------------ 时长
    def duration_ms(self, path: Path) -> int:
        key = str(path)
        with self._lock:
            cached = self._durations.get(key)
        if cached is not None:
            return cached

        total = self._probe_duration_ms(path)
        if total <= 0:
            total = self._pydub_duration_ms(path)
        with self._lock:
            self._durations[key] = total
        return total

    def _probe_duration_ms(self, path: Path) -> int:
        if not config.FFPROBE_BINARY:
            return 0
        cmd = [
            config.FFPROBE_BINARY,
            "-v",
            "error",
            "-show_entries",
            "format=duration",
            "-of",
            "default=noprint_wrappers=1:nokey=1",
            str(path),
        ]
        try:
            out = subprocess.run(cmd, capture_output=True, text=True, timeout=20)
            return max(0, int(float(out.stdout.strip()) * 1000))
        except Exception:
            return 0

    def _pydub_duration_ms(self, path: Path) -> int:
        if not _HAS_PYDUB:
            return 0
        try:
            return max(0, len(AudioSegment.from_file(str(path))))  # type: ignore[union-attr]
        except Exception:
            return 0

    # ------------------------------------------------------------------ 切片
    def create_clip(self, song_path: Path, song_name: str, duration_sec: int) -> Clip:
        """为指定歌曲随机取一段，返回带 token 的切片（已缓存）。"""
        total_ms = self.duration_ms(song_path)
        clip_ms = max(1000, int(duration_sec * 1000))

        if total_ms <= 0:
            # 探测不到时长：整段直接截取前 clip_ms（仍在安全范围内）
            start_ms = 0
            real_ms = clip_ms
        elif total_ms <= clip_ms + 1000:
            start_ms = 0
            real_ms = total_ms
        else:
            # 避开片头前几秒淡入/静音，尾部留 800ms 避开淡出静音
            max_start = max(0, total_ms - clip_ms - TAIL_MARGIN_MS)
            lower = min(INTRO_SKIP_MS, max_start // 4)
            start_ms = random.randint(lower, max_start)
            real_ms = clip_ms

        data = self._render(song_path, start_ms, real_ms)
        token = uuid.uuid4().hex[:12]
        clip = Clip(
            token=token,
            song_name=song_name,
            source=song_path,
            start_ms=start_ms,
            duration_ms=real_ms,
            data=data,
        )
        with self._lock:
            self._purge_expired_locked()
            self._clips[token] = clip
            self._clips.move_to_end(token)
            while len(self._clips) > self._max_entries:
                self._clips.popitem(last=False)
        return clip

    def _render(self, path: Path, start_ms: int, duration_ms: int) -> bytes:
        if config.FFMPEG_BINARY:
            data = self._render_ffmpeg(path, start_ms, duration_ms)
            if data:
                return data
        data = self._render_pydub(path, start_ms, duration_ms)
        if data:
            return data
        raise AudioUnavailable(
            "本机未找到可用的 ffmpeg，无法生成音频切片。请安装 ffmpeg 或设置 FFMPEG_BINARY。"
        )

    def _render_ffmpeg(self, path: Path, start_ms: int, duration_ms: int) -> bytes:
        loudnorm = f"loudnorm=I={CLIP_TARGET_LUFS}:TP={CLIP_TRUE_PEAK_DBTP}:LRA={CLIP_LRA_LU}"
        cmd = [
            config.FFMPEG_BINARY or "ffmpeg",
            "-hide_banner",
            "-loglevel",
            "error",
            "-ss",
            f"{start_ms / 1000:.3f}",
            "-t",
            f"{duration_ms / 1000:.3f}",
            "-i",
            str(path),
            "-vn",
            "-ac",
            "2",
            "-ar",
            "44100",
            "-af",
            loudnorm,
            "-b:a",
            self._bitrate,
            "-f",
            "mp3",
            "pipe:1",
        ]
        try:
            proc = subprocess.run(cmd, capture_output=True, timeout=45)
        except Exception:
            return b""
        if proc.returncode != 0 or not proc.stdout:
            return b""
        return proc.stdout

    def _render_pydub(self, path: Path, start_ms: int, duration_ms: int) -> bytes:
        if not _HAS_PYDUB:
            return b""
        try:
            audio = AudioSegment.from_file(str(path))  # type: ignore[union-attr]
            clip = audio[start_ms : start_ms + duration_ms]
            clip = clip.set_frame_rate(44100).set_channels(2)
            if clip.dBFS != float("-inf"):
                desired_gain = CLIP_TARGET_LUFS - clip.dBFS
                max_safe_gain = CLIP_TRUE_PEAK_DBTP - clip.max_dBFS
                gain = max(-18.0, min(12.0, desired_gain, max_safe_gain))
                clip = clip.apply_gain(gain)
            buf = clip.export(format="mp3", bitrate=self._bitrate)
            return buf.read()
        except Exception:
            return b""

    # ------------------------------------------------------------------ 读取
    def get(self, token: str) -> Clip | None:
        with self._lock:
            clip = self._clips.get(token)
            if clip is None:
                return None
            if time.time() - clip.created_at > self._ttl:
                self._clips.pop(token, None)
                return None
            self._clips.move_to_end(token)
            return clip

    def drop(self, token: str) -> None:
        with self._lock:
            self._clips.pop(token, None)

    def _purge_expired_locked(self) -> int:
        now = time.time()
        stale = [t for t, c in self._clips.items() if now - c.created_at > self._ttl]
        for token in stale:
            self._clips.pop(token, None)
        return len(stale)

    def purge_expired(self) -> int:
        with self._lock:
            return self._purge_expired_locked()

    def stats(self) -> dict[str, object]:
        with self._lock:
            return {
                "clips": len(self._clips),
                "duration_entries": len(self._durations),
                "backend": "ffmpeg" if config.FFMPEG_BINARY else ("pydub" if _HAS_PYDUB else "none"),
            }


audio_service = AudioService()

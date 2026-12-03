"""音频流分发（防剧透）与本地音效/彩蛋视频白名单分发。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import Response

from .. import config
from ..core.audio import audio_service
from ..core.http_range import stream_bytes, stream_file

router = APIRouter(tags=["audio"])

# 白名单：只暴露这几个无剧透价值的媒体文件，绝不整目录挂载外部曲库目录
MEDIA_WHITELIST: dict[str, tuple[str, str]] = {
    "win.mp3": ("win.mp3", "audio/mpeg"),
    "lose.mp3": ("lose.mp3", "audio/mpeg"),
    "jackpot1.mp4": ("jackpot1.mp4", "video/mp4"),
    "jackpot2.mp4": ("jackpot2.mp4", "video/mp4"),
}


@router.get("/api/audio/stream/{token}", summary="按 token 拉取音频切片")
def stream_clip(token: str, request: Request) -> Response:
    clip = audio_service.get(token)
    if clip is None:
        raise HTTPException(status_code=404, detail="音频片段不存在或已过期")
    return stream_bytes(request, clip.data, clip.media_type)


@router.get("/media/{name}", summary="音效与连胜彩蛋视频")
def stream_media(name: str, request: Request) -> Response:
    entry = MEDIA_WHITELIST.get(name)
    if entry is None:
        raise HTTPException(status_code=404, detail="媒体文件不在白名单内")
    filename, media_type = entry
    return stream_file(request, config.SFX_DIR / filename, media_type)

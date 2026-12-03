"""FastAPI 应用入口：CORS、业务路由、前端静态托管。"""

from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from collections.abc import AsyncIterator

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from . import __version__, config
from .core.audio import audio_service
from .core.engine import engine
from .routers.audio_api import router as audio_router
from .routers.game_api import router as game_router
from .schemas.game import HealthResponse

logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(levelname)s | %(name)s | %(message)s")
logger = logging.getLogger("jay_guess")


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    songs = engine.load_library(force=True)
    logger.info("曲库加载完成：%d 首（%s）", len(songs), config.MUSIC_DIR)
    if not songs:
        logger.warning("未扫描到任何音频文件，请检查 JAY_MUSIC_DIR 配置：%s", config.describe())
    if not config.FFMPEG_BINARY:
        logger.warning("未检测到 ffmpeg，音频切片将不可用。")
    yield


app = FastAPI(
    title="周杰伦猜歌 · Jay_guess API",
    description="Jay Chou Guess Master —— 前后端分离重构版后端服务",
    version=__version__,
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
    expose_headers=["Content-Range", "Accept-Ranges", "Content-Length"],
)

app.include_router(game_router)
app.include_router(audio_router)


@app.get("/api/health", response_model=HealthResponse, tags=["system"])
def health() -> HealthResponse:
    songs = engine.load_library()
    return HealthResponse(
        status="ok" if songs else "degraded",
        total_songs=len(songs),
        ffmpeg=config.FFMPEG_BINARY,
        detail={
            **config.describe(),
            "audio": audio_service.stats(),
            "engine": engine.stats(),
        },
    )


@app.get("/api/songs/preview", tags=["system"])
def songs_preview(limit: int = 10) -> JSONResponse:
    """调试用：确认曲库读取是否正确（正式玩法不暴露歌名）。"""
    songs = engine.load_library()
    return JSONResponse(
        {
            "total": len(songs),
            "samples": [s.name for s in songs[: max(1, min(limit, 50))]],
        }
    )


# ------------------------------------------------------------------ 前端托管
if config.FRONTEND_DIST.is_dir():
    app.mount("/assets", StaticFiles(directory=config.FRONTEND_DIST / "assets"), name="assets")

    @app.get("/", include_in_schema=False)
    def index() -> FileResponse:
        return FileResponse(config.FRONTEND_DIST / "index.html")

    @app.get("/{full_path:path}", include_in_schema=False)
    def spa_fallback(full_path: str) -> FileResponse:
        candidate = config.FRONTEND_DIST / full_path
        if full_path and candidate.is_file():
            return FileResponse(candidate)
        return FileResponse(config.FRONTEND_DIST / "index.html")

else:

    @app.get("/", include_in_schema=False)
    def root() -> dict[str, str]:
        return {
            "service": "Jay_guess API",
            "docs": "/docs",
            "hint": "前端开发服务器请另行启动（frontend: npm run dev），或先执行 npm run build 由本服务托管。",
        }

"""游戏业务接口。"""

from __future__ import annotations

from fastapi import APIRouter, HTTPException, Query

from .. import config
from ..core.engine import EngineError, engine
from ..schemas.game import (
    AnswerRequest,
    AnswerResponse,
    Progress,
    QuestionResponse,
    RerollRequest,
    RerollResponse,
    StartRequest,
    StartResponse,
)

router = APIRouter(prefix="/api/game", tags=["game"])


def _clip_url(token: str) -> str:
    return f"/api/audio/stream/{token}"


@router.post("/start", response_model=StartResponse, summary="开始新局")
def start_game(payload: StartRequest) -> StartResponse:
    try:
        session = engine.start(mode=payload.mode, difficulty=payload.difficulty)
    except EngineError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return StartResponse(
        session_id=session.session_id,
        total_songs=session.total_songs,
        lives=session.lives,
        score=session.score,
        combo=session.combo,
        max_combo=session.max_combo,
        mode=session.mode,  # type: ignore[arg-type]
        difficulty=session.difficulty,  # type: ignore[arg-type]
    )


@router.get("/question", response_model=QuestionResponse, summary="获取当前题目")
def get_question(session_id: str = Query(..., description="会话 ID")) -> QuestionResponse:
    try:
        session = engine.get(session_id)
        question = engine.question(session_id)
    except EngineError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc

    return QuestionResponse(
        question_id=question.question_id,
        clip_url=_clip_url(question.clip_token),
        duration_sec=question.duration_sec,
        mode=session.mode,  # type: ignore[arg-type]
        options=question.options,
        progress=Progress(
            current=min(session.answered_count + 1, session.total_songs),
            total=session.total_songs,
        ),
        lives=session.lives,
        score=session.score,
        combo=session.combo,
        max_combo=session.max_combo,
        difficulty=session.difficulty,  # type: ignore[arg-type]
    )


@router.post("/answer", response_model=AnswerResponse, summary="提交答案")
def submit_answer(payload: AnswerRequest) -> AnswerResponse:
    try:
        result = engine.answer(payload.session_id, payload.question_id, payload.answer)
    except EngineError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return AnswerResponse(**result)  # type: ignore[arg-type]


@router.post("/reroll-clip", response_model=RerollResponse, summary="重抽本题音频切片")
def reroll_clip(payload: RerollRequest) -> RerollResponse:
    try:
        question = engine.reroll_clip(payload.session_id)
    except EngineError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return RerollResponse(
        clip_url=_clip_url(question.clip_token),
        duration_sec=question.duration_sec,
    )


@router.post("/restart", summary="重新开始（等价于同参数 start）")
def restart(payload: StartRequest) -> StartResponse:
    return start_game(payload)


@router.get("/stats", summary="运行状态（调试用）")
def stats() -> dict[str, object]:
    return {
        "engine": engine.stats(),
        "config": config.describe(),
    }

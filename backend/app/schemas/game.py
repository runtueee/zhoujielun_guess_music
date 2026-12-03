"""前后端数据契约（Pydantic v2 模型）。"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

GameMode = Literal["choice", "input"]
Difficulty = Literal["easy", "normal", "hard"]


class StartRequest(BaseModel):
    mode: GameMode = "choice"
    difficulty: Difficulty = "normal"


class StartResponse(BaseModel):
    session_id: str
    total_songs: int
    lives: int
    score: int
    combo: int
    max_combo: int = 0
    mode: GameMode = "choice"
    difficulty: Difficulty = "normal"


class Progress(BaseModel):
    current: int
    total: int


class QuestionResponse(BaseModel):
    question_id: str
    clip_url: str
    duration_sec: int
    mode: GameMode
    options: list[str] | None = None
    progress: Progress
    lives: int
    score: int
    combo: int
    max_combo: int = 0
    difficulty: Difficulty = "normal"


class AnswerRequest(BaseModel):
    session_id: str
    question_id: str
    answer: str = Field(default="", max_length=200)


class AnswerResponse(BaseModel):
    is_correct: bool
    correct_name: str
    score: int
    combo: int
    max_combo: int
    lives: int
    is_game_over: bool
    is_completed: bool
    unlock_reward: str | None = None
    selected: str = ""


class RerollRequest(BaseModel):
    session_id: str


class RerollResponse(BaseModel):
    clip_url: str
    duration_sec: int


class HealthResponse(BaseModel):
    status: str
    total_songs: int
    ffmpeg: str | None
    detail: dict[str, object]

"""游戏引擎：曲库加载、洗牌去重抽题、生命值/连胜/计分状态机。

并发模型：所有会话状态由一把 RLock 串行保护；每个会话一个 session_id，
会话快照只在服务进程内存中存活（TTL 到期回收）。
"""

from __future__ import annotations

import random
import threading
import time
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from .. import config
from .audio import AudioService, audio_service
from .matcher import normalize_text, strip_noise


class EngineError(RuntimeError):
    """可映射为 HTTP 4xx 的引擎异常。"""

    def __init__(self, message: str, status_code: int = 400) -> None:
        super().__init__(message)
        self.status_code = status_code


@dataclass(frozen=True)
class Song:
    name: str
    path: Path
    raw_stem: str


@dataclass
class Question:
    question_id: str
    song: Song
    clip_token: str
    duration_sec: int
    options: list[str] | None = None
    answered: bool = False


@dataclass
class Session:
    session_id: str
    mode: str
    difficulty: str
    total_songs: int
    lives: int = config.MAX_LIVES
    score: int = 0
    combo: int = 0
    max_combo: int = 0
    answered_count: int = 0
    correct_count: int = 0
    remaining: list[Song] = field(default_factory=list)
    current: Question | None = None
    touched_at: float = field(default_factory=time.time)
    finished: bool = False

    def touch(self) -> None:
        self.touched_at = time.time()

    @property
    def total_answered_plan(self) -> int:
        return self.total_songs


class GameEngine:
    def __init__(self, audio: AudioService | None = None) -> None:
        self._audio = audio or audio_service
        self._lock = threading.RLock()
        self._sessions: dict[str, Session] = {}
        self._library: list[Song] = []
        self._library_loaded_at: float = 0.0

    # ------------------------------------------------------------- 曲库
    def load_library(self, force: bool = False) -> list[Song]:
        """扫描曲库目录，歌名 = 去后缀并去噪的文件名，同名版本去重（优先原版）。"""
        with self._lock:
            fresh = time.time() - self._library_loaded_at < 60
            if self._library and fresh and not force:
                return list(self._library)

            deduped: dict[str, Song] = {}
            if config.MUSIC_DIR.is_dir():
                for entry in sorted(config.MUSIC_DIR.iterdir()):
                    if entry.is_file() and entry.suffix.lower() in config.AUDIO_EXTENSIONS:
                        name = strip_noise(entry.stem) or entry.stem
                        key = normalize_text(name) or name.lower()
                        candidate = Song(name=name, path=entry, raw_stem=entry.stem)
                        existing = deduped.get(key)
                        if existing is None:
                            deduped[key] = candidate
                        elif existing.raw_stem != existing.name and candidate.raw_stem == candidate.name:
                            # 优先保留无版本标注的曲目（如 晴天.mp3 优先于 晴天 (Live).mp3）
                            deduped[key] = candidate
            self._library = list(deduped.values())
            self._library_loaded_at = time.time()
            return list(self._library)

    @property
    def library_size(self) -> int:
        return len(self.load_library())

    def _pick_distractors(self, correct: Song, library: list[Song], count: int = 3) -> list[str]:
        pool = [s.name for s in library if s.name != correct.name]
        if len(pool) <= count:
            return pool
        return random.sample(pool, count)

    # ------------------------------------------------------------- 会话
    def start(self, mode: str, difficulty: str) -> Session:
        library = self.load_library()
        if not library:
            raise EngineError(
                f"曲库为空：{config.MUSIC_DIR} 下没有找到音频文件。请检查路径或设置 JAY_MUSIC_DIR。",
                status_code=503,
            )
        if difficulty not in config.DIFFICULTY_SECONDS:
            difficulty = config.DEFAULT_DIFFICULTY
        if mode not in ("choice", "input"):
            mode = "choice"

        queue = list(library)
        random.shuffle(queue)  # 伪随机洗牌，整轮不重复

        session = Session(
            session_id=uuid.uuid4().hex,
            mode=mode,
            difficulty=difficulty,
            total_songs=len(library),
            remaining=queue,
        )
        with self._lock:
            self._purge_locked()
            self._sessions[session.session_id] = session
            self._prepare_question_locked(session)
        return session

    def get(self, session_id: str) -> Session:
        with self._lock:
            session = self._sessions.get(session_id)
            if session is None:
                raise EngineError("会话不存在或已过期，请重新开始游戏。", status_code=404)
            session.touch()
            return session

    def question(self, session_id: str) -> Question:
        session = self.get(session_id)
        with self._lock:
            if session.finished:
                raise EngineError("本局已结束，请重新开始。", status_code=409)
            if session.current is None:
                self._prepare_question_locked(session)
            if session.current is None:
                raise EngineError("题目已出完。", status_code=409)
            return session.current

    def reroll_clip(self, session_id: str) -> Question:
        session = self.get(session_id)
        with self._lock:
            if session.finished or session.current is None:
                raise EngineError("当前没有可重抽的题目。", status_code=409)
            question = session.current
            if question.answered:
                raise EngineError("本题已作答，无法重抽。", status_code=409)
            self._audio.drop(question.clip_token)
            clip = self._audio.create_clip(
                question.song.path,
                question.song.name,
                config.DIFFICULTY_SECONDS[session.difficulty],
            )
            question.clip_token = clip.token
            question.duration_sec = max(1, round(clip.duration_ms / 1000))
            session.touch()
            return question

    def answer(self, session_id: str, question_id: str, raw_answer: str) -> dict[str, object]:
        from .matcher import is_answer_correct

        session = self.get(session_id)
        with self._lock:
            if session.finished:
                raise EngineError("本局已结束，请重新开始。", status_code=409)
            question = session.current
            if question is None:
                raise EngineError("当前没有待答题目。", status_code=409)
            if question_id != question.question_id:
                raise EngineError("题目已过期，请刷新后重试。", status_code=409)

            correct_name = question.song.name
            is_correct = is_answer_correct(raw_answer, correct_name)
            question.answered = True
            self._audio.drop(question.clip_token)
            session.answered_count += 1

            unlock_reward: str | None = None
            if is_correct:
                session.correct_count += 1
                session.combo += 1
                session.max_combo = max(session.max_combo, session.combo)
                # 单题得分 = 10 * 当前连胜数（先累加 combo 再结算）
                session.score += config.BASE_SCORE_PER_COMBO * session.combo
                unlock_reward = config.JACKPOT_TRIGGERS.get(session.combo)
            else:
                session.lives = max(0, session.lives - 1)
                session.combo = 0

            is_game_over = session.lives <= 0
            remaining_after = len(session.remaining)
            is_completed = (not is_game_over) and remaining_after == 0

            if is_game_over or is_completed:
                session.finished = True
                session.current = None
            else:
                self._prepare_question_locked(session)

            session.touch()
            return {
                "is_correct": is_correct,
                "correct_name": correct_name,
                "score": session.score,
                "combo": session.combo,
                "max_combo": session.max_combo,
                "lives": session.lives,
                "is_game_over": is_game_over,
                "is_completed": is_completed,
                "unlock_reward": unlock_reward,
                "selected": raw_answer,
            }

    # ------------------------------------------------------------- 内部
    def _prepare_question_locked(self, session: Session) -> None:
        if not session.remaining:
            session.current = None
            return
        song = session.remaining.pop(0)
        duration_sec = config.DIFFICULTY_SECONDS.get(
            session.difficulty, config.DIFFICULTY_SECONDS[config.DEFAULT_DIFFICULTY]
        )
        clip = self._audio.create_clip(song.path, song.name, duration_sec)

        options: list[str] | None = None
        if session.mode == "choice":
            library = self.load_library()
            options = self._pick_distractors(song, library, 3) + [song.name]
            random.shuffle(options)

        session.current = Question(
            question_id=f"q-{session.answered_count + 1}",
            song=song,
            clip_token=clip.token,
            duration_sec=max(1, round(clip.duration_ms / 1000)),
            options=options,
        )

    def _purge_locked(self) -> None:
        now = time.time()
        stale = [
            sid
            for sid, sess in self._sessions.items()
            if now - sess.touched_at > config.SESSION_TTL_SECONDS
        ]
        for sid in stale:
            self._sessions.pop(sid, None)

    def stats(self) -> dict[str, object]:
        with self._lock:
            active = sum(1 for s in self._sessions.values() if not s.finished)
            return {
                "sessions": len(self._sessions),
                "active_sessions": active,
                "library": len(self._library),
            }


engine = GameEngine()

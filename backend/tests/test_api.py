"""后端 API 端到端测试（TestClient + 真实 ffmpeg 切片）。

运行： backend/.venv/bin/python -m pytest backend/tests -v
或：   cd backend && .venv/bin/python tests/test_api.py
"""

from __future__ import annotations

import io
import math
import struct
import sys
import tempfile
import time
import wave
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402

from app import config  # noqa: E402
from app.core.audio import AudioService  # noqa: E402
from app.core.engine import engine  # noqa: E402
from app.main import app  # noqa: E402

SMALL_LIBRARY_SIZE = 12  # 12 首足以覆盖选择题干扰项 + 10 连胜彩蛋


def _shrink_library() -> None:
    """把引擎曲库缩小到 12 首，让通关与彩蛋路径可在测试内跑完。"""
    full = engine.load_library(force=True)
    engine._library = full[:SMALL_LIBRARY_SIZE]  # type: ignore[attr-defined]
    engine._library_loaded_at = time.time()  # type: ignore[attr-defined]


def _correct_name(session_id: str) -> str:
    session = engine.get(session_id)
    assert session.current is not None
    return session.current.song.name


def test_health_and_library() -> None:
    with TestClient(app) as client:
        _shrink_library()
        response = client.get("/api/health")
        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "ok"
        assert payload["total_songs"] == SMALL_LIBRARY_SIZE


def test_full_question_flow() -> None:
    with TestClient(app) as client:
        _shrink_library()
        start = client.post("/api/game/start", json={"mode": "choice", "difficulty": "normal"})
        assert start.status_code == 200
        session = start.json()
        assert session["lives"] == 3
        assert session["total_songs"] == SMALL_LIBRARY_SIZE
        session_id = session["session_id"]

        question = client.get("/api/game/question", params={"session_id": session_id}).json()
        assert question["mode"] == "choice"
        assert len(question["options"]) == 4
        assert question["duration_sec"] == 5
        assert question["progress"] == {"current": 1, "total": SMALL_LIBRARY_SIZE}

        # 防剧透：clip_url 只含随机 token，不含歌名
        token = question["clip_url"].rsplit("/", 1)[-1]
        assert len(token) == 12 and token.isalnum()

        # 音频流 + Range 支持
        stream = client.get(question["clip_url"])
        assert stream.status_code == 200
        assert stream.headers["content-type"] == "audio/mpeg"
        assert len(stream.content) > 4096
        assert stream.headers["accept-ranges"] == "bytes"

        partial = client.get(question["clip_url"], headers={"Range": "bytes=0-1023"})
        assert partial.status_code == 206
        assert len(partial.content) == 1024
        assert partial.headers["content-range"].startswith("bytes 0-1023/")

        # 正确答案
        answer = client.post(
            "/api/game/answer",
            json={
                "session_id": session_id,
                "question_id": question["question_id"],
                "answer": _correct_name(session_id),
            },
        )
        assert answer.status_code == 200
        result = answer.json()
        assert result["is_correct"] is True
        assert result["combo"] == 1
        assert result["score"] == 10
        assert result["is_game_over"] is False

        # 答完后引擎已预生成下一题
        nxt = client.get("/api/game/question", params={"session_id": session_id}).json()
        assert nxt["question_id"] != question["question_id"]
        assert nxt["progress"]["current"] == 2

        # 重放旧 question_id 应被拒绝
        replay = client.post(
            "/api/game/answer",
            json={
                "session_id": session_id,
                "question_id": question["question_id"],
                "answer": "随便",
            },
        )
        assert replay.status_code == 409


def test_wrong_answer_and_game_over() -> None:
    with TestClient(app) as client:
        _shrink_library()
        session_id = client.post(
            "/api/game/start", json={"mode": "input", "difficulty": "hard"}
        ).json()["session_id"]

        for expected_lives in (2, 1, 0):
            question = client.get("/api/game/question", params={"session_id": session_id}).json()
            response = client.post(
                "/api/game/answer",
                json={
                    "session_id": session_id,
                    "question_id": question["question_id"],
                    "answer": "绝对不是这首歌的名字",
                },
            ).json()
            assert response["is_correct"] is False
            assert response["lives"] == expected_lives
            assert response["combo"] == 0
        assert response["is_game_over"] is True

        # 结束后取题 → 409
        assert client.get("/api/game/question", params={"session_id": session_id}).status_code == 409


def test_reroll_keeps_progress_and_swaps_token() -> None:
    with TestClient(app) as client:
        _shrink_library()
        session_id = client.post(
            "/api/game/start", json={"mode": "choice", "difficulty": "easy"}
        ).json()["session_id"]

        first = client.get("/api/game/question", params={"session_id": session_id}).json()
        reroll = client.post("/api/game/reroll-clip", json={"session_id": session_id}).json()
        assert reroll["clip_url"] != first["clip_url"]
        assert reroll["duration_sec"] == 10

        again = client.get("/api/game/question", params={"session_id": session_id}).json()
        assert again["question_id"] == first["question_id"]  # 题目进度不变
        assert again["clip_url"] == reroll["clip_url"]

        stream = client.get(reroll["clip_url"])
        assert stream.status_code == 200 and len(stream.content) > 4096


def test_jackpot_and_completion() -> None:
    with TestClient(app) as client:
        _shrink_library()
        session_id = client.post(
            "/api/game/start", json={"mode": "choice", "difficulty": "hard"}
        ).json()["session_id"]

        rewards: list[str | None] = []
        scores: list[int] = []
        for index in range(SMALL_LIBRARY_SIZE):
            question = client.get("/api/game/question", params={"session_id": session_id}).json()
            result = client.post(
                "/api/game/answer",
                json={
                    "session_id": session_id,
                    "question_id": question["question_id"],
                    "answer": _correct_name(session_id),
                },
            ).json()
            assert result["is_correct"] is True, f"第 {index + 1} 题应判对"
            rewards.append(result["unlock_reward"])
            scores.append(result["score"])

        assert rewards[9] == "jackpot1"  # 10 连胜彩蛋
        assert rewards[0] is None and rewards[8] is None
        # score 是累计总分，逐题增量应为 10 × 当前连胜
        deltas = [scores[0]] + [scores[i] - scores[i - 1] for i in range(1, len(scores))]
        assert deltas == [10 * (i + 1) for i in range(SMALL_LIBRARY_SIZE)]
        assert scores[-1] == 10 * SMALL_LIBRARY_SIZE * (SMALL_LIBRARY_SIZE + 1) // 2
        assert result["is_completed"] is True
        assert result["is_game_over"] is False


def test_jackpot2_engine_level() -> None:
    """20 连胜彩蛋需要 20 题，短题库跑不到，这里在引擎层直接验证。"""
    _shrink_library()
    session = engine.start(mode="choice", difficulty="hard")
    session.combo = 19
    question = session.current
    assert question is not None
    result = engine.answer(session.session_id, question.question_id, question.song.name)
    assert result["unlock_reward"] == "jackpot2"
    assert result["combo"] == 20


def test_media_whitelist() -> None:
    with TestClient(app) as client:
        _shrink_library()
        win = client.get("/media/win.mp3")
        assert win.status_code == 200
        assert win.headers["content-type"] == "audio/mpeg"

        video = client.get("/media/jackpot1.mp4")
        assert video.status_code == 200
        assert video.headers["content-type"] == "video/mp4"

        # 曲库 MP3 不在白名单，无法通过 /media 直达（防剧透）
        assert client.get("/media/七里香.mp3").status_code == 404


def test_unknown_session() -> None:
    with TestClient(app) as client:
        assert client.get("/api/game/question", params={"session_id": "nope"}).status_code == 404
        assert (
            client.post(
                "/api/game/answer",
                json={"session_id": "nope", "question_id": "q-1", "answer": "x"},
            ).status_code
            == 404
        )


def test_library_dedupes_same_song_versions() -> None:
    """同名不同版本曲目应去重，且优先保留无版本标注的原版文件名。"""
    original_dir = config.MUSIC_DIR
    try:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "晴天 (Live).mp3").write_bytes(b"live")
            (root / "晴天.mp3").write_bytes(b"studio")
            (root / "七里香 [伴奏].mp3").write_bytes(b"inst")
            config.MUSIC_DIR = root
            songs = engine.load_library(force=True)
            assert [s.name for s in songs] == ["七里香", "晴天"]
            by_name = {s.name: s for s in songs}
            assert by_name["晴天"].raw_stem == "晴天"
    finally:
        config.MUSIC_DIR = original_dir
        engine.load_library(force=True)


def test_clip_dropped_on_answer_and_expired_purged() -> None:
    """答完题应立即释放旧切片 token，且创建新切片会顺带清理过期条目。"""
    with TestClient(app) as client:
        _shrink_library()
        session_id = client.post(
            "/api/game/start", json={"mode": "choice", "difficulty": "hard"}
        ).json()["session_id"]
        question = client.get("/api/game/question", params={"session_id": session_id}).json()
        token = question["clip_url"].rsplit("/", 1)[-1]
        assert client.get(question["clip_url"]).status_code == 200

        client.post(
            "/api/game/answer",
            json={
                "session_id": session_id,
                "question_id": question["question_id"],
                "answer": _correct_name(session_id),
            },
        )
        assert client.get(f"/api/audio/stream/{token}").status_code == 404

    svc = AudioService(ttl_seconds=0, max_entries=10)
    sample = next(config.MUSIC_DIR.glob("*.mp3"))
    first = svc.create_clip(sample, sample.stem, 2)
    time.sleep(0.02)
    second = svc.create_clip(sample, sample.stem, 2)
    assert first.token != second.token
    assert len(svc._clips) == 1  # type: ignore[attr-defined]


def _write_sine_wav(path: Path, amplitude: float, duration_sec: float = 3.0) -> None:
    sample_rate = 44100
    frames = int(sample_rate * duration_sec)
    buf = bytearray()
    for index in range(frames):
        sample = int(32767 * amplitude * math.sin(2 * math.pi * 440.0 * index / sample_rate))
        buf.extend(struct.pack("<hh", sample, sample))
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2)
        wf.setsampwidth(2)
        wf.setframerate(sample_rate)
        wf.writeframes(bytes(buf))


def test_clip_loudness_normalized() -> None:
    """响度差异巨大的音频切片后应被归一化到相近音量。"""
    from pydub import AudioSegment

    svc = AudioService()
    with tempfile.TemporaryDirectory() as tmp:
        quiet_wav = Path(tmp) / "quiet.wav"
        loud_wav = Path(tmp) / "loud.wav"
        # 振幅差 8 倍（约 18 dB 落差）
        _write_sine_wav(quiet_wav, amplitude=0.06)
        _write_sine_wav(loud_wav, amplitude=0.48)

        quiet_mp3 = svc._render(quiet_wav, 0, 3000)  # type: ignore[attr-defined]
        loud_mp3 = svc._render(loud_wav, 0, 3000)  # type: ignore[attr-defined]

        quiet_dbfs = AudioSegment.from_file(io.BytesIO(quiet_mp3), format="mp3").dBFS
        loud_dbfs = AudioSegment.from_file(io.BytesIO(loud_mp3), format="mp3").dBFS
        assert abs(quiet_dbfs - loud_dbfs) < 3.0, f"响度未收敛：{quiet_dbfs:.2f} vs {loud_dbfs:.2f}"


def _run_standalone() -> int:
    tests = [
        test_health_and_library,
        test_full_question_flow,
        test_wrong_answer_and_game_over,
        test_reroll_keeps_progress_and_swaps_token,
        test_jackpot_and_completion,
        test_jackpot2_engine_level,
        test_media_whitelist,
        test_unknown_session,
        test_library_dedupes_same_song_versions,
        test_clip_dropped_on_answer_and_expired_purged,
        test_clip_loudness_normalized,
    ]
    failed = 0
    for test in tests:
        try:
            test()
            print(f"[PASS] {test.__name__}")
        except Exception as exc:  # noqa: BLE001
            failed += 1
            print(f"[FAIL] {test.__name__}: {type(exc).__name__}: {exc}")
    print(f"\n{len(tests) - failed}/{len(tests)} 项通过")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(_run_standalone())

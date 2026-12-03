"""matcher 判题流水线单元测试。

直接运行：  backend/.venv/bin/python backend/tests/test_matcher.py
也兼容 pytest： pytest backend/tests/test_matcher.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.matcher import (  # noqa: E402
    full_pinyin,
    initial_pinyin,
    is_answer_correct,
    judge_reason,
    normalize_text,
    strip_noise,
)

# (用户输入, 正确答案, 期望判定, 期望命中的级别)
CASES: list[tuple[str, str, bool, str]] = [
    # 1. 汉字完全匹配
    ("晴天", "晴天", True, "exact"),
    ("晴天 ", "晴天", True, "exact"),
    ("  晴天  ", "晴天", True, "exact"),
    ("七里香", "七里香", True, "exact"),
    # 2. 拼音全拼
    ("qilixiang", "七里香", True, "pinyin"),
    ("qingtian", "晴天", True, "pinyin"),
    ("yifuzhiming", "以父之名", True, "pinyin"),
    ("JIAN DAnAI", "简单爱", True, "pinyin"),
    # 3. 首字母简拼
    ("qlx", "七里香", True, "initials"),
    ("yfzm", "以父之名", True, "initials"),
    ("jdA", "简单爱", True, "initials"),
    ("kblk", "开不了口", True, "initials"),
    # 4. 同音汉字（规格书里的 发如血/发如雪 场景）
    ("发如血", "发如雪", True, "homophone"),
    ("东风破", "东风破", True, "exact"),
    # 5. 拼音模糊兜底
    ("qilixian", "七里香", True, "fuzzy-pinyin"),
    # 标点/空格/全角容错
    ("《七里香》", "七里香", True, "exact"),
    ("七 里 香", "七里香", True, "exact"),
    ("ＱＬＸ", "七里香", True, "initials"),
    # 带版本标注的文件名
    ("晴天", "晴天 (Live)", True, "exact"),
    # 错误答案
    ("菊花台", "七里香", False, "miss"),
    ("mingtian", "晴天", False, "miss"),
    ("abc", "七里香", False, "miss"),
    ("", "七里香", False, "empty"),
    ("   ", "七里香", False, "empty"),
]


def test_matcher_cases() -> None:
    failures: list[str] = []
    for typed, actual, expected, expected_reason in CASES:
        got = is_answer_correct(typed, actual)
        reason = judge_reason(typed, actual)
        status = "OK " if got == expected else "FAIL"
        if got != expected:
            failures.append(f"{status} 输入={typed!r} 答案={actual!r} 期望={expected} 实际={got}")
        elif reason != expected_reason:
            failures.append(f"FAIL 输入={typed!r} 命中级别={reason!r} 期望={expected_reason!r}")
    assert not failures, "\n".join(failures)


def test_pinyin_helpers() -> None:
    assert full_pinyin("七里香") == "qilixiang"
    assert initial_pinyin("七里香") == "qlx"
    assert normalize_text(" Hello, 世界! ") == "hello世界"
    assert strip_noise("晴天 (Live)") == "晴天"


def test_no_hash_prefix_issue() -> None:
    """确保 normalize_text 不会误伤中文（\\w 在 Python 里含 CJK）。"""
    assert normalize_text("以父之名") == "以父之名"


def _run_standalone() -> int:
    tests = [test_matcher_cases, test_pinyin_helpers, test_no_hash_prefix_issue]
    failed = 0
    for test in tests:
        try:
            test()
            print(f"[PASS] {test.__name__}")
        except AssertionError as exc:
            failed += 1
            print(f"[FAIL] {test.__name__}\n{exc}")
    print(f"\n{len(tests) - failed}/{len(tests)} 项通过")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(_run_standalone())

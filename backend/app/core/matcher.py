"""五级智能判题流水线（Matcher Pipeline）。

容错目标：玩家用汉字 / 全拼 / 首字母简拼 / 同音别字 / 近形错字 任意一种方式输入，都能判对。
匹配顺序（命中任意一级即通过）：
  0. 归一化（全角转半角、去空格标点、统一小写）
  1. 汉字归一化完全匹配
  2. 拼音全拼匹配（qilixiang -> 七里香）
  3. 拼音首字母简拼匹配（qlx -> 七里香）
  4. 同音汉字匹配（发如血 -> 发如雪：拼音流完全相同）
  5. 汉字编辑距离相似度兜底（长歌名的近形错字）
  6. 拼音流编辑距离兜底（qilixian ≈ qilixiang）

注：规格书原稿把 "发如血 / 发如雪" 归到第 4 级 SequenceMatcher(0.85)，
但三字串只错一字时 ratio 恒为 0.667，永远命中不了。因此这里补上真正的
同音级（拼音流等值），并把模糊级阈值收紧到 0.9 且限制长度差，避免
"mingtian" 被误判为 "晴天"（二者 ratio 高达 0.875）。
"""

from __future__ import annotations

import re
from difflib import SequenceMatcher

from pypinyin import Style, lazy_pinyin, pinyin

# 汉字近形兜底：长歌名允许个别字不同
SIMILARITY_THRESHOLD = 0.85
# 拼音流兜底：必须更严格，且长度差不超过 1，防止整字换音的误判
PINYIN_SIMILARITY_THRESHOLD = 0.9

# 全角 -> 半角（保留中文区间不动）
_FULLWIDTH_MAP = {i: i - 0xFEE0 for i in range(0xFF01, 0xFF5F)}
_FULLWIDTH_MAP[0x3000] = 0x20

# 判题时忽略的装饰性后缀（文件名里常见的版本标注）
_NOISE_PATTERNS = (
    r"\(.*?\)",
    r"（.*?）",
    r"\[.*?\]",
    r"【.*?】",
    r"\s*[-—_]\s*(live|remix|demo|伴奏|纯音乐|现场版|翻唱).*$",
)


def to_halfwidth(text: str) -> str:
    return str(text).translate(_FULLWIDTH_MAP)


def normalize_text(text: str) -> str:
    """去空格、去标点、全角转半角、统一小写。"""
    return re.sub(r"[\s\W_]+", "", to_halfwidth(text).lower())


def strip_noise(name: str) -> str:
    """去掉文件名中的版本标注，得到干净歌名（仅用于判题与展示）。"""
    cleaned = str(name)
    for pattern in _NOISE_PATTERNS:
        cleaned = re.sub(pattern, "", cleaned, flags=re.IGNORECASE)
    return cleaned.strip() or str(name).strip()


def full_pinyin(name: str) -> str:
    return "".join(lazy_pinyin(name))


def initial_pinyin(name: str) -> str:
    return "".join(item[0] for item in pinyin(name, style=Style.FIRST_LETTER))


def similarity(left: str, right: str) -> float:
    if not left or not right:
        return 0.0
    return SequenceMatcher(None, left, right).ratio()


def _has_cjk(text: str) -> bool:
    return any("\u4e00" <= ch <= "\u9fff" for ch in text)


def _pinyin_close(left: str, right: str) -> bool:
    if not left or not right:
        return False
    if abs(len(left) - len(right)) > 1:
        return False
    return similarity(left, right) >= PINYIN_SIMILARITY_THRESHOLD


def is_answer_correct(user_input: str, correct_name: str) -> bool:
    """判断题答案是否正确。"""
    return judge_reason(user_input, correct_name) not in ("empty", "miss")


def judge_reason(user_input: str, correct_name: str) -> str:
    """返回命中的判定级别，便于调试与单元测试断言。"""
    typed_clean = normalize_text(user_input)
    actual_name = strip_noise(correct_name)
    actual_clean = normalize_text(actual_name)
    if not typed_clean:
        return "empty"
    if not actual_clean:
        return "miss"

    actual_py = full_pinyin(actual_name)
    actual_initials = initial_pinyin(actual_name)

    if typed_clean == actual_clean or typed_clean == normalize_text(correct_name):
        return "exact"
    if typed_clean == actual_py:
        return "pinyin"
    if typed_clean == actual_initials:
        return "initials"
    if _has_cjk(typed_clean):
        typed_py = full_pinyin(typed_clean)
        if typed_py and typed_py == actual_py:
            return "homophone"
    if similarity(typed_clean, actual_clean) >= SIMILARITY_THRESHOLD:
        return "fuzzy-hanzi"
    if typed_clean.isascii():
        if _pinyin_close(typed_clean, actual_py):
            return "fuzzy-pinyin"
        if len(typed_clean) >= 3 and _pinyin_close(typed_clean, actual_initials):
            return "fuzzy-initials"
    return "miss"

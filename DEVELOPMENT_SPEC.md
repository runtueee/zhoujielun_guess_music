# 《周杰伦猜歌 · Jay_guess》完整需求规格与开发指导书 (PRD & Tech Spec)

> **使用说明**：本文件是《Jay_guess》项目的完整需求与开发规范，可直接作为 Prompt / 任务说明书交付给任何开发者或模型进行代码实现。
>
> **修订记录**
> * **v1.0** —— 原始需求规格。
> * **v1.1（实现回写）** —— 本项目已按本规格完成全套实现并通过验收。实现过程中发现原规格存在 **4 处技术性缺陷 + 5 类环境陷阱**（判题阈值实际失效、Python 3.13 依赖缺失、媒体目录越权暴露、macOS bash 3.2 locale 解析等），均已就地修正。文中标有 **[v1.1 修正]** 的段落已与 `backend/`、`frontend/` 实际代码逐行对齐；**发生冲突时，以代码为最终事实来源**。
> * **v1.2（视觉换肤）** —— 初版"Wordle 纯白风"实测 AI 味偏重，第三章视觉规范整体重写为 **铅字报 × 黑胶内页**，前端组件与设计 token 同步换皮（组件结构与 Pinia 逻辑零改动）。标有 **[v1.2 换肤]** 的段落为本次变更。
> * **v1.3（资产相对路径化 · 当前版本）** —— 曲库与音效素材移入项目内（`backend/music/`、`backend/assets/sfx/`），路径不再依赖项目外的老目录，全部由 `config.py` 从 `__file__` 推导；曲库音频不进版本控制，clone 后放入音频即可开玩。标有 **[v1.3 修正]** 的段落为本次变更。

---

## 一、 项目背景与重构定位

* **项目名称**：周杰伦猜歌 · 巅峰挑战版 (Jay Chou Guess Master)
* **重构目标**：将原有的单文件 Python Streamlit 脚本重构成**现代前后端分离全栈 Web 架构 (FastAPI + Vue 3 / Vite)**。
* **核心改进**：
  1. 彻底解决老版每次点击全页面重刷、后台动态转码卡顿的性能问题。
  2. 界面采用 **铅字报 × 黑胶内页** 的编辑设计语言（详见第三章）：暖纸白纸面、宋体标题、汉字编号曲目单、印泥红印章、SVG 噪声纸纹，核心播放器是一张会旋转的黑胶盘。完全不依赖任何外部图片或字体文件，质感高级、耐看、零“AI塑料感”。
  3. 填空题引入**拼音全拼与首字母简拼智能容错**，打字体验大幅提升。
  4. 音频采用**临时令牌流式分发（Token-based stream）**，防止玩家在网络控制台抓包提前看到歌名剧透。
* **实现状态**：✅ 已全量交付并通过验收，见第八章验收记录。

---

## 二、 技术栈与本地运行环境

* **后端**：Python 3.13 + **FastAPI** + Uvicorn + Pydantic v2
* **音频与判题核心**：`pydub` / **ffmpeg 直出**（切片）+ `pypinyin`（拼音与首字母匹配）+ `difflib.SequenceMatcher`
* **前端**：**Vue 3 (Composition API / `<script setup>`)** + **Vite 5** + **Tailwind CSS 3** + **Pinia 2** + TypeScript
* **本地依赖与工具**（本机已就绪）：
  * Node.js: `v24.16.0`（位于 `~/.nvm/versions/node/v24.16.0`，**不在默认 PATH 中**），npm: `11.13.0`
  * Python: `3.13.12`（`${HOME}/miniconda3/bin/python3.13`）
  * FFmpeg / FFprobe: `${HOME}/miniconda3/bin/ffmpeg`、`ffprobe`（PATH 优先，其次按常见安装位置兜底）
* **媒体资产路径**（**[v1.3 修正] 已由「读取项目外老目录」改为项目内相对路径**，全部从 `config.py` 的 `__file__` 推导）：
  * 曲库目录 (152 首 MP3): `backend/music/`（文件名即答案，音频被 `.gitignore` 排除）
  * 音效文件: `backend/assets/sfx/win.mp3`, `lose.mp3`
  * 连胜视频: `backend/assets/sfx/jackpot1.mp4`, `jackpot2.mp4`
  * 优先级：`JAY_MUSIC_DIR` / `JAY_SFX_DIR` 环境变量 > 项目内目录 > 历史遗留目录兜底

### **[v1.1 修正] 依赖与环境要点**

1. **`audioop` 已在 Python 3.13 被移除（PEP 594）**，`pydub` 会直接 `ImportError`。`requirements.txt` 必须包含条件依赖：
   ```text
   audioop-lts>=0.2.1; python_version >= "3.13"
   ```
2. **切片主路径改为 ffmpeg 直出**：`ffmpeg -ss … -t … -i 歌曲 -vn -ac 2 -ar 44100 -b:a 128k -f mp3 pipe:1`，直接拿字节流（比 pydub 全量解码整首歌快一个数量级）；`pydub` 保留为无 ffmpeg CLI 时的兜底实现，**二者产出的都是 128kbps MP3**。
3. 歌曲时长用 **ffprobe** 探测并缓存（`format=duration`），避免 pydub 为取长度而解码全曲。
4. `pydub` 在导入阶段会通过 PATH 查找 ffmpeg，因此启动时需先把 ffmpeg 所在目录注入 `PATH`，否则会打印 `RuntimeWarning`。
5. Node 不在默认 PATH 时，启动脚本需自动探测 `~/.nvm/versions/node/*/bin`。

---

## 三、 视觉风格规范 (铅字报 × 黑胶内页)

> **核心原则：纯代码绘制（含纸纹与唱片），不引入任何位图素材；排版先行，色彩只做三件事。**
>
> **[v1.2 换肤]** 初版按"纽约时报 Wordle 纯白风"落地后实测 **AI 味偏重**。复盘发现问题不在配色，而在于决策全部取了安全默认值：一切居中、等距留白、层级只靠字号、emoji 当图标、系统字体从标题用到脚注。v1.2 换成 **铅字报（Editorial / Letterpress）骨架 + 黑胶（Vinyl）核心组件**：衬线标题立骨、暖纸白纸面、印泥红与琥珀金各只做一件事。设计方向比对样张见 `docs/redesign/directions.html`。

1. **色彩体系（三色纪律）**：
   * **纸面**：暖纸白 `#FBF9F3` 为底，`#F4F1E8` 次级、`#EFEBDF` 三级。**不再使用纯白 `#ffffff`**——纯白是屏幕色，暖白才是纸。
   * **墨**：`#16151A` 主字与主线条，`#3A3841` 次级墨，`#6E6A61` 暖灰注释，`#9C9689` 最弱。
   * **规则线**：`#D9D2C2` 细线（行分割、虚线），`#16151A` 重线（报头双线）。
   * **印泥红 `#A8341C`**：只用于强调（眉标、编号、印章、错误）。
   * **琥珀金 `#D8A94C`**：只用于黑胶标签与播放进度。
   * 全部落进 `tailwind.config.js` 的 `theme.extend.colors`；组件内不写裸色值（SVG 属性除外）。
2. **字体（去 AI 味的最大杠杆）**：
   * **标题 / 曲目名** —— 宋体栈：`"Songti SC", "Source Han Serif SC", "Noto Serif SC", Georgia, serif`（`font-serif`）。
   * **UI / 正文** —— 黑体栈：`"Hiragino Sans GB", "PingFang SC", -apple-system, sans-serif`（`font-sans`）。
   * **数字 / 编号** —— 窄体栈：`"Avenir Next Condensed", "SF Mono", ui-monospace`（`font-num`）。
   * 三条栈不得混用错配。跨设备完全一致的升级项是自托管**思源宋体**（免费开源可商用）。
3. **排版语汇**：
   * **双规则线**（`.rule-double`）= 3px 粗线 + 1px 细线，印刷品的签名动作，用于报头与弹窗分隔。
   * **报刊层级**：眉标（`.kicker`，11px / 字距 .3em / 印泥红）→ 主标（`.headline`，宋体 Black 30–34px / 行高 1.24）→ 副标（`.label-sm`）。
   * **字距**：中文小标题用 `.18em–.3em` 拉散，中文正文不拉；数字一律 `tabular-nums`。
   * **不止居中**：开始面板为左对齐大字标题 + 通栏列表，仅播放器与状态行居中。
4. **核心中央组件：黑胶盘播放器 (Vinyl Player)**：
   * 直径 158px，`viewBox="0 0 152 152"`，`drop-shadow` 让盘脱离纸面。
   * **盘体** = 径向渐变（左上高光 `#3C3C43` → `#08080A`）+ 7 圈极细同心纹（白 5.5%）。
   * **旋转层**：同心纹 + 沿 `r=56` 圆周的环形文字（`textPath`：`JAY CHOU · SIDE A · JAY GUESS ·`）+ `r=60` 处的偏心金点。播放时 `spinDisc 6s linear infinite`，暂停用 `animation-play-state: paused` 停在当前角度。**同心圆单独转是看不出来的，环形文字与偏心点才是转速的视觉证据。**
   * **进度环（静止）**：`r=72`、金 `#D8A94C`、`stroke-width 1.6`、`stroke-linecap: round`、`rotate(-90 76 76)` 使起点在 12 点方向顺时针走满；`stroke-dasharray = 2π×72`，`stroke-dashoffset = C × (1 − progress)`。
   * **中心标签（静止）**：金圆 `r=25` + `TRACK` 小字 + 当前题号（补零两位，无题号显示 `♪`）+ 中心孔。
   * 盘下方状态行 = SVG 播放/暂停小图标 + 「点击试听 / 正在播放」+ 片段秒数；再下方 `※ 听不清？换一段音频 ※`。
5. **答题卡视觉**：
   * **选择题＝曲目单**：每行「汉字编号（一/二/三/四，印泥红）+ 宋体歌名」，行间 `1px dashed` 暖灰线，外框无边框。Hover 时左内边距 4→12px 并加深底色，制造"被抽出的卡片"手感。
   * **判定态**：正确行 → 墨底白字 + 金编号 + 白勾；误选行 → 印泥红底白字 + 白叉；其余行淡化至 45%。
   * **填空题＝稿纸填空**：只有一条 `border-bottom` 下划线（默认墨色 45%，聚焦转印泥红），宋体 24px 粗体居中，回车提交。**绝不使用下拉联想。**
6. **反馈与结算**：
   * 反馈卡 `1.5px` 边框（对 = 墨色 / 错 = 印泥红），左上眉标 `Answer` / `Missed`，右上角**朱文方印**：44px 方框 + 宋体「对」/「错」+ `rotate(-8deg)`，入场用 `stamp` 关键帧（1.45 倍缩放回弹）。
   * 结算与彩蛋弹窗沿用同一语言：眉标 + 宋体黑标题 + 双规则线 + 数据行（宋体标签 / 窄体数字）+ 墨底通栏按钮。
7. **HUD**：单行三栏 —— 左生命（印泥红实心心形，失血后空心 + 裂纹线）、中「连胜 ×N」（`≥2` 转印泥红并触发 `stamp`）、右「总分 分 | 当前/总数」。分隔符用 `#D9D2C2` 竖线，不用圆点。
8. **纸纹、禁用态与图标**：
   * 全屏纸纹用 **SVG feTurbulence 分形噪声**（`body::before`、`opacity .05`、`mix-blend-mode: multiply`）——**零图片文件**，但纯色块变成有颗粒的纸。
   * 主按钮禁用态为**描边灰字**，不是半透明灰块；聚焦环 1.5px 墨色；选中文字底色为印泥红。
   * **全局禁用 emoji**：所有图标位一律 1.25–1.6px 描边 SVG；音效开关写成描边按钮「音效 开 / 音效 关」。
   * 文案中**不使用 `·` 间隔符**（黑胶盘上的英文刻字除外），中文一律用顿号或逗号。
9. **[v1.2.1 布局约束] 单屏不滚动**：
   * 根容器 `h-screen h-[100dvh] overflow-hidden`，**整个页面永不出现纵向滚动**。
   * 纵向空间分配：`报头(shrink-0) → HUD(shrink-0) → 播放器(shrink-0) → 答题区(flex-1 min-h-0 overflow-y-auto) → 反馈条(shrink-0)`。
   * **答题反馈条钉死在底部**：答对/答错后「下一题」永远在视口内，玩家不需要下滑。只有答题区在极端小屏时才允许内部滚动。
   * 播放器盘径用 `clamp(124px, 18vh, 158px)` 随视口高度收缩，保证小屏也放得下。
   * 报头工具按钮必须醒目可辨：**音效**按钮用印泥红描边 + 8% 红底（关闭时转灰），**重新开始**用墨色描边 + hover 反色；规格 11px / 字距 .14em / 内边距 3.5×1.5px。
   * **验收基线**：1440×900、1440×780、1280×700、390×844 四种视口下 `scrollHeight ≤ innerHeight`，且「下一题」按钮底边始终小于视口高度。

---

## 四、 核心业务逻辑与判题算法

### 1. 游戏规则与抽题去重
* **曲库加载**：服务启动时扫描曲库目录中的全部音频文件（歌名直接取去除后缀的文件名，如 `晴天`）。**[v1.1 补充]** 文件名中的版本标注（`(Live)`、`[伴奏]` 等）在判题与展示时会被剥离。
* **伪随机去重抽样**：每轮新游戏将全部曲目打乱成洗牌队列（`remaining`）。每次出题从队列中 `pop()` 1 首存入当前题目（`current`）。在整轮 152 题未完全出完前绝不重复。
* **生命值机制**：初始 3 点生命值。答错扣 1 点，并重置当前连胜（Combo 清零）。当生命值为 0 时触发 `Game Over` 结算。
* **计分机制**：`单题得分 = 10 × combo_count`（**先累加 Combo，再结算得分**：首题答对得 10 分，连对第二题得 20 分，第三题得 30 分）。
  * **[v1.1 修正] 语义澄清（重要）**：接口响应中的 `score` 字段是**累计总分**，不是本题得分。连对 3 题的 `score` 序列为 `10 → 30 → 60`。前端如需展示「本题 +N 分」，用 `10 × combo` 自行计算。
* **进度语义**：`progress.current = 已挑战题数 + 1`（即"当前正在答的是第几题"），答错同样计入进度。
* **重抽切片**：点击“换一段音频”时，仅重新随机选取当前歌曲的起止毫秒并重新切片，**不消耗题目进度**；旧 token 立即失效。
* **[v1.1 补充] 幂等与防重放**：每次作答必须携带当前 `question_id`，与后端会话不匹配时返回 `409`（防止双击/脚本重放刷分）。
* **[v1.1 补充] 预生成下一题**：作答完成后，后端在同一把锁内**立即预生成下一题**，前端点「下一题」时只是一次 GET，无抽题与切片等待。

### 2. 五级智能判题流水线 (Matcher Pipeline)

解决玩家输入拼音、同音错别字、标点空格导致的挫败感。匹配规则按顺序匹配，命中任意一项即判为正确。

> **[v1.1 修正] 原规格的致命缺陷**
>
> 原文第 4 级注释声称 `SequenceMatcher(...).ratio() >= 0.85` 能命中「发如血 vs 发如雪」——**这是错误的**。三字串只错一字时 ratio 恒为 `2/3 ≈ 0.667`，该分支**永远不可能命中**；而同一个 0.85 阈值又会把 `mingtian` 误判为 `晴天`（ratio 高达 0.875，属于跨字换音的完全不同输入）。即**同一个阈值同时存在"该放的没放进来"和"不该放的全放进来了"两个方向的错误**。
>
> 修正方案：**新增同音汉字级**（把玩家输入也转成拼音流再比较，`发如血 → faruxue == 发如雪` 天然成立），同时把**拼音流模糊级的阈值收紧到 0.9 且限制长度差 ≤ 1**（`qilixian → 七里香` 仍命中，`mingtian → 晴天` 被正确拒绝）。

```python
import re
from difflib import SequenceMatcher
from pypinyin import lazy_pinyin, pinyin, Style

SIMILARITY_THRESHOLD = 0.85          # 汉字近形兜底（长歌名允许个别字不同）
PINYIN_SIMILARITY_THRESHOLD = 0.9    # 拼音流兜底（必须更严，且限制长度差）

_FULLWIDTH_MAP = {i: i - 0xFEE0 for i in range(0xFF01, 0xFF5F)}
_FULLWIDTH_MAP[0x3000] = 0x20


def normalize_text(text: str) -> str:
    """去空格、去标点、全角转半角、统一小写（\\w 在 Python 中含 CJK，中文不会被误伤）"""
    return re.sub(r"[\s\W_]+", "", str(text).translate(_FULLWIDTH_MAP).lower())


def _has_cjk(text: str) -> bool:
    return any("\u4e00" <= ch <= "\u9fff" for ch in text)


def _pinyin_close(left: str, right: str) -> bool:
    if abs(len(left) - len(right)) > 1:
        return False
    return SequenceMatcher(None, left, right).ratio() >= PINYIN_SIMILARITY_THRESHOLD


def is_answer_correct(user_input: str, correct_name: str) -> bool:
    typed = normalize_text(user_input)
    name = strip_noise(correct_name)          # 剥离 (Live) 等标注
    actual = normalize_text(name)
    if not typed or not actual:
        return False

    # 1. 汉字归一化完全匹配（"晴天" == "晴天"）
    if typed == actual or typed == normalize_text(correct_name):
        return True

    actual_py = "".join(lazy_pinyin(name))
    actual_initials = "".join(i[0] for i in pinyin(name, style=Style.FIRST_LETTER))

    # 2. 拼音全拼匹配（"qilixiang" → 七里香）
    if typed == actual_py:
        return True
    # 3. 拼音首字母简拼匹配（"qlx" → 七里香，"yfzm" → 以父之名）
    if typed == actual_initials:
        return True
    # 4. 【v1.1 新增】同音汉字匹配（"发如血" → 发如雪：拼音流完全相同）
    if _has_cjk(typed) and "".join(lazy_pinyin(typed)) == actual_py:
        return True
    # 5. 汉字编辑距离相似度兜底（仅对长歌名的近形错字生效：2 字需全同，3 字需 ≥0.67 达不到）
    if SequenceMatcher(None, typed, actual).ratio() >= SIMILARITY_THRESHOLD:
        return True
    # 6. 【v1.1 收紧】拼音流编辑距离兜底（少打/多打一两个字母）
    if typed.isascii():
        if _pinyin_close(typed, actual_py):
            return True
        if len(typed) >= 3 and _pinyin_close(typed, actual_initials):
            return True
    return False
```

**必须通过的单测用例**（节选；完整 24 条含命中级别断言，见 `backend/tests/test_matcher.py`）：

| 用户输入 | 正确答案 | 期望 | 命中级别 |
| :--- | :--- | :--- | :--- |
| `七里香` / `《七里香》` / `七 里 香` | 七里香 | ✅ | exact |
| `qilixiang` / `yifuzhiming` | 七里香 / 以父之名 | ✅ | pinyin |
| `qlx` / `yfzm` / `kblk` | 七里香 / 以父之名 / 开不了口 | ✅ | initials |
| `发如血` | 发如雪 | ✅ | **homophone** |
| `qilixian` | 七里香 | ✅ | fuzzy-pinyin |
| `晴天` | 晴天 (Live) | ✅ | exact |
| `mingtian` | 晴天 | ❌ | miss |
| `菊花台` | 七里香 | ❌ | miss |
| 空串 / 纯空格 | 七里香 | ❌ | empty |

> 注：`开不了口` 的简拼是 `kblk`（"了"读 liǎo），不是 `kbkh`——写测试前先确认多音字取值。

### 3. 音频防剧透分发 (Token-based Audio Stream)
* 生成当前题目时，后端生成一个随机字符串作为音频令牌（`clip_token = uuid.uuid4().hex[:12]`）。
* 内存映射中保存 `clip_token -> Clip(song, start_ms, duration_ms, mp3_bytes)`，带 **TTL（30 分钟）+ LRU（上限 256 条）** 淘汰。
* 前端通过 `/api/audio/stream/{clip_token}` 请求音频流，支持 **HTTP Range（206 Partial Content）**。
* **好处**：前端网络请求完全看不到歌名，彻底杜绝 F12 抓包剧透。
* **[v1.1 修正] 音效与彩蛋视频绝不能整目录挂载曲库**：若把 `backend/music/` 整体挂成静态目录，152 首歌名会通过 `/media/晴天.mp3` 全部暴露，防剧透设计当场归零。必须使用**白名单路由**逐一放行 `win.mp3`、`lose.mp3`、`jackpot1.mp4`、`jackpot2.mp4` 这 4 个无剧透价值的文件。
* 切片随机取片段时**尾部留 800ms 余量**，避开歌曲淡出静音；歌曲本身短于切片长度时取整段。

### 4. 连胜奖励与音效
* **答对/答错音效**：答对播放 `win.mp3`，答错播放 `lose.mp3`（纯前端 HTML5 Audio 实例播放，每次新建实例避免上一声被截断；被浏览器自动播放策略拦截时静默失败）。
* **10 / 20 连胜彩蛋**：当玩家达成 10 连胜时，弹出模态框自动播放 `jackpot1.mp4`；达成 20 连胜时播放 `jackpot2.mp4`。玩家点击“继续挑战”后进入下一题。
* **[v1.1 补充]** 彩蛋弹窗优先级**高于**答题反馈条：解锁时先弹视频，关闭后再显示本题对错反馈。自动播放若被拦截（`play()` reject），降级为显示 `controls` 让玩家手动点播。

---

## 五、 后端 RESTful API 契约设计

> 所有字段以 `backend/app/schemas/game.py` 为准。错误码约定：`404` 会话不存在/已过期；`409` 会话已结束、题目过期或重复提交；`503` 曲库为空。

### 1. `POST /api/game/start`
* **功能**：开始新局或重置游戏。
* **请求体**：
  ```json
  { "mode": "choice", "difficulty": "normal" }
  ```
  `mode`: `"choice"` 选择题 / `"input"` 填空题；`difficulty`: `"easy"` 10s / `"normal"` 5s / `"hard"` 2s。
* **响应体**：
  ```json
  {
    "session_id": "65f6159d6c3444debcc8cd98b06c835c",
    "total_songs": 152, "lives": 3, "score": 0, "combo": 0, "max_combo": 0,
    "mode": "choice", "difficulty": "normal"
  }
  ```
  **[v1.1 修正]** 补充 `max_combo` / `mode` / `difficulty` 字段（前端需据此渲染 HUD 与题面模式）。

### 2. `GET /api/game/question?session_id={id}`
* **功能**：获取当前待答题目。
* **响应体**：
  ```json
  {
    "question_id": "q-1",
    "clip_url": "/api/audio/stream/10c59ba165aa",
    "duration_sec": 5,
    "mode": "choice",
    "options": ["东风破", "阳光宅男", "扯", "听妈妈的话"],
    "progress": { "current": 1, "total": 152 },
    "lives": 3, "score": 0, "combo": 0, "max_combo": 0,
    "difficulty": "normal"
  }
  ```
  `options` **仅在 `choice` 模式返回**（4 项，含 1 个正确项）；`question_id` 形如 `q-{已挑战数+1}`。

### 3. `POST /api/game/answer`
* **请求体**：
  ```json
  { "session_id": "…", "question_id": "q-1", "answer": "七里香" }
  ```
* **响应体**：
  ```json
  {
    "is_correct": true,
    "correct_name": "七里香",
    "score": 10,
    "combo": 1, "max_combo": 1, "lives": 3,
    "is_game_over": false,
    "is_completed": false,
    "unlock_reward": null,
    "selected": "七里香"
  }
  ```
  **[v1.1 修正]** `score` 为**累计总分**；新增 `selected`（回显玩家答案，供反馈条展示）；`unlock_reward` 取值 `"jackpot1"`（10 连胜）/ `"jackpot2"`（20 连胜）/ `null`。

### 4. `POST /api/game/reroll-clip`
* **请求体**：`{ "session_id": "…" }`
* **响应体**：
  ```json
  { "clip_url": "/api/audio/stream/新token", "duration_sec": 5 }
  ```
  **[v1.1 修正]** 补充 `duration_sec`（重抽后切片时长可能因歌曲剩余长度变化，前端需同步环形进度总长）。

### 5. `GET /api/audio/stream/{token}`
* **功能**：音频流接口，返回 `audio/mpeg` 二进制流（HTTP `200`，带 `Range` 头时返回 `206 Partial Content`）。
* 响应头必须包含 `Accept-Ranges: bytes`、`Content-Length`、`Cache-Control: no-store`；区间越界返回 `416`。

### 6. **[v1.1 新增]** `GET /media/{name}`
* **功能**：白名单分发音效与彩蛋视频（`win.mp3` / `lose.mp3` / `jackpot1.mp4` / `jackpot2.mp4`），同样支持 Range（视频拖动进度条必需）。
* 非白名单文件一律 `404`。

### 7. **[v1.1 新增]** 辅助接口
* `GET /api/health` → `{ status, total_songs, ffmpeg, detail{ music_dir, music_dir_exists, music_dir_bundled, sfx_dir, sfx_dir_bundled, ffmpeg, ffprobe, frontend_dist, frontend_dist_exists, audio{clips,duration_entries,backend}, engine{sessions,active_sessions,library} } }`，用于启动自检与排障。
* `GET /api/game/stats` → 引擎运行状态（调试用）。
* `GET /api/songs/preview?limit=10` → 曲库抽样（**仅调试用**，正式玩法绝不暴露歌名）。
* `POST /api/game/restart` → 等价于 `start`（兼容架构文档中的旧契约）。

---

## 六、 前端工程架构与组件设计

```text
frontend/
├── index.html                 # 含内联 data-URI SVG favicon（0 外部图片，避免 /favicon.ico 404）
├── package.json
├── vite.config.ts             # /api 与 /media 代理到后端（JAY_BACKEND 可覆盖）
├── tailwind.config.js         # 铅字报调色板 + 三套字体栈 + 关键帧动画
├── postcss.config.js
├── tsconfig.json
└── src/
    ├── main.ts
    ├── style.css              # @layer base/components：tile / btn-solid / seg 等原子类
    ├── env.d.ts
    ├── api.ts                 # 后端契约封装 + 统一错误处理
    ├── App.vue                # 顶层布局：开始面板（模式/难度）、游戏面板、弹窗挂载
    ├── stores/
    │   └── gameStore.ts       # Pinia：API 对接、生命值、分数、播放状态、音效触发
    └── components/
        ├── HeaderBar.vue      # 顶栏：生命值(心形)、Combo、积分展示
        ├── CircularPlayer.vue # 核心：SVG 环形进度条大播放键 + "换一段"按钮
        ├── ChoiceBoard.vue    # 选择题面板：4 个垂直大条块按钮（数字键 1–4）
        ├── InputBoard.vue     # 填空题面板：大号文本框 + 回车提交
        ├── ResultFeedback.vue # 答题后反馈：绿色/红色状态、正确歌名公示、"下一题"大按钮
        ├── RewardModal.vue    # 10/20 连胜全屏/居中视频弹窗
        └── GameOverModal.vue  # 生命值耗尽 / 通关结算弹窗 (重新开始)
```

**[v1.1 补充] 前端状态机**：`idle → loading → answering → revealed →（finished）`。`revealed` 时展示 `ResultFeedback`，点「下一题」触发一次 `GET question` 回到 `answering`；`finished` 由 `is_game_over || is_completed` 触发并拉起结算弹窗。换题、重开、卸载均需销毁播放器实例，避免音频串台。

---

## 七、 目标项目工程结构规划

实际落地结构（项目根；所有资产路径由 `config.py` 从 `__file__` 推导，无硬编码）：

```text
Jay_guess/
├── DEVELOPMENT_SPEC.md          # 本规格说明书（v1.3）
├── ARCHITECTURE_DESIGN.md       # 架构设计方案
├── README.md                    # 工程说明、API 契约、界面预览
├── start.sh                     # 一键启动（dev / --build / --backend / --test）
├── .gitignore
├── docs/screenshots/            # 浏览器验收截图（9 张：开始/播放器/答题/反馈/填空/彩蛋/结算/移动端/700px）
├── backend/
│   ├── requirements.txt         # fastapi, uvicorn, pydantic, pydub, pypinyin, audioop-lts
│   ├── run.py                   # uvicorn 启动入口（--host/--port/--reload）
│   ├── .venv/                   # 自动创建的虚拟环境（gitignore）
│   ├── music/                   # 曲库：文件名即答案（音频 gitignore，仅保留 README）
│   ├── assets/sfx/              # win/lose.mp3 + jackpot1/2.mp4（白名单素材，随仓库分发）
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py              # FastAPI 实例 / CORS / lifespan / 前端 dist 托管
│   │   ├── config.py            # 路径、难度秒数、TTL、彩蛋触发点、ffmpeg 探测
│   │   ├── core/
│   │   │   ├── matcher.py       # 五级（实为七分支）判题流水线
│   │   │   ├── engine.py        # 会话、洗牌抽题、生命值/连胜/计分状态机
│   │   │   ├── audio.py         # ffmpeg 切片 + token 映射 + LRU/TTL 缓存
│   │   │   └── http_range.py    # HTTP Range（206 / 416）分段响应
│   │   ├── routers/
│   │   │   ├── game_api.py      # /api/game/*
│   │   │   └── audio_api.py     # /api/audio/stream/{token}、/media/{name}
│   │   └── schemas/
│   │       └── game.py          # Pydantic 请求/响应模型
│   └── tests/
│       ├── test_matcher.py      # 判题单测（24 条用例 + 拼音辅助函数）
│       └── test_api.py          # API 端到端（8 项：流程/扣命/重抽/彩蛋/通关/白名单）
└── frontend/                    # 见第六章
```

---

## 八、 实施步骤与验收记录

### 实施步骤（原规划）
1. **第一步（后端与测试）**：写 `requirements.txt` → 写 `matcher.py` 并用单测验证 `qlx`/`qilixiang`/`发如血` → 写 `audio.py`、`engine.py` 与 FastAPI 接口 → 确认 `/docs` 完好。
2. **第二步（前端极简 Wordle 界面）**：Vite 初始化 Vue 3 + Tailwind → 纯白高对比主题 + `CircularPlayer.vue` → 双模式切换、答题反馈、音效、连胜彩蛋 → 对接 API。*（本条为当时原规划；视觉方案已在 v1.2 换肤为铅字报 × 黑胶内页，以第三章为准）*
3. **第三步（启动脚本与验收）**：根目录 `start.sh`，单命令同时启动前后端。

### 验收记录（v1.1 实际执行结果）

**后端自动化测试：11/11 全绿**

```
backend/.venv/bin/python tests/test_matcher.py   → 3/3 项通过（含 24 条判题用例）
backend/.venv/bin/python tests/test_api.py       → 8/8 项通过
```

覆盖：曲库加载 152 首、开局契约、`options` 四选一、防剧透 token 形态、音频流 200/206 与区间字节数、答对加分与 Combo、答错扣命至 Game Over、重抽不消耗进度、10 连胜彩蛋、20 连胜彩蛋（引擎层）、12 题全对通关与累计得分公式、媒体白名单 404、无效会话 404/409。

**浏览器端到端（真实 Chrome 驱动完整流程）**

* 开发模式（Vite 5173）与单端口模式（FastAPI 8000）**均零控制台错误、零失败请求**。
* 环形进度实测：400ms→4.1%、1200ms→20.1%、2500ms→46.1%、4200ms→80.4%、播放结束→复位 0%。
* 切片实测时长 5.04 秒，音效与彩蛋视频均返回 206。
* 彩蛋弹窗、通关结算、阵亡结算、填空反馈链路均正常。
* 截图归档：`docs/screenshots/`（开始面板 / 环形播放器 / 答题反馈 / 填空题 / 连胜彩蛋 / 通关结算）。

**一键启动**

* `./start.sh`：依赖自愈 → 后端 8000 + 前端 5173 → 打印双入口。
* `SIGINT`（Ctrl+C）后 **8000 与 5173 均干净释放，无残留 uvicorn / vite 进程**。

---

## 九、 已知陷阱与规避清单 **[v1.1 新增]**

实现过程中真实踩到并修复的问题，按踩坑顺序记录：

1. **macOS bash 3.2 + UTF-8 locale 吞字符**
   `$dir（152 首）` 中的全角括号首字节会被并入变量名，`set -u` 下直接报 `dir?: unbound variable`（C locale 下不复现，极难排查）。
   **规避**：shell 脚本内所有变量引用一律写 `${var}`；空数组遍历用 `[[ ${#arr[@]} -gt 0 ]]` 守卫（bash 3.2 下 `"${arr[@]}"` 遇空数组同样会炸）。

2. **Python 3.13 移除 `audioop`** → `pydub` 导入即崩。**规避**：`audioop-lts; python_version >= "3.13"`。

3. **静态目录挂载导致歌名泄漏** → `/media/总/晴天.mp3` 可直连。**规避**：白名单路由，只放行 4 个无剧透文件。

4. **判题阈值双向失效**（见 4.2 详解）→ 新增同音级 + 收紧拼音模糊级。

5. **`/favicon.ico` 404 噪音**（Vite dev 下必然出现）→ 在 `index.html` 内联 `data:image/svg+xml` favicon，同时满足"0 外部图片依赖"。

6. **`score` 被误当成单题得分** → 测试断言必须用**逐题增量**校验，直接断言 `[10, 20, 30]` 会失败（实际是 `[10, 30, 60]`）。

7. **`TestClient` 的 lifespan 会覆盖测试注入的小曲库** → 缩小曲库必须在 `with TestClient(app)` 内部执行，否则被测回 152 首。

8. **前端 `dist` 与后端启动顺序**：`main.py` 在 import 时判断 `frontend/dist` 是否存在，故必须先构建再启动后端（`./start.sh --build` 已按此编排）。

9. **重抽后的 URL 去重**：同一 token 复用会因 URL 不变导致浏览器不回源。前端重抽时附加 `?t=Date.now()` 时间戳（后端忽略该参数）。

# 周杰伦猜歌 · Jay_guess

把原来的单文件 Streamlit 脚本重构成 **FastAPI + Vue 3** 的前后端分离全栈应用：无整页刷新、无动态转码卡顿，界面走 **铅字报 × 黑胶内页** 的编辑设计语言（暖纸白纸面、宋体标题立骨、汉字编号曲目单、印泥红印章，核心是一张纯 SVG 画出来的会转的黑胶盘）。

---

## 快速开始

```bash
cd Jay_guess
./start.sh
```

脚本会自动探测 Python / Node（含 nvm）/ ffmpeg、按需装依赖、拉起前后端，然后打印入口地址：

```
▸ 游戏入口  http://127.0.0.1:5173
▸ 接口文档  http://127.0.0.1:8000/docs
```

> **曲库请自行放置**：仓库不含音频（567MB 且属版权内容），把 MP3 丢进 `backend/music/` 即可，文件名就是答案，无需改任何配置。详见 [backend/music/README.md](backend/music/README.md)。

| 命令 | 作用 |
| :--- | :--- |
| `./start.sh` | 开发模式：后端 8000 + 前端 5173（Vite HMR） |
| `./start.sh --build` | 构建前端静态产物，由 FastAPI 在 **8000 单端口**托管 |
| `./start.sh --backend` | 只启动后端 API |
| `./start.sh --test` | 判题单测 + 后端 API 端到端测试 |

可用环境变量：`JAY_BACKEND_PORT`、`JAY_FRONTEND_PORT`、`JAY_MUSIC_DIR`、`FFMPEG_BINARY`、`JAY_PYTHON`。

---

## 工程结构

```text
Jay_guess/
├── start.sh                     # 一键启动（依赖自愈 + 前后端编排）
├── DEVELOPMENT_SPEC.md          # 需求规格书
├── ARCHITECTURE_DESIGN.md       # 架构设计方案
├── backend/
│   ├── requirements.txt
│   ├── run.py                   # uvicorn 启动入口
│   ├── music/                   # 曲库：文件名即答案（音频被 .gitignore 排除）
│   ├── assets/sfx/              # win/lose.mp3 + jackpot1/2.mp4 白名单素材
│   ├── app/
│   │   ├── main.py              # FastAPI 实例 / CORS / 静态托管 / lifespan
│   │   ├── config.py            # 路径与参数（曲库、难度秒数、彩蛋触发点）
│   │   ├── core/
│   │   │   ├── matcher.py       # 五级智能判题流水线
│   │   │   ├── engine.py        # 出题、洗牌去重、生命值/连胜/计分状态机
│   │   │   ├── audio.py         # 音频随机切片 + token 映射 + LRU 缓存
│   │   │   └── http_range.py    # HTTP Range（206）分段响应
│   │   ├── routers/
│   │   │   ├── game_api.py      # /api/game/*
│   │   │   └── audio_api.py     # /api/audio/stream/{token}、/media/*
│   │   └── schemas/game.py      # Pydantic 数据契约
│   └── tests/
│       ├── test_matcher.py      # 判题流水线单测（24 条用例）
│       └── test_api.py          # API 端到端测试（8 项，含通关与彩蛋）
└── frontend/
    ├── index.html               # 内联 SVG favicon，零外部图片
    ├── vite.config.ts           # /api 与 /media 代理到后端
    ├── tailwind.config.js       # 铅字报调色板 / 三套字体栈 / 关键帧
    └── src/
        ├── App.vue              # 报头、开始面板、模式/难度切换
        ├── api.ts               # 后端契约封装
        ├── stores/gameStore.ts  # Pinia 状态机（含音效触发）
        └── components/
            ├── HeaderBar.vue        # 生命值 / 连胜 / 积分与进度
            ├── CircularPlayer.vue   # 黑胶盘播放器（旋转盘面 + 金环进度）
            ├── ChoiceBoard.vue      # 曲目单式答题卡（汉字编号，数字键 1–4）
            ├── InputBoard.vue       # 下划线填空（回车提交）
            ├── ResultFeedback.vue   # 答题反馈卡 + 朱文方印
            ├── RewardModal.vue      # 10 / 20 连胜彩蛋视频
            └── GameOverModal.vue    # 阵亡 / 通关结算
```

---

## API 契约

| 方法 | 路径 | 说明 |
| :--- | :--- | :--- |
| `POST` | `/api/game/start` | 开局，请求 `{mode, difficulty}`，返回 `session_id`、`total_songs`、`lives/score/combo` |
| `GET` | `/api/game/question?session_id=` | 取当前题，返回 `question_id`、`clip_url`、`duration_sec`、`options`、`progress` |
| `POST` | `/api/game/answer` | 提交答案，返回 `is_correct`、`correct_name`、`unlock_reward`、`is_game_over`、`is_completed` |
| `POST` | `/api/game/reroll-clip` | 换一段音频（不消耗题目进度），返回新 `clip_url` |
| `POST` | `/api/game/restart` | 等价于同参数 `start`（兼容早期契约） |
| `GET` | `/api/audio/stream/{token}` | 二进制音频流（`audio/mpeg`，支持 206 Range） |
| `GET` | `/media/{name}` | 白名单音效/彩蛋视频（`win.mp3`、`lose.mp3`、`jackpot1/2.mp4`） |
| `GET` | `/api/health` | 曲库、ffmpeg、缓存等运行状态 |
| `GET` | `/api/game/stats` | 引擎运行状态（调试用） |
| `GET` | `/api/songs/preview?limit=` | 曲库抽样（**仅调试用**，正式玩法不暴露歌名） |

---

## 界面预览

视觉语言 = **铅字报（Editorial）× 黑胶内页（Vinyl）**：暖纸白纸面、宋体标题、汉字编号曲目单、印泥红印章、SVG 噪声纸纹，核心是一个会转的黑胶盘播放器（进度用金环走）。全部截图由真实 Chrome 驱动完整流程抓取，归档在 `docs/screenshots/`。

![开始面板](docs/screenshots/01-start.png)
![黑胶盘播放器](docs/screenshots/02-vinyl-player.png)
![答题中](docs/screenshots/09-answering.png)
![答题反馈](docs/screenshots/03-feedback.png)
![填空题](docs/screenshots/04-input-mode.png)
![连胜彩蛋](docs/screenshots/05-jackpot.png)
![通关结算](docs/screenshots/06-complete.png)

移动端（390px）无横向溢出；四种视口高度下整页**都不出现滚动**，「下一题」始终钉在视口内：

![移动端](docs/screenshots/07-mobile.png)
![笔记本 700px 高度](docs/screenshots/08-laptop-700.png)

---

## 核心实现要点

**判题流水线**（`app/core/matcher.py`）按顺序命中任意一级即判对：归一化 → 汉字精确 → 拼音全拼 → 首字母简拼 → 同音汉字 → 长歌名近形兜底 → 拼音流编辑距离兜底。

规格书原稿把「发如血 / 发如雪」归到 `SequenceMatcher >= 0.85`，但三字串只错一字时 ratio 恒为 **0.667**，该分支永远命不中；同时原阈值会让 `mingtian` 误判为 `晴天`（ratio 0.875）。因此实现里：

- 新增**同音汉字级**（`发如血` → `faruxue` == `发如雪` 的拼音流），真正解决同音错字；
- 拼音模糊级阈值收紧到 **0.9 且长度差 ≤ 1**，`qilixian→七里香` 仍命中，`mingtian→晴天` 被正确拒绝。

**防剧透音频分发**：出题时生成 12 位随机 token，切片结果按 TTL 常驻内存；前端 URL 只有 token，F12 网络面板里看不到任何歌名。`/media/*` 走白名单（只放 4 个无剧透文件），绝不整目录挂载曲库。

**性能**：切片优先走 ffmpeg `-ss/-t` 直出 MP3 字节流（比 pydub 全量解码快一个数量级），pydub 作为兜底；歌曲时长用 ffprobe 探测并缓存；答完题时后端**预生成下一题**，点「下一题」无需等待。

**语音/彩蛋**：答对/答错由前端 HTML5 Audio 播放 `win.mp3` / `lose.mp3`；10 连胜触发 `jackpot1.mp4`、20 连胜触发 `jackpot2.mp4`，弹窗自动播放，点「继续挑战」进入下一题。

---

## 已知环境事项

- **macOS 自带 bash 3.2 的 UTF-8 解析缺陷**：在 UTF-8 locale 下，`$dir` 后面紧跟全角括号会被解析成变量 `dir（`，`set -u` 直接报 `unbound variable`（同样的代码在 `LC_CTYPE=C` 下却正常，极难排查）。`start.sh` 内所有变量引用已统一写成 `${var}` 规避；改动该脚本时请保持这个写法。
- Python 3.13 移除了 `audioop`（PEP 594），pydub 会 import 失败。`requirements.txt` 已带条件依赖 `audioop-lts; python_version >= "3.13"` 修复。
- 曲库与音效全部走**项目内相对路径**（`backend/music/`、`backend/assets/sfx/`），路径由 `backend/app/config.py` 从 `__file__` 推导，项目 clone 到任何位置都能直接跑。优先级为：`JAY_MUSIC_DIR` 环境变量 > 项目内目录 > 历史遗留目录兜底；`JAY_SFX_DIR` 同理，且按 4 个文件名是否齐全来判定目录有效性。
- `--build` 模式要求前端产物先于后端启动生成（`start.sh --build` 已按此顺序编排）；若手工先起了后端再构建前端，重启后端才会托管 `dist`。
- `favicon` 走内联 `data:image/svg+xml`，因此 Vite dev 下不会出现 `/favicon.ico` 404 噪音，也满足「0 外部图片依赖」约束。

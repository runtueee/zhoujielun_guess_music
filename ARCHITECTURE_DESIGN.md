# 《周杰伦猜歌 · Jay_guess》重构架构设计方案

> **版本**：v1.3（资产相对路径化）
> **演进**：v1.1 实现回写 · v1.2 视觉换肤（铅字报 × 黑胶）· v1.3 曲库与音效移入项目内 `backend/music/`、`backend/assets/sfx/`，路径全部由 `config.py` 从 `__file__` 推导
> **目标**：从单文件 Streamlit 脚本平滑演进为现代前后端分离全栈应用，打造丝滑、零卡顿、高扩展性的杰迷专属猜歌游戏。
> **状态**：✅ 方案已全量落地并通过验收。本文档中所有目录、文件名、接口字段均与仓库实际代码一致；冲突时以代码为准。

---

## 1. 重构定位与核心诉求

### 1.1 现状与痛点复盘
- **原架构**：`Streamlit + pydub/ffmpeg` 单文件运行。
- **痛点**：
  1. **全页重跑开销**：每次用户答题或点击交互，Streamlit 会重新执行 Python 脚本，无法实现细腻的局部动画与游戏级状态机。
  2. **服务端转码卡顿**：出题时动态调用 `ffmpeg` 重新解码编码音频，在低配环境响应慢。
  3. **交互局限**：原版缺乏拼音/缩写支持，打字输入门槛高。
  4. **零防剧透**：前端直连音频文件，F12 一看文件名就剧透。

### 1.2 本次重构目标
1. **技术栈升级**：采用 **FastAPI (Python 后端) + Vue 3 / Vite (现代化轻量前端)**。
2. **玩法聚焦**：
   - 维持经典的 **选择题模式 (4选1)** 与 **填空题模式 (纯文本盲猜)**。
   - 保留 **三档切片难度**（简单 10s / 普通 5s / 地狱 2s）。
   - 保留 **连胜倍率积分**、**3点生命值淘汰制**、**通关去重抽题**。
   - **移除复杂的附加玩法**（不搞下拉联想、不搞 Heardle 梯级解锁、不搞专辑分类），专注把单局答题手感做到极致。
3. **曲库设计**：直接读取本地 MP3 文件名（如 `晴天.mp3`），零复杂数据依赖。
4. **判题升级**：引入**拼音与首字母简拼智能容错**，大幅提升填空题打字手感。

> **[v1.2 换肤]** 视觉方向最终定为 **铅字报（Editorial）× 黑胶内页（Vinyl）**：宋体标题立骨、暖纸白纸面、汉字编号曲目单、朱文方印反馈，核心播放器是一张**纯 SVG 绘制的黑胶盘**（旋转盘面 + 金环进度 + 环形文字）。v1.1 曾判定"黑胶需要位图素材、与零外部图片约束冲突"而退回 Wordle 纯白风，实测该方案 AI 味偏重——**黑胶完全可以用 SVG 画出来**（径向渐变 + 同心纹 + textPath），约束并未被打破。设计方向比对样张见 `docs/redesign/directions.html`。

---

## 2. 系统整体架构

```mermaid
flowchart TD
    subgraph Browser ["前端客户端 (Vue 3 + Vite + TailwindCSS)"]
        UI["铅字报版式 / 黑胶盘播放器 / 曲目单答题卡 / HUD"]
        AudioEngine["HTML5 Audio 播放器 (试听片段 / win / lose 音效)"]
        GameStore["Pinia 状态机 (Phase / Score / Combo / Lives)"]
    end

    subgraph Backend ["后端服务 (FastAPI / Python 3.13)"]
        API["RESTful 路由 (/api/game/*, /api/audio/*, /media/*)"]
        Engine["游戏引擎 GameEngine (会话状态机 / 抽题 / 计分)"]
        Matcher["判题流水线 Matcher (归一化/全拼/简拼/同音/模糊)"]
        AudioSvc["切片服务 AudioService (ffmpeg + Token + LRU/TTL)"]
        RangeSvc["Range 响应层 http_range (200 / 206 / 416)"]
        SessionMgr["内存会话管理 (TTL 回收)"]
    end

    subgraph Storage ["项目内资产目录 (只读)"]
        SongFiles["MP3 曲库 (152 首) backend/music/"]
        VideoFiles["彩蛋视频 (jackpot1/2.mp4) backend/assets/sfx/"]
        SFXFiles["音效 (win.mp3, lose.mp3) backend/assets/sfx/"]
    end

    UI --> AudioEngine
    UI --> GameStore
    GameStore <-->|HTTP JSON| API
    API --> Engine
    Engine --> Matcher
    Engine --> AudioSvc
    Engine --> SessionMgr
    AudioSvc --> SongFiles
    AudioSvc --> RangeSvc
    API --> RangeSvc
    RangeSvc --> VideoFiles
    RangeSvc --> SFXFiles
```

**分层职责**
- `routers/` 只做协议转换与异常映射（`EngineError.status_code → HTTPException`），不含业务规则。
- `core/engine.py` 是唯一的状态真相来源，所有会话读写在单把 `RLock` 内串行，避免并发扣命/加分竞态。
- `core/audio.py` 只管"给一首歌产出无标识的字节流"，**永远不把歌名写进 URL、响应头或错误信息**。

---

## 3. 核心技术难点与方案设计

### 3.1 音频切片与"防剧透"设计 (Audio Delivery)
* **老问题**：如果前端直接拉取原始音频文件，玩家按 F12 打开网络面板就能看到文件名（如 `以父之名.mp3`），直接失去悬念。
* **最终方案（Token + 内存切片 + Range）**：
  1. 出题时为本题生成一次性随机令牌 `clip_token = uuid4().hex[:12]`。
  2. 切片由 **ffmpeg 直出 MP3 字节流**（`-ss/-t` 精确切段 → `pipe:1`），避免 pydub 为取 5 秒片段而解码整首（老版卡顿的根因）；pydub 作为无 ffmpeg CLI 时的兜底。
  3. 结果按 `token → Clip(song, start_ms, duration_ms, bytes)` 存入 **TTL 30 分钟 + LRU 256 条** 的内存缓存。
  4. 前端只持有 `/api/audio/stream/{token}`，URL 与响应头中不含任何歌名。
  5. 支持"这段听不清，换一段"：重抽起止毫秒并换 token，**不消耗题目进度**，旧 token 立即失效。
* **[v1.1 补强] 三条必须守住的红线**：
  - **绝不整目录挂载媒体根目录**。音效与彩蛋视频走 `/media/{name}` 白名单（仅 4 个文件），否则 `/media/晴天.mp3` 会让防剧透彻底失效。
  - 切片尾部留 **800ms 余量**避开淡出静音；歌曲短于切片长度时取整段。
  - 流式响应实现 **HTTP Range（206 / 416）**，否则浏览器无法 seek，彩蛋视频进度条也会失效。

### 3.2 智能判题流水线 (Matcher Pipeline)
解决填空题中因为标点、空格、输入法错字、懒得切全拼等导致的误判：

```mermaid
flowchart LR
    UserInput["用户输入 (如 'qlx' / 'qilixiang' / '发如血')"] --> Step1["1. 归一化清洗<br>(全角转半角、去标点空格、转小写)"]
    Step1 --> Step2{"1. 汉字精确匹配?"}
    Step2 -- 是 --> Passed["判题通过 ✅"]
    Step2 -- 否 --> Step3{"2. 拼音全拼匹配?<br>('qilixiang')"}
    Step3 -- 是 --> Passed
    Step3 -- 否 --> Step4{"3. 首字母简拼匹配?<br>('qlx')"}
    Step4 -- 是 --> Passed
    Step4 -- 否 --> Step5{"4. 同音汉字匹配?<br>拼音流完全相同 ('发如血')"}
    Step5 -- 是 --> Passed
    Step5 -- 否 --> Step6{"5. 汉字相似度 ≥ 0.85?"}
    Step6 -- 是 --> Passed
    Step6 -- 否 --> Step7{"6. 拼音流相似度 ≥ 0.9<br>且长度差 ≤ 1?"}
    Step7 -- 是 --> Passed
    Step7 -- 否 --> Failed["判题错误 ❌"]
```

> **[v1.1 修正]** 原设计把"发如血 / 发如雪"寄托于第 5 级 `SequenceMatcher ≥ 0.85`——该分支对三字串（ratio 恒为 0.667）**永远不可能命中**；而 0.85 又会让 `mingtian` 误判为 `晴天`（ratio 0.875）。修正为：**新增第 4 级同音汉字匹配**（把玩家输入也转拼音流比较），并把拼音模糊级阈值提到 **0.9 且限制长度差 ≤ 1**。详见 `DEVELOPMENT_SPEC.md` 第四章。

---

## 4. 后端 API 接口契约设计 (RESTful)

| 方法 | 路径 | 功能说明 | 核心输入 / 输出 |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/game/start` | 开始新游戏（重置曲库与状态） | Req: `{ mode, difficulty }`<br>Resp: `{ session_id, total_songs, lives, score, combo, max_combo, mode, difficulty }` |
| `GET` | `/api/game/question` | 获取当前待答题目 | Req: `?session_id=`<br>Resp: `{ question_id, clip_url, duration_sec, mode, options?, progress, lives, score, combo, max_combo }` |
| `POST` | `/api/game/answer` | 提交答案并判题 | Req: `{ session_id, question_id, answer }`<br>Resp: `{ is_correct, correct_name, score, combo, max_combo, lives, is_game_over, is_completed, unlock_reward?, selected }` |
| `POST` | `/api/game/reroll-clip` | 当前题目换一段听不清的音频 | Req: `{ session_id }`<br>Resp: `{ clip_url, duration_sec }` |
| `POST` | `/api/game/restart` | 重新开始/洗牌重抽（等价 start） | Req: `{ mode, difficulty }` → 同 `start` |
| `GET` | `/api/audio/stream/{token}` | 二进制音频流拉取（防剧透） | 返回 `audio/mpeg`，支持 Range → `206` |
| `GET` | `/media/{name}` | 音效 / 彩蛋视频（白名单） | `win.mp3`·`lose.mp3`·`jackpot1/2.mp4`，其余 `404` |
| `GET` | `/api/health` | 运行自检（曲库、ffmpeg、缓存） | `{ status, total_songs, ffmpeg, detail }` |
| `GET` | `/api/game/stats` | 引擎运行状态 | `{ sessions, active_sessions, library }` |
| `GET` | `/api/songs/preview` | 曲库抽样（**仅调试用**，正式玩法不暴露歌名） | `?limit=` → `{ total, samples }` |

**错误码约定**：`404` 会话不存在或已过期 · `409` 会话已结束 / 题目过期 / 重复提交 · `503` 曲库为空 · `416` Range 越界。

**[v1.1 修正]** `score` 为**累计总分**（连对三题为 `10 → 30 → 60`），原表格未说明，容易与"单题得分"混淆。

---

## 5. 项目工程目录（实际落地）

```text
Jay_guess/
├── DEVELOPMENT_SPEC.md          # 需求规格与开发指导书 (v1.3)
├── ARCHITECTURE_DESIGN.md       # 本架构方案 (v1.3)
├── README.md                    # 上手指南 + API 契约 + 界面预览
├── start.sh                     # 一键启动 (dev / --build / --backend / --test)
├── .gitignore                   # 排除 .venv / node_modules / dist / 曲库音频
├── docs/screenshots/            # 浏览器验收截图
│
├── backend/                     # Python FastAPI 后端服务
│   ├── requirements.txt         # fastapi, uvicorn, pydantic, pydub, pypinyin, audioop-lts
│   ├── run.py                   # uvicorn 启动入口
│   ├── music/                   # 曲库：文件名即答案（音频 gitignore，仅留 README）
│   ├── assets/sfx/              # win/lose.mp3 + jackpot1/2.mp4（白名单素材，随仓库）
│   ├── app/
│   │   ├── main.py              # FastAPI 入口 / CORS / lifespan / dist 托管
│   │   ├── config.py            # 路径、难度秒数、TTL、彩蛋触发点、ffmpeg 探测
│   │   ├── core/
│   │   │   ├── engine.py        # 游戏状态机 (Session / 分数 / 连胜 / 出题池)
│   │   │   ├── matcher.py       # 判题流水线 (拼音、简拼、同音、模糊比对)
│   │   │   ├── audio.py         # 音频切片与 Token 映射 + LRU/TTL 缓存
│   │   │   └── http_range.py    # HTTP Range 分段响应 (206 / 416)
│   │   ├── routers/
│   │   │   ├── game_api.py      # 游戏控制接口
│   │   │   └── audio_api.py     # 音频流与媒体白名单分发
│   │   └── schemas/
│   │       └── game.py          # Pydantic 请求与响应数据契约
│   └── tests/
│       ├── test_matcher.py      # 判题单测
│       └── test_api.py          # API 端到端测试
│
└── frontend/                    # Vue 3 + Vite 现代化前端
    ├── index.html               # 内联 SVG favicon（0 外部图片）
    ├── package.json
    ├── vite.config.ts           # /api 与 /media 代理到后端
    ├── tailwind.config.js       # 铅字报调色板 / 三套字体栈 / 关键帧
    ├── postcss.config.js
    ├── tsconfig.json
    └── src/
        ├── App.vue              # 顶层布局与开始面板
        ├── main.ts
        ├── style.css            # tile / btn-solid / seg 等组件原子类
        ├── api.ts               # 后端契约封装
        ├── components/
        │   ├── CircularPlayer.vue # 黑胶盘播放器（旋转盘面 + 金环进度）
        │   ├── HeaderBar.vue      # 生命值 / Combo / 积分状态栏
        │   ├── ChoiceBoard.vue    # 四选一答题卡
        │   ├── InputBoard.vue     # 填空题输入板
        │   ├── ResultFeedback.vue # 答题反馈与"下一题"
        │   ├── RewardModal.vue    # 10/20 连胜彩蛋视频弹窗
        │   └── GameOverModal.vue  # 阵亡 / 通关结算弹窗
        └── stores/
            └── gameStore.ts     # Pinia 游戏状态管理
```

> **[v1.1 修正]** 原规划的 `core/game_engine.py`、`core/audio_service.py`、`routers/game.py`、`models/schemas.py`、`components/Turntable.vue`、`components/StatBar.vue`、`stores/game.ts` 均未采用。实际命名统一为 `engine.py` / `audio.py` / `routers/*_api.py` / `schemas/game.py` / `CircularPlayer.vue` / `HeaderBar.vue` / `stores/gameStore.ts`。
>
> **[v1.3 修正]** 媒体资产已移入项目内：曲库 `backend/music/`、音效与彩蛋 `backend/assets/sfx/`，路径全部由 `config.py` 从 `__file__` 推导，不再依赖项目外的老目录。优先级为 `JAY_MUSIC_DIR` / `JAY_SFX_DIR` 环境变量 > 项目内目录 > 老目录自动兜底；曲库音频不进版本控制，音效素材（约 11MB）随仓库分发。

---

## 6. 实施演进步骤 (Milestones)

* **阶段 1：后端引擎与判题核心跑通** ✅
  1. 初始化 `backend` 环境，配置 `requirements.txt`（含 Python 3.13 必需的 `audioop-lts`）。
  2. 实现 `matcher.py`：用 `pypinyin` 编写完备单测，覆盖纯汉字、拼音、首字母、同音字、模糊容错与负例。
  3. 实现 `engine.py` 与 `audio.py`，打通出题、判题、扣命、连胜状态流转。
  4. 启动 FastAPI 并通过 Swagger UI（`/docs`）自测全部接口。

* **阶段 2：现代化前端极速搭骨架** ✅
  1. 初始化 Vite + Vue 3 + Tailwind CSS。
  2. 实现黑胶盘播放器（旋转盘面 + 金环进度）与播放/暂停控制、音频切片加载。
  3. 实现双模式答题面板与实时反馈动画（答对绿框、连胜弹跳、答错扣心）。

* **阶段 3：音视频与彩蛋整合** ✅
  1. 挂载答对/答错本地音效（秒响反馈）。
  2. 触发 10/20 连胜时平滑弹出视频模态框。
  3. 一键运行 `./start.sh` 联调，并通过真实浏览器端到端验收。

---

## 7. 验收指标（v1.1 实测）

| 维度 | 结果 |
| :--- | :--- |
| 后端自动化测试 | 11/11 通过（判题 3 项 + API 端到端 8 项） |
| 浏览器端到端 | dev(5173) 与单端口(8000) 双模式零控制台错误、零失败请求 |
| 播放器与进度环 | 黑胶盘同心纹 + 环形文字随播放旋转（暂停保持角度）；金环 400ms→4.1% · 1200ms→20.1% · 2500ms→46.1% · 4200ms→80.4% · 结束复位 |
| 响应式 | 390px 窄屏无横向溢出（`scrollWidth == innerWidth == 390`） |
| 切片准确性 | 5 秒档实测 5.04s；单次请求 81KB 命中内存缓存 |
| 进程管理 | Ctrl+C 后 8000/5173 干净释放，无残留 uvicorn / vite |

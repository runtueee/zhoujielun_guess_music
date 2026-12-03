#!/usr/bin/env bash
# ============================================================================
#  周杰伦猜歌 · Jay_guess 一键启动脚本
#
#  用法：
#    ./start.sh              # 安装依赖（若缺失）+ 同时启动后端与前端
#    ./start.sh --build      # 构建前端为静态产物，由 FastAPI 单端口托管
#    ./start.sh --backend    # 只启动后端
#    ./start.sh --test       # 只跑测试（判题单测 + API 端到端）
#    ./start.sh --help
#
#  环境变量：
#    JAY_BACKEND_PORT   后端端口（默认 8000）
#    JAY_FRONTEND_PORT  前端端口（默认 5173）
#    JAY_MUSIC_DIR      曲库目录（默认 backend/music）
#    JAY_PYTHON         指定 Python 解释器
#    FFMPEG_BINARY      指定 ffmpeg 可执行文件
#
#  ⚠ 本脚本内所有变量引用一律写成 ${var}。macOS 自带 bash 3.2 在 UTF-8 locale
#  下会把紧跟在变量名之后的全角字符首字节并入变量名，导致 unbound variable；
#  统一加花括号可彻底规避这个解析陷阱。
# ============================================================================
set -euo pipefail

PROJECT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
BACKEND_DIR="${PROJECT_DIR}/backend"
FRONTEND_DIR="${PROJECT_DIR}/frontend"
VENV_DIR="${BACKEND_DIR}/.venv"

BACKEND_PORT="${JAY_BACKEND_PORT:-8000}"
FRONTEND_PORT="${JAY_FRONTEND_PORT:-5173}"

PYTHON_BIN="${JAY_PYTHON:-}"
MODE="dev"

# ---------------------------------------------------------------- 输出工具
c_reset=$'\033[0m'; c_dim=$'\033[2m'; c_bold=$'\033[1m'
c_green=$'\033[32m'; c_red=$'\033[31m'; c_blue=$'\033[34m'

log()  { printf '%s▸%s %s\n' "${c_blue}" "${c_reset}" "${*}"; }
ok()   { printf '%s✓%s %s\n' "${c_green}" "${c_reset}" "${*}"; }
warn() { printf '%s!%s %s\n' "${c_red}" "${c_reset}" "${*}"; }
die()  { printf '%s✗%s %s\n' "${c_red}" "${c_reset}" "${*}" >&2; exit 1; }

usage() {
  sed -n '2,22p' "${BASH_SOURCE[0]}" | sed 's/^# \{0,1\}//'
  exit 0
}

for arg in "$@"; do
  case "${arg}" in
    --build)   MODE="build" ;;
    --backend) MODE="backend" ;;
    --test)    MODE="test" ;;
    --help|-h) usage ;;
    *) die "未知参数：${arg}（用 --help 查看用法）" ;;
  esac
done

# ---------------------------------------------------------------- 依赖探测
find_python() {
  if [[ -n "${PYTHON_BIN}" && -x "${PYTHON_BIN}" ]]; then echo "${PYTHON_BIN}"; return; fi
  local candidates=(
    "${HOME}/miniconda3/bin/python3.13"
    "$(command -v python3.13 || true)"
    "$(command -v python3 || true)"
  )
  local bin ver
  for bin in "${candidates[@]}"; do
    [[ -n "${bin}" && -x "${bin}" ]] || continue
    ver="$("${bin}" -c 'import sys;print("%d.%d"%sys.version_info[:2])' 2>/dev/null || echo "0.0")"
    if [[ "${ver}" == "3.13" || "${ver}" == "3.12" || "${ver}" == "3.11" ]]; then
      echo "${bin}"; return
    fi
  done
  for bin in "${candidates[@]}"; do
    if [[ -n "${bin}" && -x "${bin}" ]]; then echo "${bin}"; return; fi
  done
  return 1
}

setup_node_path() {
  if command -v node >/dev/null 2>&1; then return 0; fi
  local nvm_node="${HOME}/.nvm/versions/node"
  if [[ -d "${nvm_node}" ]]; then
    local latest
    latest="$(ls -1 "${nvm_node}" | sort -V | tail -1)"
    if [[ -n "${latest}" && -x "${nvm_node}/${latest}/bin/node" ]]; then
      export PATH="${nvm_node}/${latest}/bin:${PATH}"
    fi
  fi
  command -v node >/dev/null 2>&1
}

ensure_backend_deps() {
  local py
  py="$(find_python)" || die "未找到可用的 Python 3.11+，请安装后重试或设置 JAY_PYTHON。"

  if [[ ! -d "${VENV_DIR}" ]]; then
    log "创建 Python 虚拟环境（${py}）"
    "${py}" -m venv "${VENV_DIR}"
  fi

  if ! "${VENV_DIR}/bin/python" -c "import fastapi, uvicorn, pypinyin, pydub" >/dev/null 2>&1; then
    log "安装后端依赖（requirements.txt）"
    "${VENV_DIR}/bin/python" -m pip install -q --upgrade pip
    "${VENV_DIR}/bin/pip" install -q -r "${BACKEND_DIR}/requirements.txt"
  fi
  ok "后端依赖就绪（$("${VENV_DIR}/bin/python" -V 2>&1)）"
}

ensure_ffmpeg() {
  local ff="${FFMPEG_BINARY:-}"
  if [[ -n "${ff}" && -x "${ff}" ]]; then ok "ffmpeg: ${ff}"; return; fi
  if command -v ffmpeg >/dev/null 2>&1; then
    FFMPEG_BINARY="$(command -v ffmpeg)"
    export FFMPEG_BINARY
    ok "ffmpeg: ${FFMPEG_BINARY}"
    return
  fi
  local candidate
  for candidate in "${HOME}/miniconda3/bin/ffmpeg" /opt/homebrew/bin/ffmpeg /usr/local/bin/ffmpeg; do
    if [[ -x "${candidate}" ]]; then
      FFMPEG_BINARY="${candidate}"
      export FFMPEG_BINARY
      ok "ffmpeg: ${FFMPEG_BINARY}"
      return
    fi
  done
  warn "未找到 ffmpeg：音频切片将不可用（可设置 FFMPEG_BINARY）"
}

ensure_frontend_deps() {
  setup_node_path || die "未找到 Node.js（尝试过 PATH 与 nvm），请安装 Node 18+。"
  if [[ ! -d "${FRONTEND_DIR}/node_modules" ]]; then
    log "安装前端依赖（npm install）"
    (cd "${FRONTEND_DIR}" && npm install --no-audit --no-fund)
  fi
  ok "前端依赖就绪（node $(node -v)）"
}

check_music_dir() {
  local dir="${JAY_MUSIC_DIR:-${BACKEND_DIR}/music}"
  if [[ -d "${dir}" ]]; then
    local count
    count="$(find "${dir}" -maxdepth 1 -type f \( -name '*.mp3' -o -name '*.m4a' -o -name '*.wav' -o -name '*.flac' \) | wc -l | tr -d ' ')"
    ok "曲库: ${dir}（${count} 首）"
  else
    warn "曲库目录不存在：${dir}（把音频放进 backend/music/ 或用 JAY_MUSIC_DIR 指定）"
  fi
}

# ---------------------------------------------------------------- 流程
PIDS=()
cleanup() {
  local code=$?
  echo
  local pid
  if [[ ${#PIDS[@]} -gt 0 ]]; then
    for pid in "${PIDS[@]}"; do
      kill "${pid}" 2>/dev/null || true
    done
  fi
  wait 2>/dev/null || true
  exit "${code}"
}
trap cleanup INT TERM EXIT

run_tests() {
  ensure_backend_deps
  echo
  log "判题流水线单元测试"
  "${VENV_DIR}/bin/python" "${BACKEND_DIR}/tests/test_matcher.py"
  echo
  log "后端 API 端到端测试"
  "${VENV_DIR}/bin/python" "${BACKEND_DIR}/tests/test_api.py"
  echo
  ok "全部测试通过"
  trap - INT TERM EXIT
  exit 0
}

start_backend() {
  log "启动后端  http://127.0.0.1:${BACKEND_PORT} （接口文档 /docs）"
  (
    cd "${BACKEND_DIR}"
    exec "${VENV_DIR}/bin/python" run.py --host 127.0.0.1 --port "${BACKEND_PORT}"
  ) &
  PIDS+=("$!")
}

wait_backend() {
  local tries=60
  while [[ ${tries} -gt 0 ]]; do
    if curl -fsS "http://127.0.0.1:${BACKEND_PORT}/api/health" >/dev/null 2>&1; then
      return 0
    fi
    tries=$((tries - 1))
    sleep 0.5
  done
  return 1
}

start_frontend() {
  setup_node_path || die "未找到 Node.js"
  log "启动前端  http://127.0.0.1:${FRONTEND_PORT}"
  (
    cd "${FRONTEND_DIR}"
    exec env JAY_BACKEND="http://127.0.0.1:${BACKEND_PORT}" JAY_FRONTEND_PORT="${FRONTEND_PORT}" \
      npm run dev -- --port "${FRONTEND_PORT}"
  ) &
  PIDS+=("$!")
}

build_frontend() {
  ensure_frontend_deps
  log "构建前端静态产物（frontend/dist）"
  (cd "${FRONTEND_DIR}" && npm run build)
  ok "构建完成，将由 FastAPI 单端口托管"
}

banner() {
  printf '\n%s%s%s\n' "${c_bold}" "  周杰伦猜歌 · Jay_guess" "${c_reset}"
  printf '%s  试听切片 · 拼音容错 · 连胜彩蛋%s\n\n' "${c_dim}" "${c_reset}"
}

banner

case "${MODE}" in
  test)
    run_tests
    ;;
  backend)
    ensure_backend_deps; ensure_ffmpeg; check_music_dir
    echo
    start_backend
    if wait_backend; then
      ok "后端就绪：http://127.0.0.1:${BACKEND_PORT}/docs"
    else
      warn "后端健康检查超时，请查看上方日志"
    fi
    echo
    log "按 Ctrl+C 停止服务"
    wait
    ;;
  build)
    ensure_backend_deps; ensure_ffmpeg; check_music_dir; build_frontend
    echo
    start_backend
    if wait_backend; then
      echo
      ok "服务已就绪 → http://127.0.0.1:${BACKEND_PORT}"
      ok "接口文档     → http://127.0.0.1:${BACKEND_PORT}/docs"
    fi
    echo
    log "按 Ctrl+C 停止服务"
    wait
    ;;
  dev)
    ensure_backend_deps; ensure_ffmpeg; check_music_dir; ensure_frontend_deps
    echo
    start_backend
    if wait_backend; then
      ok "后端就绪：http://127.0.0.1:${BACKEND_PORT}"
    else
      warn "后端健康检查超时，请查看上方日志"
    fi
    start_frontend
    echo
    printf '%s  ▸ 游戏入口  http://127.0.0.1:%s%s\n' "${c_bold}" "${FRONTEND_PORT}" "${c_reset}"
    printf '%s  ▸ 接口文档  http://127.0.0.1:%s/docs%s\n' "${c_dim}" "${BACKEND_PORT}" "${c_reset}"
    printf '%s  ▸ 按 Ctrl+C 同时停止前后端%s\n\n' "${c_dim}" "${c_reset}"
    wait
    ;;
esac

"""后端启动入口。

用法：
    python run.py                # 默认 127.0.0.1:8000
    python run.py --port 9000    # 指定端口
    python run.py --reload       # 开发热重载
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import uvicorn  # noqa: E402


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Jay_guess FastAPI 后端")
    parser.add_argument("--host", default=os.environ.get("JAY_HOST", "127.0.0.1"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("JAY_PORT", "8000")))
    parser.add_argument("--reload", action="store_true", help="开发模式热重载")
    parser.add_argument("--log-level", default=os.environ.get("JAY_LOG_LEVEL", "info"))
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    uvicorn.run(
        "app.main:app",
        host=args.host,
        port=args.port,
        reload=args.reload,
        log_level=args.log_level,
        app_dir=str(Path(__file__).resolve().parent),
    )


if __name__ == "__main__":
    main()

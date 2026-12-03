"""HTTP 层通用工具：Range 分段响应（音频/视频流播放必需）。"""

from __future__ import annotations

import re
from pathlib import Path

from fastapi import Request
from fastapi.responses import Response, StreamingResponse

_RANGE_RE = re.compile(r"bytes=(\d*)-(\d*)$")

CHUNK_SIZE = 256 * 1024


def _parse_range(header: str, size: int) -> tuple[int, int] | None:
    match = _RANGE_RE.match(header.strip())
    if not match:
        return None
    raw_start, raw_end = match.group(1), match.group(2)
    if raw_start == "" and raw_end == "":
        return None
    if raw_start == "":  # 后缀范围：bytes=-500
        length = int(raw_end)
        if length <= 0:
            return None
        start = max(0, size - length)
        end = size - 1
    else:
        start = int(raw_start)
        end = int(raw_end) if raw_end else size - 1
        if start >= size:
            return None
        end = min(end, size - 1)
    if start > end:
        return None
    return start, end


def _iter_file(path: Path, start: int, end: int):
    remaining = end - start + 1
    with path.open("rb") as fh:
        fh.seek(start)
        while remaining > 0:
            chunk = fh.read(min(CHUNK_SIZE, remaining))
            if not chunk:
                break
            remaining -= len(chunk)
            yield chunk


def stream_file(
    request: Request,
    path: Path,
    media_type: str,
    extra_headers: dict[str, str] | None = None,
) -> Response:
    """返回支持 HTTP Range 的文件响应（206 Partial Content）。"""
    if not path.is_file():
        return Response(status_code=404, content=b"media not found")

    size = path.stat().st_size
    base_headers = {
        "Accept-Ranges": "bytes",
        "Cache-Control": "no-store",
    }
    if extra_headers:
        base_headers.update(extra_headers)

    range_header = request.headers.get("range")
    if range_header:
        parsed = _parse_range(range_header, size)
        if parsed is None:
            return Response(
                status_code=416,
                headers={**base_headers, "Content-Range": f"bytes */{size}"},
            )
        start, end = parsed
        headers = {
            **base_headers,
            "Content-Range": f"bytes {start}-{end}/{size}",
            "Content-Length": str(end - start + 1),
        }
        return StreamingResponse(
            _iter_file(path, start, end),
            status_code=206,
            media_type=media_type,
            headers=headers,
        )

    headers = {**base_headers, "Content-Length": str(size)}
    return StreamingResponse(
        _iter_file(path, 0, size - 1),
        status_code=200,
        media_type=media_type,
        headers=headers,
    )


def stream_bytes(
    request: Request,
    payload: bytes,
    media_type: str,
    extra_headers: dict[str, str] | None = None,
) -> Response:
    """返回内存字节流，同样支持 Range（切片常驻内存，无需落盘）。"""
    size = len(payload)
    base_headers = {"Accept-Ranges": "bytes", "Cache-Control": "no-store"}
    if extra_headers:
        base_headers.update(extra_headers)

    range_header = request.headers.get("range")
    if range_header:
        parsed = _parse_range(range_header, size)
        if parsed is None:
            return Response(
                status_code=416,
                headers={**base_headers, "Content-Range": f"bytes */{size}"},
            )
        start, end = parsed
        body = payload[start : end + 1]
        return Response(
            content=body,
            status_code=206,
            media_type=media_type,
            headers={
                **base_headers,
                "Content-Range": f"bytes {start}-{end}/{size}",
                "Content-Length": str(len(body)),
            },
        )

    return Response(content=payload, status_code=200, media_type=media_type, headers=base_headers)

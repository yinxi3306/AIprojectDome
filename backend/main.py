"""
Local log viewer API: list and read files only under LOG_ROOT.
"""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv
from fastapi import FastAPI, HTTPException, Query
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from log_classify import annotate_lines, summary_rows

# --- Config ---

BACKEND_DIR = Path(__file__).resolve().parent
load_dotenv(BACKEND_DIR / ".env")

REPO_ROOT = BACKEND_DIR.parent
FRONTEND_DIR = REPO_ROOT / "frontend"

# Default: project `logs/` (simulated remote server logs). Override with LOG_ROOT in .env.
LOG_ROOT = Path(os.environ.get("LOG_ROOT", str(REPO_ROOT / "logs"))).resolve()

# Max bytes to load fully for line counting + pagination (larger files use streaming).
MAX_FULL_READ_BYTES = 32 * 1024 * 1024

app = FastAPI(title="Log Viewer API")


def _real_root() -> Path:
    return LOG_ROOT.resolve()


def _safe_relative_path(rel: str) -> Path:
    """Return a path under LOG_ROOT, or raise 404 if traversal or missing."""
    if not rel or rel.strip() == "":
        raise HTTPException(status_code=400, detail="path is required")
    # Normalize: strip leading slashes, reject absolute-looking segments
    parts = Path(rel.replace("\\", "/")).parts
    if any(p == ".." or p.startswith("/") for p in parts):
        raise HTTPException(status_code=400, detail="invalid path")
    candidate = (_real_root() / rel).resolve()
    try:
        candidate.relative_to(_real_root())
    except ValueError:
        raise HTTPException(status_code=404, detail="path outside LOG_ROOT")
    return candidate


def _list_log_files(root: Path) -> list[dict]:
    out: list[dict] = []
    root = root.resolve()
    if not root.is_dir():
        return out
    for dirpath, _dirnames, filenames in os.walk(root):
        base = Path(dirpath)
        for name in filenames:
            p = base / name
            try:
                rel = p.relative_to(root).as_posix()
            except ValueError:
                continue
            try:
                st = p.stat()
            except OSError:
                continue
            out.append(
                {
                    "path": rel,
                    "size": st.st_size,
                    "mtime": int(st.st_mtime),
                }
            )
    out.sort(key=lambda x: x["path"])
    return out


def _read_tail_lines(path: Path, n: int, max_bytes: int = 2 * 1024 * 1024) -> tuple[list[str], bool]:
    """Read last n lines; returns (lines, truncated_if_seek_limited)."""
    n = max(1, min(n, 50_000))
    if not path.is_file():
        raise HTTPException(status_code=404, detail="not a file")
    size = path.stat().st_size
    if size == 0:
        return [], False
    buf = b""
    block = 8192
    truncated = False
    with path.open("rb") as f:
        pos = size
        while pos > 0 and buf.count(b"\n") <= n:
            step = min(block, pos)
            pos -= step
            f.seek(pos)
            buf = f.read(step) + buf
            if len(buf) > max_bytes:
                truncated = True
                break
    text = buf.decode("utf-8", errors="replace")
    lines = text.splitlines()
    if len(lines) > n:
        lines = lines[-n:]
    return lines, truncated


def _read_lines_slice(
    path: Path, offset: int, limit: int
) -> tuple[list[str], int | None]:
    """Return lines[offset:offset+limit] and total line count if known."""
    offset = max(0, offset)
    limit = max(1, min(limit, 10_000))
    if not path.is_file():
        raise HTTPException(status_code=404, detail="not a file")
    size = path.stat().st_size
    if size <= MAX_FULL_READ_BYTES:
        with path.open("r", encoding="utf-8", errors="replace") as f:
            all_lines = f.read().splitlines()
        total = len(all_lines)
        chunk = all_lines[offset : offset + limit]
        return chunk, total
    # Large file: stream without total count
    lines_out: list[str] = []
    skipped = 0
    with path.open("r", encoding="utf-8", errors="replace") as f:
        for line in f:
            if skipped < offset:
                skipped += 1
                continue
            lines_out.append(line.rstrip("\n\r"))
            if len(lines_out) >= limit:
                break
    return lines_out, None


@app.get("/api/health")
def health():
    return {"ok": True, "logRoot": str(_real_root())}


@app.get("/api/logs")
def list_logs():
    if not _real_root().is_dir():
        raise HTTPException(
            status_code=500,
            detail=f"LOG_ROOT is not a directory: {_real_root()}",
        )
    return {"files": _list_log_files(_real_root())}


@app.get("/api/logs/content")
def log_content(
    path: str = Query(..., description="Path relative to LOG_ROOT"),
    offset: int = Query(0, ge=0),
    limit: int = Query(500, ge=1, le=10_000),
):
    target = _safe_relative_path(path)
    if not target.is_file():
        raise HTTPException(status_code=404, detail="file not found")
    lines, total = _read_lines_slice(target, offset, limit)
    rel = target.relative_to(_real_root()).as_posix()
    annotated, counts = annotate_lines(rel, lines)
    return {
        "path": rel,
        "offset": offset,
        "limit": limit,
        "lines": annotated,
        "summary": summary_rows(counts, annotated),
        "totalLines": total,
    }


@app.get("/api/logs/tail")
def log_tail(
    path: str = Query(..., description="Path relative to LOG_ROOT"),
    lines: int = Query(200, ge=1, le=50_000),
):
    target = _safe_relative_path(path)
    if not target.is_file():
        raise HTTPException(status_code=404, detail="file not found")
    tail_lines, truncated = _read_tail_lines(target, lines)
    rel = target.relative_to(_real_root()).as_posix()
    annotated, counts = annotate_lines(rel, tail_lines)
    return {
        "path": rel,
        "lines": annotated,
        "summary": summary_rows(counts, annotated),
        "truncated": truncated,
    }


# Static frontend (must be registered after API routes)
if FRONTEND_DIR.is_dir():
    app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
else:
    @app.get("/")
    def no_frontend():
        return JSONResponse(
            status_code=503,
            content={
                "detail": f"frontend directory not found: {FRONTEND_DIR}",
            },
        )

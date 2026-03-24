"""Heuristic line classification for simulated log files (nginx / mysql / docker JSON)."""

from __future__ import annotations

import json
import re
from collections import Counter
from pathlib import Path

_RE_NGINX_ACCESS_STATUS = re.compile(r'" (\d{3}) (\d+|-) ')
_RE_NGINX_ERR_LEVEL = re.compile(r" \[(error|warn|notice|crit|emerg|info|debug)\] ", re.I)
_RE_MYSQL_BRACKET = re.compile(r"\[(Warning|Note|Error|System)\]")
_RE_DOCKER_ACCESS = re.compile(r"^(GET|POST|PUT|DELETE|HEAD|PATCH)\s")


def _nginx_access(line: str) -> tuple[str, str]:
    m = _RE_NGINX_ACCESS_STATUS.search(line)
    if not m:
        return ("http_unknown", "访问(未解析)")
    code = int(m.group(1))
    if 200 <= code < 300:
        return ("http_success", "2xx 成功")
    if 300 <= code < 400:
        return ("http_redirect", "3xx 重定向")
    if 400 <= code < 500:
        return ("http_client", "4xx 客户端")
    if 500 <= code < 600:
        return ("http_server", "5xx 服务端")
    return ("http_unknown", f"HTTP {code}")


def _nginx_error(line: str) -> tuple[str, str]:
    m = _RE_NGINX_ERR_LEVEL.search(line)
    if not m:
        return ("ngx_other", "Nginx 其它")
    lvl = m.group(1).lower()
    if lvl in ("error", "crit", "emerg"):
        return ("ngx_error", "Nginx 错误")
    if lvl == "warn":
        return ("ngx_warn", "Nginx 警告")
    if lvl in ("notice", "info"):
        return ("ngx_notice", "Nginx 通知")
    return ("ngx_other", "Nginx 其它")


def _mysql(line: str) -> tuple[str, str]:
    m = _RE_MYSQL_BRACKET.search(line)
    if not m:
        return ("mysql_other", "MySQL 其它")
    lvl = m.group(1)
    return {
        "System": ("mysql_system", "MySQL 系统"),
        "Warning": ("mysql_warning", "MySQL 警告"),
        "Note": ("mysql_note", "MySQL 备注"),
        "Error": ("mysql_error", "MySQL 错误"),
    }.get(lvl, ("mysql_other", "MySQL 其它"))


def _docker(line: str) -> tuple[str, str]:
    line = line.strip()
    if not line:
        return ("empty", "空行")
    try:
        j = json.loads(line)
        inner = j.get("log", "")
    except json.JSONDecodeError:
        return ("docker_unknown", "非 JSON")
    s = inner.strip()
    if _RE_DOCKER_ACCESS.match(s):
        return ("docker_access", "访问行")
    if " ERROR " in inner:
        return ("docker_error", "ERROR")
    if " WARN " in inner:
        return ("docker_warn", "WARN")
    if " INFO " in inner:
        return ("docker_info", "INFO")
    return ("docker_unknown", "应用")


def classify_line(rel_path: str, line: str) -> tuple[str, str]:
    name = Path(rel_path).name.lower()
    if name == "nginx.log":
        return _nginx_access(line)
    if name == "nginx-error.log":
        return _nginx_error(line)
    if name == "mysql.log":
        return _mysql(line)
    if name == "docker.log":
        return _docker(line)
    return ("unknown", "未分类")


def annotate_lines(rel_path: str, lines: list[str]) -> tuple[list[dict[str, str]], dict[str, int]]:
    out: list[dict[str, str]] = []
    counts: Counter[str] = Counter()
    for line in lines:
        cat, label = classify_line(rel_path, line)
        counts[cat] += 1
        out.append({"text": line, "category": cat, "label": label})
    return out, dict(counts)


def summary_rows(counts: dict[str, int], rows: list[dict[str, str]]) -> list[dict[str, str | int]]:
    label_for: dict[str, str] = {}
    for r in rows:
        c = r["category"]
        if c not in label_for:
            label_for[c] = r["label"]
    items = sorted(counts.items(), key=lambda x: (-x[1], x[0]))
    return [
        {"category": c, "label": label_for.get(c, c), "count": n}
        for c, n in items
    ]

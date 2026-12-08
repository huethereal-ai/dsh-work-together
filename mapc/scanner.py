"""Bounded local project scanner producing metadata and redacted content summaries."""
from __future__ import annotations
import hashlib, os, re
from pathlib import Path
from typing import Any

EXCLUDED_DIRS = {".git", ".hg", ".svn", "venv", ".venv", "env", "node_modules", "__pycache__", ".pytest_cache", ".mypy_cache", ".ruff_cache", "dist", "build", ".tox"}
CREDENTIAL_NAMES = re.compile(r"(^|[._-])(\.env|env|secrets?|credentials?|credential|password|passwd|token|apikey|api[-_]?key|private[-_]?key)([._-]|$)", re.I)
SECRET = re.compile(r"(?i)(password|passwd|token|secret|api[_-]?key|private[_-]?key)(\s*[=:]\s*)([^\s,;]+)")
TEXT_EXTS = {".py", ".js", ".ts", ".tsx", ".jsx", ".java", ".go", ".rs", ".rb", ".php", ".c", ".h", ".cpp", ".md", ".txt", ".json", ".yaml", ".yml", ".toml", ".ini", ".cfg", ".sql", ".sh", ".ps1", ".html", ".css"}

def _redact(text: str) -> str:
    return SECRET.sub(lambda m: m.group(1) + m.group(2) + "[REDACTED]", text)

def scan_project(root: str | Path, *, max_file_bytes: int = 2_000_000) -> dict[str, Any]:
    """Scan only regular files rooted under *root*. No source payload is returned."""
    base = Path(root).resolve(strict=True)
    files: list[dict[str, Any]] = []
    for current, dirs, names in os.walk(base, topdown=True, followlinks=False):
        current_path = Path(current)
        dirs[:] = [d for d in dirs if d not in EXCLUDED_DIRS and not (current_path / d).is_symlink()]
        for name in sorted(names):
            path = current_path / name
            rel = path.relative_to(base).as_posix()
            if path.is_symlink() or CREDENTIAL_NAMES.search(name) or not path.is_file():
                continue
            try:
                resolved = path.resolve(strict=True)
                resolved.relative_to(base)
                stat = path.stat()
                if stat.st_size > max_file_bytes:
                    files.append({"path": rel, "size": stat.st_size, "skipped": "size_limit"})
                    continue
                data = path.read_bytes()
            except (OSError, ValueError):
                continue
            digest = hashlib.sha256(data).hexdigest()
            item: dict[str, Any] = {"path": rel, "size": len(data), "sha256": digest}
            if path.suffix.lower() in TEXT_EXTS or b"\x00" not in data[:4096]:
                try:
                    text = _redact(data.decode("utf-8"))
                    lines = text.splitlines()
                    item.update({"kind": "text", "lines": len(lines), "summary": "\n".join(lines[:5])[:1000]})
                except UnicodeDecodeError:
                    item["kind"] = "binary"
            else:
                item["kind"] = "binary"
            files.append(item)
    files.sort(key=lambda x: x["path"])
    manifest = {"root": str(base), "file_count": len(files), "total_bytes": sum(x.get("size", 0) for x in files), "files": files}
    manifest["sha256"] = hashlib.sha256("\n".join(f"{x['path']}:{x.get('sha256', x.get('skipped'))}" for x in files).encode()).hexdigest()
    return manifest

scan = scan_project

# -*- coding: utf-8 -*-
"""把本地文件 / 目录 / 单个 URL 收进代码库（只写库，不落磁盘新文件）。"""
from __future__ import annotations

import urllib.request
import ipaddress
import socket
from pathlib import Path
from urllib.parse import urlsplit

from .safety import assert_readable, is_fish_path, is_within_workspace

TEXT_EXTENSIONS = {
    ".py", ".js", ".mjs", ".cjs", ".ts", ".tsx", ".jsx", ".java", ".go", ".rs",
    ".c", ".h", ".cpp", ".hpp", ".cs", ".rb", ".php", ".swift", ".kt", ".scala",
    ".sh", ".ps1", ".sql", ".json", ".yaml", ".yml", ".toml", ".md", ".txt",
}
MAX_BYTES = 512 * 1024


def validate_external_url(url: str) -> None:
    """SSRF/file-read guard: only public http(s) hosts, never local/private networks."""
    parts = urlsplit(str(url or "").strip())
    if parts.scheme not in ("http", "https"):
        raise ValueError("只允许 http/https URL（禁止 file/data/localhost）")
    host = (parts.hostname or "").strip().lower()
    if not host or host == "localhost" or host.endswith(".localhost"):
        raise ValueError("拒绝访问本地主机 URL")
    try:
        infos = socket.getaddrinfo(host, parts.port or (443 if parts.scheme == "https" else 80),
                                   type=socket.SOCK_STREAM)
    except (socket.gaierror, ValueError) as e:
        raise ValueError(f"URL 域名无法解析: {host}") from e
    for info in infos:
        ip = ipaddress.ip_address(info[4][0])
        if not ip.is_global:
            raise ValueError(f"拒绝访问内网/本地地址: {host} -> {ip}")


class _SafeRedirectHandler(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        validate_external_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def guess_language(path: str | Path) -> str | None:
    ext = Path(path).suffix.lower()
    return {
        ".py": "python", ".js": "javascript", ".mjs": "javascript", ".cjs": "javascript",
        ".ts": "typescript", ".tsx": "typescript", ".jsx": "javascript",
        ".java": "java", ".go": "go", ".rs": "rust", ".c": "c", ".h": "c",
        ".cpp": "cpp", ".hpp": "cpp", ".cs": "csharp", ".rb": "ruby", ".php": "php",
        ".swift": "swift", ".kt": "kotlin", ".scala": "scala", ".sh": "shell",
        ".ps1": "powershell", ".sql": "sql",
    }.get(ext)


def read_text_file(path: str | Path) -> str:
    assert_readable(path)
    p = Path(path)
    data = p.read_bytes()
    if len(data) > MAX_BYTES:
        raise ValueError(f"文件超过 {MAX_BYTES} 字节，先裁剪: {p}")
    return data.decode("utf-8", errors="replace")


def import_file(
    store,
    file_path,
    *,
    title: str | None = None,
    purpose: str,
    language: str | None = None,
    source_url: str | None = None,
    license: str | None = None,
    status: str = "experimental",
    trust_level: str = "unverified",
    tags=None,
    allow_external: bool = False,
) -> str:
    p = Path(file_path).resolve()
    assert_readable(p)
    if not allow_external and not is_within_workspace(p):
        raise PermissionError(f"工作区外文件需要显式 allow_external=True: {p}")
    content = read_text_file(p)
    return store.add_code(
        {
            "title": title or p.name,
            "purpose": purpose,
            "language": language or guess_language(p),
            "source_kind": "local_file",
            "source_url": source_url or str(p),
            "license": license,
            "status": status,
            "trust_level": trust_level,
            "tags": tags or [],
            "files": [{"path": str(p), "content": content, "language": language or guess_language(p)}],
        }
    )


def import_directory(
    store,
    root,
    *,
    purpose: str,
    tags=None,
    status: str = "experimental",
    recursive: bool = True,
    max_files: int = 50,
    allow_external: bool = False,
) -> list[str]:
    root_p = Path(root).resolve()
    assert_readable(root_p)
    if not allow_external and not is_within_workspace(root_p):
        raise PermissionError(f"工作区外目录需要显式 allow_external=True: {root_p}")
    if not root_p.is_dir():
        raise ValueError(f"不是目录: {root_p}")
    paths = sorted(root_p.rglob("*") if recursive else root_p.iterdir())
    ids = []
    for p in paths:
        if p.is_dir():
            continue
        if any(part.startswith(".") for part in p.relative_to(root_p).parts):
            continue
        if is_fish_path(p):
            continue
        if p.suffix.lower() not in TEXT_EXTENSIONS or p.stat().st_size > MAX_BYTES:
            continue
        ids.append(
            import_file(
                store,
                p,
                title=p.relative_to(root_p).as_posix(),
                purpose=purpose,
                tags=tags,
                status=status,
                allow_external=allow_external,
            )
        )
        if len(ids) >= max_files:
            break
    return ids


def import_url(
    store,
    url: str,
    *,
    title: str,
    purpose: str,
    language: str | None = None,
    license: str | None = None,
    source_repo: str | None = None,
    tags=None,
    status: str = "experimental",
    trust_level: str = "unverified",
    timeout: int = 30,
) -> str:
    if not str(license or "").strip():
        raise ValueError("导入开源 URL 必须显式提供 --license（未知许可请填 UNKNOWN 并人工复核）")
    validate_external_url(url)
    req = urllib.request.Request(url, headers={"User-Agent": "dsh-plugin-1214-enhancer/0.1"})
    opener = urllib.request.build_opener(_SafeRedirectHandler)
    with opener.open(req, timeout=timeout) as resp:
        validate_external_url(resp.geturl())
        data = resp.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise ValueError(f"远端文件超过 {MAX_BYTES} 字节: {url}")
    content = data.decode("utf-8", errors="replace")
    return store.add_code(
        {
            "title": title,
            "purpose": purpose,
            "language": language or guess_language(url),
            "source_kind": "open_source",
            "source_url": url,
            "source_repo": source_repo,
            "license": license,
            "status": status,
            "trust_level": trust_level,
            "tags": tags or [],
            "files": [{"path": url, "content": content, "language": language or guess_language(url)}],
        }
    )

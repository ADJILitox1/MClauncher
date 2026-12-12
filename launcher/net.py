# -*- coding: utf-8 -*-
"""网络相关：请求官方接口、下载文件（多线程 + 断点重试 + 跳过已存在）。"""

from __future__ import annotations

import hashlib
import json
import os
import threading
import time
import urllib.error
import urllib.request
from concurrent.futures import ThreadPoolExecutor

USER_AGENT = "MCLite/1.0.0 (Minecraft launcher)"

MANIFEST_URLS = {
    "official": "https://piston-meta.mojang.com/mc/game/version_manifest_v2.json",
    "bmclapi": "https://bmclapi2.bangbang93.com/mc/game/version_manifest_v2.json",
}

# 国内镜像：把官方域名替换成 BMCLAPI（因为官方 CDN 在国内经常很慢）
_MIRROR_RULES = [
    ("https://piston-meta.mojang.com", "https://bmclapi2.bangbang93.com"),
    ("https://launchermeta.mojang.com", "https://bmclapi2.bangbang93.com"),
    ("https://launcher.mojang.com", "https://bmclapi2.bangbang93.com"),
    ("https://piston-data.mojang.com", "https://bmclapi2.bangbang93.com"),
    ("https://libraries.minecraft.net", "https://bmclapi2.bangbang93.com/maven"),
    ("https://resources.download.minecraft.net", "https://bmclapi2.bangbang93.com/assets"),
]

CHUNK = 256 * 1024


def rewrite_url(url: str, mirror: str) -> str:
    if mirror != "bmclapi" or not url:
        return url
    for official, mirror_base in _MIRROR_RULES:
        if url.startswith(official):
            return mirror_base + url[len(official):]
    return url


def human_size(num: float) -> str:
    for unit in ("B", "KB", "MB", "GB"):
        if num < 1024 or unit == "GB":
            return f"{num:.1f} {unit}" if unit != "B" else f"{int(num)} B"
        num /= 1024
    return f"{num:.1f} GB"


def http_get(url: str, timeout: int = 30, retries: int = 3) -> bytes:
    last_error = None
    for attempt in range(retries):
        try:
            request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return response.read()
        except (urllib.error.URLError, OSError) as error:
            last_error = error
            if attempt < retries - 1:
                time.sleep(1.0 + attempt)
    raise RuntimeError(f"无法访问 {url}：{last_error}")


def http_json(url: str, timeout: int = 30):
    return json.loads(http_get(url, timeout).decode("utf-8"))


def fetch_manifest(mirror: str = "official"):
    return http_json(MANIFEST_URLS.get(mirror, MANIFEST_URLS["official"]))


def fetch_version_json(url: str, mirror: str = "official"):
    return http_json(rewrite_url(url, mirror))


def is_present(dest: str, size=None, sha1=None) -> bool:
    """判断文件是否已经下载好。有大小就比大小（快），否则才去算哈希。"""
    try:
        if not os.path.isfile(dest):
            return False
        if size:
            return os.path.getsize(dest) == size
        if sha1:
            return file_sha1(dest) == sha1
        return True
    except OSError:
        return False


def file_sha1(path: str) -> str:
    digest = hashlib.sha1()
    with open(path, "rb") as handle:
        for block in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


class Downloader:
    """把一堆文件丢进来，多线程下完，进度汇总成一个百分比。"""

    def __init__(self, mirror: str = "official", threads: int = 8, on_log=None, on_progress=None):
        self.mirror = mirror
        self.threads = max(1, int(threads or 8))
        self.on_log = on_log or (lambda _msg: None)
        self.on_progress = on_progress or (lambda *_args: None)

        self._lock = threading.Lock()
        self._total_files = 0
        self._total_bytes = 0
        self._done_files = 0
        self._done_bytes = 0
        self._current = ""
        self._last_emit = 0.0
        self._errors = []

    # ---------- 进度 ----------
    def _emit(self, force: bool = False):
        now = time.time()
        if not force and now - self._last_emit < 0.2:
            return
        self._last_emit = now
        with self._lock:
            files, total_files = self._done_files, self._total_files
            done_bytes, total_bytes = self._done_bytes, self._total_bytes
            current = self._current
        self.on_progress(files, total_files, done_bytes, total_bytes, current)

    def _bump(self, name: str):
        with self._lock:
            self._done_files += 1
            self._current = name
        self._emit()

    # ---------- 单个文件 ----------
    def _download_one(self, task: dict):
        url = rewrite_url(task["url"], self.mirror)
        dest = task["dest"]
        name = task.get("name") or os.path.basename(dest)
        size = task.get("size") or 0

        if is_present(dest, size, task.get("sha1")):
            with self._lock:
                self._done_bytes += size
            self._bump(name)
            return

        os.makedirs(os.path.dirname(dest), exist_ok=True)
        temp = dest + ".part"
        last_error = None
        for attempt in range(3):
            written = 0
            try:
                request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(request, timeout=60) as response:
                    with open(temp, "wb") as handle:
                        while True:
                            block = response.read(CHUNK)
                            if not block:
                                break
                            handle.write(block)
                            written += len(block)
                            with self._lock:
                                self._done_bytes += len(block)
                                self._current = name
                            self._emit()
                sha1 = task.get("sha1")
                if sha1 and file_sha1(temp) != sha1:
                    raise RuntimeError(f"{name} 校验失败（文件可能损坏）")
                os.replace(temp, dest)
                self._bump(name)
                return
            except Exception as error:  # noqa: BLE001 - 网络问题什么都可能抛
                last_error = error
                with self._lock:
                    self._done_bytes -= written
                if os.path.isfile(temp):
                    try:
                        os.remove(temp)
                    except OSError:
                        pass
                if attempt < 2:
                    time.sleep(1.0 + attempt)
        raise RuntimeError(f"下载失败 {name}：{last_error}")

    # ---------- 批量 ----------
    def download_many(self, tasks):
        tasks = [task for task in tasks if task.get("url")]
        self._total_files = len(tasks)
        self._total_bytes = sum(task.get("size") or 0 for task in tasks)
        self._done_files = 0
        self._done_bytes = 0
        self._errors = []

        pending = []
        for task in tasks:
            if is_present(task["dest"], task.get("size"), task.get("sha1")):
                self._done_files += 1
                self._done_bytes += task.get("size") or 0
            else:
                pending.append(task)

        self._emit(force=True)
        if not pending:
            return 0

        self.on_log(f"需要下载 {len(pending)} 个文件，共约 {human_size(sum(t.get('size') or 0 for t in pending))}")
        with ThreadPoolExecutor(max_workers=self.threads) as pool:
            futures = [pool.submit(self._download_one, task) for task in pending]
            for future in futures:
                try:
                    future.result()
                except Exception as error:  # noqa: BLE001
                    self._errors.append(str(error))
        self._emit(force=True)
        if self._errors:
            raise RuntimeError(self._errors[0])
        self.on_log("下载完成")
        return len(pending)

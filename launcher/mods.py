# -*- coding: utf-8 -*-
"""模组下载：用 Modrinth 的公开接口搜索、下载模组（不用 API key）。"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.modrinth.com/v2"
USER_AGENT = "MCLite/1.0.0 (Minecraft launcher; local desktop app)"

# 版本列表里显示的加载器名字 -> Modrinth 用的加载器代号
_LOADER_KEYS = {
    "forge": "forge",
    "fabric": "fabric",
    "neoforge": "neoforge",
    "quilt": "quilt",
}


def loader_key(label: str) -> str:
    """把版本卡片上的「Forge / Fabric / 原版」换成 Modrinth 的代号，原版返回空串。"""
    return _LOADER_KEYS.get((label or "").strip().lower(), "")


def mc_version_of(version_id: str) -> str:
    """从版本名里抠出 Minecraft 版本号，比如 1.20.1-Forge_47.4.29 -> 1.20.1。"""
    match = re.search(r"(\d+\.\d+(?:\.\d+)?)", version_id or "")
    return match.group(1) if match else ""


def mods_dir(game_dir: str) -> str:
    return os.path.join(game_dir, "mods")


def _get(url: str, timeout: int = 25):
    last_error = None
    for attempt in range(3):
        try:
            request = urllib.request.Request(
                url, headers={"User-Agent": USER_AGENT, "Accept": "application/json"})
            with urllib.request.urlopen(request, timeout=timeout) as response:
                return json.loads(response.read().decode("utf-8"))
        except (urllib.error.URLError, OSError, ValueError) as error:
            last_error = error
            if attempt < 2:
                time.sleep(1.0 + attempt)
    raise RuntimeError(f"无法访问 Modrinth：{last_error}")


def search(query: str = "", mc_version: str = "", loader: str = "", limit: int = 30, offset: int = 0):
    """搜索模组。mc_version/loader 留空就不限制。"""
    facets = [["project_type:mod"]]
    if mc_version:
        facets.append([f"versions:{mc_version}"])
    if loader:
        facets.append([f"categories:{loader}"])
    params = {
        "query": query or "",
        "limit": int(limit),
        "offset": int(offset),
        "index": "relevance",
        "facets": json.dumps(facets),
    }
    url = API + "/search?" + urllib.parse.urlencode(params, quote_via=urllib.parse.quote)
    return _get(url)


def project_versions(project_id: str, mc_version: str = "", loader: str = ""):
    """拿某个模组适配当前版本的文件列表（接口本身就按新到旧排好序）。"""
    params = {}
    if mc_version:
        params["game_versions"] = json.dumps([mc_version])
    if loader:
        params["loaders"] = json.dumps([loader])
    url = f"{API}/project/{urllib.parse.quote(str(project_id))}/version"
    if params:
        url += "?" + urllib.parse.urlencode(params, quote_via=urllib.parse.quote)
    return _get(url)


def pick_file(version: dict):
    """在一个版本里挑主文件，没有主文件就用第一个。"""
    files = (version or {}).get("files") or []
    for item in files:
        if item.get("primary"):
            return item
    return files[0] if files else None


def download(url: str, dest: str, on_progress=None) -> str:
    """下到 dest，进度回调 on_progress(已下载字节, 总字节)。"""
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    temp = dest + ".part"
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            total = int(response.headers.get("Content-Length") or 0)
            done = 0
            with open(temp, "wb") as handle:
                while True:
                    block = response.read(256 * 1024)
                    if not block:
                        break
                    handle.write(block)
                    done += len(block)
                    if on_progress:
                        on_progress(done, total)
        if total and os.path.getsize(temp) != total:
            raise RuntimeError("下载不完整，请重试")
        os.replace(temp, dest)
        return dest
    except Exception:
        if os.path.isfile(temp):
            try:
                os.remove(temp)
            except OSError:
                pass
        raise


def install(game_dir: str, project_id: str, mc_version: str, loader: str, on_progress=None) -> str:
    """下载适配当前版本的最新文件到 mods 目录，返回文件名；没有适配文件返回空串。"""
    versions = project_versions(project_id, mc_version, loader)
    if not versions:
        return ""
    file_info = pick_file(versions[0])
    if not file_info or not file_info.get("url"):
        return ""
    filename = file_info.get("filename") or (str(project_id) + ".jar")
    download(file_info["url"], os.path.join(mods_dir(game_dir), filename), on_progress)
    return filename

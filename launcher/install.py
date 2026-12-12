# -*- coding: utf-8 -*-
"""补齐一个版本运行所需的全部文件：客户端 jar、依赖库、本地库、资源、日志配置。"""

from __future__ import annotations

import json
import os
import zipfile

from . import version as version_mod
from .net import Downloader, http_json, human_size, is_present, rewrite_url

ASSET_OBJECT_URL = "https://resources.download.minecraft.net"


class Installer:
    def __init__(self, game_dir: str, mirror: str = "official", threads: int = 8, on_log=None, on_progress=None):
        self.game_dir = game_dir
        self.on_log = on_log or (lambda _msg: None)
        self.downloader = Downloader(mirror, threads, on_log, on_progress)

    # ---------- 对外入口 ----------
    def ensure_version(self, version_id: str, version_json: dict):
        """检查并按需下载。已经有的文件会被跳过，所以每次启动调用都不心疼。"""
        # Forge/Fabric/Quilt 等加载器启动时会在游戏根目录建这些文件夹，
        # 某些环境（受限权限、杀毒软件拦截）下自动创建会失败，先手动建了免得游戏崩。
        for folder in ("mods", "logs", "crash-reports", "screenshots", "resourcepacks", "saves", "shaderpacks"):
            os.makedirs(os.path.join(self.game_dir, folder), exist_ok=True)
        tasks = self._base_tasks(version_id, version_json)
        if tasks:
            self.downloader.download_many(tasks)
        self._extract_natives(version_id, version_json)
        self._ensure_assets(version_json)
        self._ensure_logging(version_json)

    def check_missing(self, version_id: str, version_json: dict) -> int:
        """只数一下缺多少个文件，不下载（界面里用来提示"需要安装"）。"""
        missing = 0
        for task in self._base_tasks(version_id, version_json):
            if not is_present(task["dest"], task.get("size"), task.get("sha1")):
                missing += 1
        return missing

    # ---------- 基础文件 ----------
    def _base_tasks(self, version_id: str, version_json: dict):
        tasks = []
        version_dir = os.path.join(self.game_dir, "versions", version_id)
        libraries = version_mod.library_dir(self.game_dir)

        client = (version_json.get("downloads") or {}).get("client") or {}
        if client.get("url"):
            tasks.append(
                {
                    "url": client["url"],
                    "dest": os.path.join(version_dir, version_id + ".jar"),
                    "sha1": client.get("sha1"),
                    "size": client.get("size"),
                    "name": f"{version_id}.jar",
                }
            )

        for lib in version_mod.effective_libraries(version_json):
            artifact = (lib.get("downloads") or {}).get("artifact") or {}
            path = artifact.get("path") or _path_from_name(lib.get("name", ""))
            url = artifact.get("url")
            if not path or not url:
                continue
            tasks.append(
                {
                    "url": url,
                    "dest": os.path.join(libraries, path.replace("/", os.sep)),
                    "sha1": artifact.get("sha1"),
                    "size": artifact.get("size"),
                    "name": os.path.basename(path),
                }
            )

        for artifact in version_mod.native_classifiers(version_json):
            path = artifact.get("path")
            if not path or not artifact.get("url"):
                continue
            tasks.append(
                {
                    "url": artifact["url"],
                    "dest": os.path.join(libraries, path.replace("/", os.sep)),
                    "sha1": artifact.get("sha1"),
                    "size": artifact.get("size"),
                    "name": os.path.basename(path),
                }
            )
        return tasks

    # ---------- 老版本的本地库 ----------
    def _extract_natives(self, version_id: str, version_json: dict):
        target = version_mod.natives_dir(self.game_dir, version_id)
        os.makedirs(target, exist_ok=True)
        libraries = version_mod.library_dir(self.game_dir)
        extracted = 0
        for artifact in version_mod.native_classifiers(version_json):
            path = artifact.get("path")
            if not path:
                continue
            jar_path = os.path.join(libraries, path.replace("/", os.sep))
            if not os.path.isfile(jar_path):
                continue
            try:
                with zipfile.ZipFile(jar_path) as archive:
                    for member in archive.namelist():
                        if member.startswith("META-INF/") or member.endswith("/"):
                            continue
                        out_path = os.path.join(target, os.path.basename(member))
                        if os.path.isfile(out_path):
                            continue
                        with archive.open(member) as source, open(out_path, "wb") as dest:
                            dest.write(source.read())
                        extracted += 1
            except (OSError, zipfile.BadZipFile):
                continue
        if extracted:
            self.on_log(f"解压本地库 {extracted} 个文件")

    # ---------- 资源文件 ----------
    def _ensure_assets(self, version_json: dict):
        index_info = version_json.get("assetIndex") or {}
        index_id = index_info.get("id")
        if not index_id:
            return
        assets = version_mod.assets_dir(self.game_dir)
        index_path = os.path.join(assets, "indexes", index_id + ".json")
        if not os.path.isfile(index_path):
            if not index_info.get("url"):
                self.on_log(f"缺少资源索引 {index_id}，且没有下载地址")
                return
            tasks = [
                {
                    "url": index_info["url"],
                    "dest": index_path,
                    "sha1": index_info.get("sha1"),
                    "size": index_info.get("size"),
                    "name": f"assets-{index_id}.json",
                }
            ]
            self.downloader.download_many(tasks)

        try:
            with open(index_path, "r", encoding="utf-8") as handle:
                index = json.load(handle)
        except (OSError, ValueError):
            self.on_log("资源索引读取失败，跳过资源检查")
            return

        objects = index.get("objects") or {}
        tasks = []
        total_bytes = 0
        for _name, info in objects.items():
            digest = info.get("hash")
            if not digest:
                continue
            total_bytes += info.get("size") or 0
            dest = os.path.join(assets, "objects", digest[:2], digest)
            if is_present(dest, info.get("size")):
                continue
            tasks.append(
                {
                    "url": f"{ASSET_OBJECT_URL}/{digest[:2]}/{digest}",
                    "dest": dest,
                    "sha1": digest,
                    "size": info.get("size"),
                    "name": f"assets/{digest[:2]}/{digest[:8]}",
                }
            )
        if tasks:
            self.on_log(f"资源文件缺 {len(tasks)} 个（约 {human_size(sum(t.get('size') or 0 for t in tasks))}）")
            self.downloader.download_many(tasks)
        else:
            self.on_log(f"资源文件齐全（{len(objects)} 个）")

        if index.get("virtual") or index.get("map_to_resources"):
            self._link_legacy_assets(index_id, index, objects)

    def _link_legacy_assets(self, index_id: str, index: dict, objects: dict):
        """1.7 及更早的版本要把资源摊平/放进 resources，游戏才找得到贴图。"""
        assets = version_mod.assets_dir(self.game_dir)
        if index.get("map_to_resources"):
            target_root = os.path.join(self.game_dir, "resources")
        else:
            target_root = os.path.join(assets, "virtual", index_id)
        copied = 0
        for name, info in objects.items():
            digest = info.get("hash")
            if not digest:
                continue
            source = os.path.join(assets, "objects", digest[:2], digest)
            dest = os.path.join(target_root, name.replace("/", os.sep))
            if not os.path.isfile(source) or os.path.isfile(dest):
                continue
            os.makedirs(os.path.dirname(dest), exist_ok=True)
            try:
                with open(source, "rb") as src, open(dest, "wb") as dst:
                    dst.write(src.read())
                copied += 1
            except OSError:
                continue
        if copied:
            self.on_log(f"整理旧版资源 {copied} 个")

    # ---------- 日志配置 ----------
    def _ensure_logging(self, version_json: dict):
        client = ((version_json.get("logging") or {}).get("client") or {})
        file_info = client.get("file") or {}
        if not file_info.get("url") or not file_info.get("id"):
            return
        dest = os.path.join(version_mod.assets_dir(self.game_dir), "log_configs", file_info["id"])
        if is_present(dest, file_info.get("size"), file_info.get("sha1")):
            return
        self.downloader.download_many(
            [
                {
                    "url": rewrite_url(file_info["url"], self.downloader.mirror),
                    "dest": dest,
                    "sha1": file_info.get("sha1"),
                    "size": file_info.get("size"),
                    "name": file_info["id"],
                }
            ]
        )


def _path_from_name(name: str) -> str:
    """group:artifact:version[:classifier] -> 库目录里的相对路径"""
    parts = name.split(":")
    if len(parts) < 3:
        return ""
    group, artifact, ver = parts[0], parts[1], parts[2]
    classifier = f"-{parts[3]}" if len(parts) > 3 else ""
    return f"{group.replace('.', '/')}/{artifact}/{ver}/{artifact}-{ver}{classifier}.jar"


def fetch_version_json(url: str, mirror: str = "official"):
    return http_json(rewrite_url(url, mirror))

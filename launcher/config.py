# -*- coding: utf-8 -*-
"""配置读写。配置文件放在 %APPDATA%\\MCLite\\config.json，不会弄脏项目目录。"""

from __future__ import annotations

import json
import os
import string

APP_NAME = "MCLite"
APP_VERSION = "1.1.0"

DEFAULTS = {
    "game_dir": "",
    "username": "Steve",
    "memory_mb": 4096,
    "java_path": "",
    "java_overrides": {},
    "mirror": "official",
    "threads": 8,
    "last_version": "",
    "language": "zh",
}


def data_dir() -> str:
    base = os.environ.get("APPDATA") or os.path.expanduser("~")
    path = os.path.join(base, APP_NAME)
    os.makedirs(path, exist_ok=True)
    return path


def config_path() -> str:
    return os.path.join(data_dir(), "config.json")


def _score(path: str) -> int:
    score = 0
    if os.path.isdir(os.path.join(path, "versions")):
        score += 2
    if os.path.isdir(os.path.join(path, "libraries")):
        score += 1
    if os.path.isdir(os.path.join(path, "assets")):
        score += 1
    return score


def detect_game_dir() -> str:
    """在常见位置里挑一个最像"已经装过 Minecraft"的目录。"""
    candidates = []
    appdata = os.environ.get("APPDATA")
    if appdata:
        candidates.append(os.path.join(appdata, ".minecraft"))
    candidates.append(os.path.join(os.path.expanduser("~"), ".minecraft"))
    for drive in string.ascii_uppercase:
        root = f"{drive}:\\"
        if os.path.isdir(root):
            candidates.append(os.path.join(root, ".minecraft"))

    best, best_score = "", -1
    for path in candidates:
        if not os.path.isdir(path):
            continue
        score = _score(path)
        if score > best_score:
            best, best_score = path, score
    if best:
        return best
    return candidates[0] if candidates else os.path.join(os.path.expanduser("~"), ".minecraft")


class Config:
    def __init__(self):
        self.data = dict(DEFAULTS)
        self.load()

    def load(self):
        try:
            with open(config_path(), "r", encoding="utf-8") as f:
                loaded = json.load(f)
            if isinstance(loaded, dict):
                self.data.update(loaded)
        except (OSError, ValueError):
            pass
        if not self.data.get("game_dir"):
            self.data["game_dir"] = detect_game_dir()

    def save(self):
        try:
            os.makedirs(data_dir(), exist_ok=True)
            with open(config_path(), "w", encoding="utf-8") as f:
                json.dump(self.data, f, ensure_ascii=False, indent=2)
        except OSError:
            pass

    def get(self, key, default=None):
        return self.data.get(key, DEFAULTS.get(key, default))

    def set(self, key, value):
        self.data[key] = value

    def java_override(self, version_id: str) -> str:
        return (self.data.get("java_overrides") or {}).get(version_id, "")

    def set_java_override(self, version_id: str, java_path: str):
        overrides = dict(self.data.get("java_overrides") or {})
        if java_path:
            overrides[version_id] = java_path
        else:
            overrides.pop(version_id, None)
        self.data["java_overrides"] = overrides

# -*- coding: utf-8 -*-
"""版本 json 的读取、合并、规则判断。"""

from __future__ import annotations

import json
import os
import platform
import re

_IS_64BIT = platform.architecture()[0] == "64bit"


def load_json(path: str):
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def save_json(path: str, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)


def scan_installed(game_dir: str):
    """扫描 versions 目录，返回本机已安装的版本列表。"""
    base = os.path.join(game_dir, "versions")
    items = []
    if not os.path.isdir(base):
        return items
    for name in os.listdir(base):
        version_dir = os.path.join(base, name)
        if not os.path.isdir(version_dir):
            continue
        json_path = os.path.join(version_dir, name + ".json")
        if not os.path.isfile(json_path):
            continue
        try:
            data = load_json(json_path)
        except (OSError, ValueError):
            continue
        java_major = (data.get("javaVersion") or {}).get("majorVersion") or 0
        items.append(
            {
                "id": name,
                "type": data.get("type", "release"),
                "json_path": json_path,
                "has_jar": os.path.isfile(os.path.join(version_dir, name + ".jar")),
                "java_major": java_major,
                "loader": _detect_loader(data, name),
            }
        )
    items.sort(key=lambda item: item["id"], reverse=True)
    return items


def _detect_loader(data: dict, version_id: str) -> str:
    main_class = (data.get("mainClass") or "") + " " + version_id.lower()
    if "forge" in main_class or "forge" in (data.get("id") or "").lower():
        return "Forge"
    if "fabric" in main_class:
        return "Fabric"
    if "quilt" in main_class:
        return "Quilt"
    if "neoforge" in main_class:
        return "NeoForge"
    return "原版"


def _lib_key(lib: dict) -> str:
    name = lib.get("name") or ""
    parts = name.split(":")
    if len(parts) >= 2:
        return f"{parts[0]}:{parts[1]}"
    return name


def merge_version(parent: dict, child: dict) -> dict:
    """把 inheritsFrom 的父版本合并进来（Forge 的 json 常常只有增量部分）。"""
    merged = dict(parent)
    for key, value in child.items():
        if key == "libraries":
            child_keys = {_lib_key(lib) for lib in value}
            parent_libs = [lib for lib in parent.get("libraries", []) if _lib_key(lib) not in child_keys]
            merged["libraries"] = list(value) + parent_libs
        elif key == "arguments":
            parent_args = parent.get("arguments", {})
            args = dict(parent_args)
            for arg_key, arg_value in value.items():
                args[arg_key] = list(arg_value) + list(parent_args.get(arg_key, []))
            merged["arguments"] = args
        else:
            merged[key] = value
    merged.pop("inheritsFrom", None)
    return merged


def load_version(game_dir: str, version_id: str, _depth: int = 0) -> dict:
    path = os.path.join(game_dir, "versions", version_id, version_id + ".json")
    if not os.path.isfile(path):
        raise FileNotFoundError(f"找不到版本 json：{path}")
    data = load_json(path)
    parent_id = data.get("inheritsFrom")
    if parent_id and _depth < 5:
        try:
            parent = load_version(game_dir, parent_id, _depth + 1)
            data = merge_version(parent, data)
        except FileNotFoundError:
            pass
    data.setdefault("id", version_id)
    return data


def rule_allowed(rules, features=None) -> bool:
    """按 Mojang 的规则判断一条库/参数在当前系统上要不要用。"""
    if not rules:
        return True
    features = features or {}
    allowed = False
    for rule in rules:
        action = rule.get("action", "allow")
        system = rule.get("os") or {}
        applies = True
        if system:
            name = system.get("name")
            if name and name != "windows":
                applies = False
            arch = system.get("arch")
            if applies and arch:
                if arch == "x86":
                    if _IS_64BIT:
                        applies = False
                elif arch == "arm64":
                    if platform.machine().lower() not in ("arm64", "aarch64"):
                        applies = False
            version = system.get("version")
            if applies and version:
                try:
                    if not re.search(version, platform.version()):
                        applies = False
                except re.error:
                    applies = False
        if applies and rule.get("features"):
            for feature_name, expected in rule["features"].items():
                if bool(features.get(feature_name)) != bool(expected):
                    applies = False
                    break
        if applies:
            allowed = action == "allow"
    return allowed


def effective_libraries(version_json: dict):
    return [lib for lib in version_json.get("libraries", []) if rule_allowed(lib.get("rules"))]


def library_dir(game_dir: str) -> str:
    return os.path.join(game_dir, "libraries")


def assets_dir(game_dir: str) -> str:
    return os.path.join(game_dir, "assets")


def natives_dir(game_dir: str, version_id: str) -> str:
    return os.path.join(game_dir, "versions", version_id, "natives")


def native_classifiers(version_json: dict):
    """老版本（1.12 及以前）的本地库要单独下载并按平台解压。"""
    result = []
    for lib in effective_libraries(version_json):
        natives = lib.get("natives") or {}
        classifier = natives.get("windows")
        if not classifier:
            continue
        classifier = classifier.replace("${arch}", "64" if _IS_64BIT else "32")
        artifact = ((lib.get("downloads") or {}).get("classifiers") or {}).get(classifier)
        if artifact and artifact.get("url"):
            result.append(artifact)
    return result

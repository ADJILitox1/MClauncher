# -*- coding: utf-8 -*-
"""拼出 Java 启动命令并拉起游戏进程（离线登录）。"""

from __future__ import annotations

import hashlib
import os
import shlex
import subprocess
import uuid

from . import APP_NAME, APP_VERSION
from . import version as version_mod

FEATURES = {
    "is_demo_user": False,
    "has_custom_resolution": False,
    "has_quick_plays_support": False,
    "is_quick_play_singleplayer": False,
    "is_quick_play_multiplayer": False,
    "is_quick_play_realms": False,
}


def offline_uuid(username: str) -> str:
    """和 Java 版离线模式一样的算法：md5("OfflinePlayer:" + 名字)，再改两个字节。"""
    digest = bytearray(hashlib.md5(("OfflinePlayer:" + username).encode("utf-8")).digest())
    digest[6] = (digest[6] & 0x0F) | 0x30
    digest[8] = (digest[8] & 0x3F) | 0x80
    return str(uuid.UUID(bytes=bytes(digest)))


def _library_path(lib: dict) -> str:
    artifact = (lib.get("downloads") or {}).get("artifact") or {}
    if artifact.get("path"):
        return artifact["path"]
    name = lib.get("name") or ""
    parts = name.split(":")
    if len(parts) < 3:
        return ""
    group, artifact_name, ver = parts[0], parts[1], parts[2]
    return f"{group.replace('.', '/')}/{artifact_name}/{ver}/{artifact_name}-{ver}.jar"


def build_classpath(game_dir: str, version_id: str, version_json: dict) -> str:
    libraries = version_mod.library_dir(game_dir)
    entries = []
    for lib in version_mod.effective_libraries(version_json):
        relative = _library_path(lib)
        if not relative:
            continue
        full = os.path.join(libraries, relative.replace("/", os.sep))
        if os.path.isfile(full):
            entries.append(full)
    client_jar = os.path.join(game_dir, "versions", version_id, version_id + ".jar")
    if os.path.isfile(client_jar):
        entries.append(client_jar)
    return os.pathsep.join(entries)


def _expand(value: str, mapping: dict) -> str:
    for key, replacement in mapping.items():
        value = value.replace("${" + key + "}", replacement)
    # 没被替换掉的占位符一律清空，免得把字面量传给游戏
    while "${" in value:
        start = value.index("${")
        end = value.find("}", start)
        if end == -1:
            break
        value = value[:start] + value[end + 1:]
    return value


def _collect_args(raw_args, mapping: dict):
    """raw_args 既可能是字符串数组，也可能是 [{rules, value}] 形式。"""
    result = []
    for item in raw_args:
        if isinstance(item, str):
            result.append(_expand(item, mapping))
        elif isinstance(item, dict):
            if version_mod.rule_allowed(item.get("rules"), FEATURES):
                value = item.get("value")
                if isinstance(value, list):
                    result.extend(_expand(part, mapping) for part in value)
                elif isinstance(value, str):
                    result.append(_expand(value, mapping))
    return result


def build_command(
    game_dir: str,
    version_id: str,
    version_json: dict,
    java_path: str,
    username: str,
    memory_mb: int = 4096,
    extra_jvm=(),
):
    libraries = version_mod.library_dir(game_dir)
    assets = version_mod.assets_dir(game_dir)
    natives = version_mod.natives_dir(game_dir, version_id)
    os.makedirs(natives, exist_ok=True)

    asset_index = version_json.get("assetIndex") or {}
    index_id = asset_index.get("id") or "legacy"
    if asset_index.get("virtual") or asset_index.get("map_to_resources"):
        game_assets = os.path.join(assets, "virtual", index_id)
    else:
        game_assets = assets

    client_uuid = offline_uuid(username)
    replacements = {
        "auth_player_name": username,
        "version_name": version_id,
        "game_directory": game_dir,
        "assets_root": assets,
        "assets_index_name": index_id,
        "auth_uuid": client_uuid,
        "auth_access_token": "0",
        "auth_session": f"token:0:{client_uuid}",
        "clientid": "0",
        "auth_xuid": "0",
        "user_type": "legacy",
        "user_properties": "{}",
        "version_type": version_json.get("type", "release"),
        "game_assets": game_assets,
        "natives_directory": natives,
        "launcher_name": APP_NAME,
        "launcher_version": APP_VERSION,
        "classpath": build_classpath(game_dir, version_id, version_json),
        "classpath_separator": os.pathsep,
        "library_directory": libraries,
        "resolution_width": "",
        "resolution_height": "",
    }

    jvm_args = [f"-Xmx{int(memory_mb)}M", "-Xms512M",
                f"-Dminecraft.launcher.brand={APP_NAME}",
                f"-Dminecraft.launcher.version={APP_VERSION}"]
    jvm_args.extend(str(item) for item in extra_jvm if item)

    arguments = version_json.get("arguments")
    if arguments:
        jvm_args.extend(_collect_args(arguments.get("jvm") or [], replacements))
        game_args = _collect_args(arguments.get("game") or [], replacements)
    else:
        # 1.12 及更早的老格式：json 里只有游戏参数，类路径和本地库得自己补
        jvm_args.append(f"-Djava.library.path={natives}")
        jvm_args.append("-cp")
        jvm_args.append(replacements["classpath"])
        game_args = _collect_args(shlex.split(version_json.get("minecraftArguments") or ""), replacements)

    logging_cfg = ((version_json.get("logging") or {}).get("client") or {})
    if logging_cfg.get("argument"):
        log_file = (logging_cfg.get("file") or {}).get("id")
        if log_file:
            path = os.path.join(assets, "log_configs", log_file)
            if os.path.isfile(path):
                jvm_args.append(_expand(logging_cfg["argument"], {"path": path}))

    command = [java_path]
    command.extend(jvm_args)
    command.append(version_json.get("mainClass", "net.minecraft.client.main.Main"))
    command.extend(game_args)
    return command


def start_process(command, game_dir: str, log_file: str = ""):
    """拉起游戏。返回 Popen，stdout/stderr 合并后由界面读取显示。"""
    creationflags = 0
    startupinfo = None
    if os.name == "nt":
        creationflags = subprocess.CREATE_NO_WINDOW
        startupinfo = subprocess.STARTUPINFO()
        startupinfo.dwFlags |= subprocess.STARTF_USESHOWWINDOW

    env = os.environ.copy()
    env["JAVA_TOOL_OPTIONS"] = ""
    process = subprocess.Popen(
        command,
        cwd=game_dir,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        stdin=subprocess.DEVNULL,
        env=env,
        creationflags=creationflags,
        startupinfo=startupinfo,
    )
    if log_file:
        os.makedirs(os.path.dirname(log_file), exist_ok=True)
    return process

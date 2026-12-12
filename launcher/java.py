# -*- coding: utf-8 -*-
"""找出电脑上装了哪些 Java，并按"这个版本需要几"挑一个能用的。

老版本（1.12 及以前）只能用 Java 8，新版本（1.17+）要 17 以上，
挑错了游戏会直接黑屏退出，所以这一步很关键。
"""

from __future__ import annotations

import glob
import os
import re
import shutil
import subprocess

_CREATE_NO_WINDOW = 0x08000000 if os.name == "nt" else 0
_EXE = "java.exe" if os.name == "nt" else "java"

_cache = {"key": None, "list": []}


class JavaInfo:
    def __init__(self, path: str, major: int, raw: str = ""):
        self.path = path
        self.major = major
        self.raw = raw

    def label(self) -> str:
        return f"Java {self.major}  ·  {self.path}"

    def __repr__(self):
        return f"<JavaInfo {self.major} {self.path}>"


def _probe(path: str):
    """运行 java -version，从输出里捞出主版本号。"""
    try:
        proc = subprocess.run(
            [path, "-version"],
            capture_output=True,
            timeout=20,
            creationflags=_CREATE_NO_WINDOW,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    text = (proc.stderr or b"").decode("utf-8", "replace")
    if not text.strip():
        text = (proc.stdout or b"").decode("utf-8", "replace")
    match = re.search(r'version "(\d+)(?:\.(\d+))?', text)
    if not match:
        return None
    major = int(match.group(1))
    if major == 1 and match.group(2):
        major = int(match.group(2))
    first_line = next((line.strip() for line in text.splitlines() if line.strip()), "")
    return JavaInfo(path, major, first_line)


def _candidates(extra_paths=()):
    seen = set()
    result = []

    def add(path):
        if not path:
            return
        path = os.path.abspath(path)
        key = os.path.normcase(path)
        if key in seen or not os.path.isfile(path):
            return
        seen.add(key)
        result.append(path)

    for path in extra_paths:
        add(path)

    add(shutil.which("java"))
    for env_name in ("JAVA_HOME", "JDK_HOME"):
        home = os.environ.get(env_name)
        if home:
            add(os.path.join(home, "bin", _EXE))

    patterns = [
        r"C:\Program Files\Java\*\bin\java.exe",
        r"C:\Program Files\Eclipse Adoptium\*\bin\java.exe",
        r"C:\Program Files\Microsoft\jdk*\bin\java.exe",
        r"C:\Program Files\Zulu\*\bin\java.exe",
        r"C:\Program Files\Amazon Corretto\*\bin\java.exe",
        r"C:\Program Files\BellSoft\*\bin\java.exe",
        r"C:\Program Files\Semeru\*\bin\java.exe",
        r"C:\Program Files (x86)\Java\*\bin\java.exe",
        r"C:\Program Files\*.jdk\bin\java.exe",
        os.path.join(os.environ.get("LOCALAPPDATA", ""), "Programs", "Eclipse Adoptium", "*", "bin", "java.exe"),
        os.path.join(os.environ.get("USERPROFILE", ""), ".jdks", "*", "bin", "java.exe"),
        os.path.join(os.environ.get("USERPROFILE", ""), "scoop", "apps", "*", "*", "bin", "java.exe"),
    ]
    for pattern in patterns:
        for path in glob.glob(pattern):
            add(path)
    return result


def discover(extra_paths=(), refresh: bool = False):
    key = tuple(sorted(os.path.abspath(p) for p in extra_paths if p))
    if not refresh and _cache["key"] == key:
        return list(_cache["list"])
    found = []
    for path in _candidates(extra_paths):
        info = _probe(path)
        if info:
            found.append(info)
    found.sort(key=lambda j: j.major)
    _cache["key"] = key
    _cache["list"] = found
    return list(found)


def pick(required_major: int = 0, override: str = "", extra_paths=(), refresh: bool = False):
    """挑一款 Java：优先精确匹配主版本，其次挑能满足要求的最低版本。"""
    if override and os.path.isfile(override):
        info = _probe(override)
        if info:
            return info
        return JavaInfo(override, 0, "未识别的 Java")

    javas = discover(extra_paths, refresh)
    if not javas:
        return None

    if required_major and required_major <= 8:
        eights = [j for j in javas if j.major == 8]
        if eights:
            return eights[0]
        older = [j for j in javas if j.major < 8]
        return older[-1] if older else javas[0]

    if required_major:
        exact = [j for j in javas if j.major == required_major]
        if exact:
            return exact[0]
        newer = [j for j in javas if j.major > required_major]
        if newer:
            return newer[0]
    return javas[-1]


def runtime_paths(game_dir: str):
    """收集启动器自带/官方下载的 Java（.minecraft\\runtime 下面那些）。"""
    paths = []
    bases = [game_dir]
    appdata = os.environ.get("APPDATA")
    if appdata:
        bases.append(os.path.join(appdata, ".minecraft"))
    for base in bases:
        runtime = os.path.join(base, "runtime")
        if not os.path.isdir(runtime):
            continue
        for name in os.listdir(runtime):
            candidate = os.path.join(runtime, name, "bin", _EXE)
            if os.path.isfile(candidate):
                paths.append(candidate)
    return paths

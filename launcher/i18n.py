# -*- coding: utf-8 -*-
"""界面文字的翻译表。界面代码里一律写中文原文，需要英文时到这里查表。"""

from __future__ import annotations

_LANG = "zh"

# 左边是界面里写的中文原文，右边是英文翻译
EN = {
    # ---------- 主界面 ----------
    "{} 启动器  v{}": "{} Launcher  v{}",
    "轻量 Minecraft 启动器": "Lightweight Minecraft Launcher",
    "安装新版本": "Install Version",
    "模组下载": "Download Mods",
    "设置": "Settings",
    "关于": "About",
    "关于 MCLite": "About MCLite",
    "游戏版本": "Versions",
    "刷新": "Refresh",
    "版本": "Version",
    "类型": "Type",
    "自动": "Auto",
    "待下载": "Pending",
    "打开游戏目录": "Open Game Folder",
    "离线用户名": "Username",
    "内存": "Memory",
    "Java 版本": "Java",
    "自动选择（推荐）": "Auto (recommended)",
    "重新检测": "Detect Again",
    "启 动 游 戏": "L A U N C H",
    "启动中…": "Starting…",
    "请稍候…": "Please wait…",
    "运行日志": "Log",
    "清空": "Clear",
    "就绪": "Ready",
    "游戏目录：{}": "Game folder: {}",
    "没有找到已安装的版本，点右上角「安装新版本」下载一个吧":
        "No installed version found. Click \"Install Version\" at the top right.",
    "已选择 {}  ·  将使用 Java {}": "Selected {}  ·  using Java {}",
    "已选择 {}  ·  没找到可用的 Java": "Selected {}  ·  no usable Java found",
    "目录不存在": "Folder Not Found",
    "找不到游戏目录：\n{}": "Game folder not found:\n{}",
    "检测到 Java：{}": "Java found: {}",
    "[错误] 没检测到任何 Java，请安装 Java 或在设置里手动指定":
        "[ERROR] No Java found. Install Java or set it in Settings.",
    "提示": "Notice",
    "游戏已经在运行了": "The game is already running",
    "先在左边选一个版本": "Pick a version on the left first",
    "内存要填数字": "Memory must be a number",
    "内存至少 512 MB": "Memory must be at least 512 MB",
    "正在启动 {} …": "Starting {} …",
    "启动失败": "Launch failed",
    "==== 准备启动 {} ====": "==== Preparing to launch {} ====",
    "使用 Java {}：{}": "Using Java {}: {}",
    "启动命令：{}": "Command: {}",
    "[完成] 游戏进程已启动（PID {}），日志同时写入 {}":
        "[OK] Game process started (PID {}), log written to {}",
    "没找到可用的 Java，请先安装 Java 或在设置里指定 java.exe":
        "No usable Java found. Install Java or specify java.exe in Settings.",
    "这个版本需要 Java {} 以上，当前只有 Java {}":
        "This version needs Java {} or newer, but only Java {} was found.",
    "[错误] 启动失败：{}": "[ERROR] Launch failed: {}",
    "[错误] 读取游戏输出出错：{}": "[ERROR] Failed to read game output: {}",
    "[完成] 游戏已正常退出": "[OK] Game exited normally",
    "游戏已退出": "Game exited",
    "[错误] 游戏异常退出（代码 {}），详细日志：{}": "[ERROR] Game crashed (code {}), log file: {}",
    "游戏异常退出": "Game crashed",
    "退出代码 {}\n\n详细日志：\n{}": "Exit code {}\n\nLog file:\n{}",
    "确认退出": "Confirm Exit",
    "游戏还在运行，确定要关闭启动器吗？\n（游戏不会跟着关闭）":
        "The game is still running. Close the launcher?\n(The game will keep running.)",
    "[界面] {}": "[UI] {}",
    "一个用 Python 标准库写的轻量 Minecraft 启动器。\n"
    "• 自动扫描本机已安装的版本\n"
    "• 自动挑选合适的 Java（老版本用 8，新版本用 17+）\n"
    "• 离线登录（用户名随便填，单人游戏需要）\n"
    "• 一键从 Modrinth 下载模组\n"
    "• 界面支持中文 / English\n\n"
    "本软件与 Mojang、Microsoft 没有任何关系。\n"
    "请购买正版 Minecraft 支持开发者。":
        "A lightweight Minecraft launcher written with the Python standard library.\n"
        "• Scans installed versions automatically\n"
        "• Picks the right Java (8 for old versions, 17+ for new ones)\n"
        "• Offline login (any username works)\n"
        "• One-click mod downloads from Modrinth\n"
        "• Chinese / English UI\n\n"
        "This project is not affiliated with Mojang or Microsoft.\n"
        "Please buy Minecraft to support its developers.",

    # ---------- 进度 ----------
    "{} / {} 个文件  ·  {} / {}": "{} / {} files  ·  {} / {}",
    "  ·  正在下载 {}": "  ·  downloading {}",

    # ---------- 安装新版本 ----------
    "正在获取版本列表…": "Fetching version list…",
    "搜索": "Search",
    "包含快照与远古版本": "Include snapshots & old versions",
    "发布时间": "Released",
    "状态": "Status",
    "已安装": "Installed",
    "共 {} 个版本可选": "{} versions available",
    "获取版本列表失败：{}": "Failed to fetch version list: {}",
    "没有匹配的版本": "No matching version",
    "安装所选版本": "Install Selected",
    "安装中…": "Installing…",
    "先在上面选一个版本": "Select a version above first",
    "关闭": "Close",
    "==== 开始安装 {} ====": "==== Installing {} ====",
    "正在获取版本信息…": "Fetching version info…",
    "[完成] {} 安装完成": "[OK] {} installed",
    "{} 安装完成，可以启动啦": "{} installed — ready to launch",
    "[错误] 安装 {} 失败：{}": "[ERROR] Failed to install {}: {}",
    "安装失败：{}": "Install failed: {}",

    # ---------- 模组下载 ----------
    "正在搜索…": "Searching…",
    "原版": "vanilla",
    "目标：{}": "Target: {}",
    "模组": "Mod",
    "作者": "Author",
    "下载量": "Downloads",
    "说明": "Description",
    "安装所选模组": "Install Selected",
    "下载中…": "Downloading…",
    "打开 mods 文件夹": "Open mods Folder",
    "找到 {} 个模组": "{} mods found",
    "没有找到模组": "No mods found",
    "搜索失败：{}": "Search failed: {}",
    "先选一个模组": "Select a mod first",
    "原版装模组要先装 Forge 或 Fabric": "Install Forge or Fabric before adding mods to vanilla.",
    "正在下载 {} …": "Downloading {} …",
    "已安装：{}": "Installed: {}",
    "这个模组没有适配 {} 的文件": "No compatible file for {}",
    "[完成] 模组已放进 mods 文件夹：{}": "[OK] Mod saved to the mods folder: {}",
    "[错误] 下载模组失败：{}": "[ERROR] Failed to download mod: {}",
    "下载失败：{}": "Download failed: {}",

    # ---------- 设置 ----------
    "语言": "Language",
    "切换后界面立刻变成所选语言": "The UI switches right after saving",
    "游戏目录": "Game folder",
    "浏览": "Browse",
    "下载源": "Download source",
    "official = 官方；bmclapi = 国内镜像": "official = Mojang; bmclapi = China mirror",
    "下载线程": "Threads",
    "下载线程数，网络差就调小": "Download threads; lower it if the network is flaky",
    "下载线程要填数字": "Threads must be a number",
    "强制 Java": "Force Java",
    "「强制 Java」留空表示自动挑选；一般不用填。":
        "Leave \"Force Java\" empty for automatic selection.",
    "保存": "Save",
    "取消": "Cancel",
    "设置已保存": "Settings saved",
    "这个目录不存在：\n{}": "This folder does not exist:\n{}",
    "选择 java.exe": "Select java.exe",
    "Java 可执行文件": "Java executable",
    "所有文件": "All files",
}


def set_lang(lang: str):
    global _LANG
    _LANG = "en" if str(lang).lower().startswith("en") else "zh"


def get_lang() -> str:
    return _LANG


def t(text: str) -> str:
    """翻译一句静态文字。找不到译文就原样返回，不会崩。"""
    if _LANG == "en":
        return EN.get(text, text)
    return text


def tf(text: str, *args, **kwargs) -> str:
    """翻译一句带占位符的文字，然后再填参数。"""
    template = t(text)
    try:
        return template.format(*args, **kwargs)
    except (IndexError, KeyError):
        return text

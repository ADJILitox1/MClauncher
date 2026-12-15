# -*- coding: utf-8 -*-
"""MCLite 主界面：版本列表 + 一键启动 + 安装新版本 + 模组下载 + 设置（中英双语）。"""

from __future__ import annotations

import os
import queue
import threading
import time
import tkinter as tk
from tkinter import filedialog, messagebox, scrolledtext, ttk

from . import APP_NAME, APP_VERSION
from . import config as cfgmod
from . import i18n, mods, net
from .i18n import t, tf
from .install import Installer
from .java import discover, pick, runtime_paths
from .launch import build_command, start_process
from .version import load_version, save_json, scan_installed

C = {
    "bg": "#f2f4f7",
    "card": "#ffffff",
    "text": "#1f2329",
    "muted": "#8a8f99",
    "accent": "#2f6fed",
    "accent_dark": "#245bd0",
    "border": "#e3e6eb",
    "good": "#1f9d63",
    "warn": "#d97706",
    "log_bg": "#1e2229",
    "log_fg": "#d7dce3",
}

FONT = ("Microsoft YaHei UI", 10)
FONT_SMALL = ("Microsoft YaHei UI", 9)
FONT_TITLE = ("Microsoft YaHei UI", 13, "bold")
FONT_BIG = ("Microsoft YaHei UI", 13, "bold")


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.cfg = cfgmod.Config()
        i18n.set_lang(self.cfg.get("language"))
        self.messages = queue.Queue()
        self.versions = []
        self.selected_id = ""
        self.process = None
        self.java_labels = {}
        self.busy = False
        self._log_lines = []

        self._apply_title()
        self.geometry("1120x720")
        self.minsize(980, 640)
        self.configure(bg=C["bg"])
        self._center()

        self._setup_style()
        self._build()
        self.refresh_versions()
        self.reload_java_list()
        self.after(80, self._drain)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

    # ---------------- 基础设施 ----------------
    def _apply_title(self):
        self.title(tf("{} 启动器  v{}", APP_NAME, APP_VERSION))

    def _center(self):
        self.update_idletasks()
        width, height = 1120, 720
        x = max(0, (self.winfo_screenwidth() - width) // 2)
        y = max(0, (self.winfo_screenheight() - height) // 2 - 20)
        self.geometry(f"{width}x{height}+{x}+{y}")

    def _setup_style(self):
        style = ttk.Style(self)
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass
        style.configure(".", font=FONT, background=C["bg"], foreground=C["text"])
        style.configure("TFrame", background=C["bg"])
        style.configure("Card.TFrame", background=C["card"])
        style.configure("TLabel", background=C["bg"], foreground=C["text"])
        style.configure("Card.TLabel", background=C["card"], foreground=C["text"])
        style.configure("Muted.TLabel", background=C["bg"], foreground=C["muted"], font=FONT_SMALL)
        style.configure("CardMuted.TLabel", background=C["card"], foreground=C["muted"], font=FONT_SMALL)
        style.configure("Title.TLabel", background=C["card"], foreground=C["text"], font=FONT_TITLE)
        style.configure("Treeview", background=C["card"], fieldbackground=C["card"], rowheight=32,
                        borderwidth=0, font=FONT)
        style.configure("Treeview.Heading", background=C["bg"], foreground=C["muted"],
                        font=FONT_SMALL, borderwidth=0, relief="flat")
        style.map("Treeview", background=[("selected", C["accent"])],
                  foreground=[("selected", "#ffffff")])
        style.map("Treeview.Heading", background=[("active", C["bg"])])
        style.configure("TEntry", padding=5)
        style.configure("TCombobox", padding=5)
        style.configure("TButton", padding=(12, 6))
        style.configure("Horizontal.TProgressbar", background=C["accent"],
                        troughcolor=C["border"], borderwidth=0, thickness=10)
        style.configure("Card.TCheckbutton", background=C["card"])

    def post(self, kind, payload=None):
        self.messages.put((kind, payload))

    def _drain(self):
        try:
            while True:
                kind, payload = self.messages.get_nowait()
                if kind == "log":
                    self.log(payload)
                elif kind == "progress":
                    self._update_progress(*payload)
                elif kind == "ui":
                    try:
                        payload()
                    except tk.TclError as error:
                        # 弹窗被用户关掉后，残留的回调会报 invalid command name，忽略就好
                        if "invalid command name" not in str(error):
                            self.log(tf("[界面] {}", error))
                    except Exception as error:  # noqa: BLE001
                        self.log(tf("[界面] {}", error))
                elif kind == "refresh":
                    self.refresh_versions()
                elif kind == "busy":
                    self._set_busy(payload)
        except queue.Empty:
            pass
        self.after(80, self._drain)

    # ---------------- 界面搭建 ----------------
    def _build(self):
        self._build_header()
        body = tk.Frame(self, bg=C["bg"])
        body.pack(fill="both", expand=True, padx=16, pady=(12, 0))
        self._build_left(body)
        self._build_right(body)
        self._build_status()

    def _build_header(self):
        header = tk.Frame(self, bg=C["accent"], height=58)
        header.pack(fill="x")
        header.pack_propagate(False)

        tk.Label(header, text=APP_NAME, bg=C["accent"], fg="#ffffff",
                 font=("Microsoft YaHei UI", 16, "bold")).pack(side="left", padx=(20, 8))
        tk.Label(header, text=t("轻量 Minecraft 启动器"), bg=C["accent"], fg="#d5e3ff",
                 font=FONT_SMALL).pack(side="left", pady=(6, 0))

        tk.Button(header, text=t("安装新版本"), command=self.open_install_dialog,
                  bg="#4a83f5", fg="white", activebackground="#3d73e0", activeforeground="white",
                  relief="flat", bd=0, padx=16, pady=6, cursor="hand2", font=FONT).pack(side="right", padx=(8, 20))
        tk.Button(header, text=t("模组下载"), command=self.open_mods_dialog,
                  bg="#4a83f5", fg="white", activebackground="#3d73e0", activeforeground="white",
                  relief="flat", bd=0, padx=16, pady=6, cursor="hand2", font=FONT).pack(side="right", padx=(0, 8))
        tk.Button(header, text=t("设置"), command=self.open_settings,
                  bg="#4a83f5", fg="white", activebackground="#3d73e0", activeforeground="white",
                  relief="flat", bd=0, padx=16, pady=6, cursor="hand2", font=FONT).pack(side="right")
        tk.Button(header, text=t("关于"), command=self.open_about,
                  bg=C["accent"], fg="#d5e3ff", activebackground="#3d73e0", activeforeground="white",
                  relief="flat", bd=0, padx=10, pady=6, cursor="hand2", font=FONT).pack(side="right")

    def _card(self, parent, **kwargs):
        return tk.Frame(parent, bg=C["card"], highlightbackground=C["border"],
                        highlightthickness=1, **kwargs)

    def _build_left(self, parent):
        card = self._card(parent, width=360)
        card.pack(side="left", fill="y")
        card.pack_propagate(False)

        head = tk.Frame(card, bg=C["card"])
        head.pack(fill="x", padx=14, pady=(14, 6))
        ttk.Label(head, text=t("游戏版本"), style="Title.TLabel").pack(side="left")
        tk.Button(head, text=t("刷新"), command=self.refresh_versions, bg=C["card"], fg=C["accent"],
                  relief="flat", bd=0, cursor="hand2", font=FONT_SMALL).pack(side="right")

        holder = tk.Frame(card, bg=C["card"])
        holder.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        self.tree = ttk.Treeview(holder, columns=("loader", "java"), show="tree headings",
                                 selectmode="browse")
        self.tree.heading("#0", text=t("版本"))
        self.tree.heading("loader", text=t("类型"))
        self.tree.heading("java", text="Java")
        self.tree.column("#0", width=212, anchor="w")
        self.tree.column("loader", width=62, anchor="center")
        self.tree.column("java", width=46, anchor="center")
        scroll = ttk.Scrollbar(holder, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.tree.bind("<<TreeviewSelect>>", self._on_select)
        self.tree.bind("<Double-1>", lambda _e: self.do_launch())

        foot = tk.Frame(card, bg=C["card"])
        foot.pack(fill="x", padx=14, pady=(0, 14))
        tk.Button(foot, text=t("打开游戏目录"), command=self.open_game_dir, bg=C["card"], fg=C["muted"],
                  relief="flat", bd=0, cursor="hand2", font=FONT_SMALL).pack(side="left")

    def _build_right(self, parent):
        right = tk.Frame(parent, bg=C["bg"])
        right.pack(side="left", fill="both", expand=True, padx=(12, 0))

        # 账号 / 内存
        account = self._card(right)
        account.pack(fill="x")
        row = tk.Frame(account, bg=C["card"])
        row.pack(fill="x", padx=16, pady=14)

        ttk.Label(row, text=t("离线用户名"), style="Card.TLabel").pack(side="left")
        self.var_username = tk.StringVar(value=self.cfg.get("username") or "Steve")
        ttk.Entry(row, textvariable=self.var_username, width=20).pack(side="left", padx=(10, 26))

        ttk.Label(row, text=t("内存"), style="Card.TLabel").pack(side="left")
        self.var_memory = tk.StringVar(value=str(self.cfg.get("memory_mb") or 4096))
        ttk.Spinbox(row, from_=512, to=32768, increment=512, width=7,
                    textvariable=self.var_memory).pack(side="left", padx=(10, 6))
        ttk.Label(row, text="MB", style="CardMuted.TLabel").pack(side="left")

        # Java 选择
        java_row = tk.Frame(account, bg=C["card"])
        java_row.pack(fill="x", padx=16, pady=(0, 14))
        ttk.Label(java_row, text=t("Java 版本"), style="Card.TLabel").pack(side="left")
        self.var_java = tk.StringVar(value=t("自动选择（推荐）"))
        self.java_box = ttk.Combobox(java_row, textvariable=self.var_java, state="readonly", width=52)
        self.java_box.pack(side="left", padx=(10, 10))
        tk.Button(java_row, text=t("重新检测"), command=self.reload_java_list, bg=C["card"],
                  fg=C["accent"], relief="flat", bd=0, cursor="hand2", font=FONT_SMALL).pack(side="left")

        # 启动按钮
        self.btn_launch = tk.Button(right, text=t("启 动 游 戏"), command=self.do_launch,
                                    bg=C["accent"], fg="white", activebackground=C["accent_dark"],
                                    activeforeground="white", relief="flat", bd=0,
                                    font=FONT_BIG, cursor="hand2", height=2)
        self.btn_launch.pack(fill="x", pady=12)

        # 进度
        progress_wrap = tk.Frame(right, bg=C["bg"])
        progress_wrap.pack(fill="x")
        self.progress = ttk.Progressbar(progress_wrap, mode="determinate", maximum=100)
        self.progress.pack(fill="x")
        self.var_progress = tk.StringVar(value="")
        ttk.Label(progress_wrap, textvariable=self.var_progress, style="Muted.TLabel").pack(anchor="w", pady=4)

        # 日志
        log_card = self._card(right)
        log_card.pack(fill="both", expand=True, pady=(4, 12))
        log_head = tk.Frame(log_card, bg=C["card"])
        log_head.pack(fill="x", padx=14, pady=(10, 0))
        ttk.Label(log_head, text=t("运行日志"), style="Card.TLabel").pack(side="left")
        tk.Button(log_head, text=t("清空"), command=self.clear_log, bg=C["card"], fg=C["muted"],
                  relief="flat", bd=0, cursor="hand2", font=FONT_SMALL).pack(side="right")

        self.log_widget = scrolledtext.ScrolledText(
            log_card, bg=C["log_bg"], fg=C["log_fg"], insertbackground=C["log_fg"],
            relief="flat", bd=0, font=("Consolas", 9), wrap="word", padx=10, pady=8, height=14,
        )
        self.log_widget.pack(fill="both", expand=True, padx=12, pady=(6, 12))
        self.log_widget.configure(state="disabled")
        self.log_widget.tag_configure("error", foreground="#ff7b72")
        self.log_widget.tag_configure("ok", foreground="#7ee787")
        self.log_widget.tag_configure("tip", foreground="#8b949e")

    def _build_status(self):
        bar = tk.Frame(self, bg=C["bg"], height=26)
        bar.pack(fill="x", padx=16, pady=(0, 8))
        self.var_status = tk.StringVar(value=t("就绪"))
        ttk.Label(bar, textvariable=self.var_status, style="Muted.TLabel").pack(side="left")
        self.var_game_dir = tk.StringVar(value="")
        ttk.Label(bar, textvariable=self.var_game_dir, style="Muted.TLabel").pack(side="right")

    # ---------------- 日志 / 进度 ----------------
    def log(self, message: str):
        tag = ""
        lowered = message.lower()
        if message.startswith("[错误]") or message.startswith("[ERROR]") \
                or "失败" in message or "failed" in lowered or "Exception" in message:
            tag = "error"
        elif message.startswith("[完成]") or message.startswith("[OK]") or "已启动" in message \
                or "started" in lowered:
            tag = "ok"
        stamp = time.strftime("%H:%M:%S")
        self.log_widget.configure(state="normal")
        self.log_widget.insert("end", f"[{stamp}] {message}\n", tag)
        self.log_widget.see("end")
        self.log_widget.configure(state="disabled")
        self._log_lines.append(message)
        if len(self._log_lines) > 300:
            self._log_lines = self._log_lines[-300:]

    def clear_log(self):
        self._log_lines = []
        self.log_widget.configure(state="normal")
        self.log_widget.delete("1.0", "end")
        self.log_widget.configure(state="disabled")

    def _update_progress(self, files, total_files, done_bytes, total_bytes, current):
        if total_files <= 0:
            self.progress["value"] = 0
            self.var_progress.set("")
            return
        if total_bytes:
            percent = min(100.0, done_bytes * 100.0 / total_bytes)
        else:
            percent = min(100.0, files * 100.0 / total_files)
        self.progress["value"] = percent
        text = tf("{} / {} 个文件  ·  {} / {}", files, total_files,
                  net.human_size(done_bytes), net.human_size(total_bytes))
        if current and percent < 100:
            text += tf("  ·  正在下载 {}", current)
        self.var_progress.set(text)

    def _set_busy(self, busy: bool, text: str = ""):
        self.busy = busy
        if busy:
            self.btn_launch.configure(state="disabled", text=text or t("请稍候…"), bg=C["muted"])
        else:
            self.btn_launch.configure(state="normal", text=t("启 动 游 戏"), bg=C["accent"])
            self.progress["value"] = 0
            self.var_progress.set("")

    # ---------------- 版本 ----------------
    def refresh_versions(self):
        game_dir = self.cfg.get("game_dir")
        self.var_game_dir.set(tf("游戏目录：{}", game_dir))
        self.versions = scan_installed(game_dir)
        for item in self.tree.get_children():
            self.tree.delete(item)
        for item in self.versions:
            java_text = f"{item['java_major']}" if item["java_major"] else t("自动")
            if not item["has_jar"]:
                java_text = t("待下载")
            self.tree.insert("", "end", iid=item["id"], text=item["id"],
                             values=(item["loader"], java_text))
        if not self.versions:
            self.log(t("没有找到已安装的版本，点右上角「安装新版本」下载一个吧"))
        target = self.cfg.get("last_version") or (self.versions[0]["id"] if self.versions else "")
        if target and self.tree.exists(target):
            self.tree.selection_set(target)
            self.tree.focus(target)
            self.selected_id = target
        self._update_status()

    def _on_select(self, _event=None):
        selection = self.tree.selection()
        if not selection:
            return
        self.selected_id = selection[0]
        self._update_status()

    def _update_status(self):
        if not self.selected_id:
            self.var_status.set(t("就绪"))
            return
        item = next((v for v in self.versions if v["id"] == self.selected_id), None)
        if not item:
            self.var_status.set(t("就绪"))
            return
        required = item["java_major"] or 0
        override = self.cfg.java_override(self.selected_id)
        java = pick(required, override, runtime_paths(self.cfg.get("game_dir")))
        if java:
            self.var_status.set(tf("已选择 {}  ·  将使用 Java {}", self.selected_id, java.major))
        else:
            self.var_status.set(tf("已选择 {}  ·  没找到可用的 Java", self.selected_id))

    def current_version(self) -> str:
        selection = self.tree.selection()
        return selection[0] if selection else ""

    def open_game_dir(self):
        path = self.cfg.get("game_dir")
        if os.path.isdir(path):
            os.startfile(path)  # noqa: S606 - 就是用来打开文件夹的
        else:
            messagebox.showwarning(t("目录不存在"), tf("找不到游戏目录：\n{}", path))

    # ---------------- Java ----------------
    def reload_java_list(self):
        javas = discover(runtime_paths(self.cfg.get("game_dir")), refresh=True)
        self.java_labels = {java.label(): java.path for java in javas}
        values = [t("自动选择（推荐）")] + list(self.java_labels.keys())
        self.java_box.configure(values=values)
        if self.var_java.get() not in values:
            self.var_java.set(t("自动选择（推荐）"))
        if javas:
            self.log(tf("检测到 Java：{}", "、".join(f"{j.major}" for j in javas)))
        else:
            self.log(t("[错误] 没检测到任何 Java，请安装 Java 或在设置里手动指定"))
        self._update_status()

    def _chosen_java_override(self) -> str:
        label = self.var_java.get()
        return self.java_labels.get(label, "")

    # ---------------- 语言 ----------------
    def set_language(self, lang: str):
        """切换界面语言：记进配置，然后把界面拆了重搭一遍。"""
        self.cfg.set("language", lang)
        self.cfg.save()
        i18n.set_lang(lang)
        self._rebuild_ui()

    def _rebuild_ui(self):
        saved_log = list(self._log_lines)
        selected = self.selected_id
        self._apply_title()
        for widget in self.winfo_children():
            widget.destroy()
        self._build()
        self.refresh_versions()
        if selected and self.tree.exists(selected):
            self.tree.selection_set(selected)
            self.tree.focus(selected)
            self.selected_id = selected
        self.reload_java_list()
        self.clear_log()
        for line in saved_log:
            self.log(line)

    # ---------------- 启动 ----------------
    def do_launch(self):
        if self.process and self.process.poll() is None:
            messagebox.showinfo(t("提示"), t("游戏已经在运行了"))
            return
        if self.busy:
            return
        version_id = self.current_version()
        if not version_id:
            messagebox.showwarning(t("提示"), t("先在左边选一个版本"))
            return

        username = (self.var_username.get() or "").strip() or "Steve"
        try:
            memory = int(self.var_memory.get())
        except ValueError:
            messagebox.showwarning(t("提示"), t("内存要填数字"))
            return
        if memory < 512:
            messagebox.showwarning(t("提示"), t("内存至少 512 MB"))
            return

        self.cfg.set("username", username)
        self.cfg.set("memory_mb", memory)
        self.cfg.set("last_version", version_id)
        self.cfg.save()

        self._set_busy(True, t("启动中…"))
        self.var_status.set(tf("正在启动 {} …", version_id))
        threading.Thread(target=self._launch_worker, args=(version_id, username, memory), daemon=True).start()

    def _launch_worker(self, version_id, username, memory):
        try:
            game_dir = self.cfg.get("game_dir")
            self.post("log", tf("==== 准备启动 {} ====", version_id))
            version_json = load_version(game_dir, version_id)

            installer = Installer(
                game_dir,
                mirror=self.cfg.get("mirror"),
                threads=int(self.cfg.get("threads") or 8),
                on_log=lambda msg: self.post("log", msg),
                on_progress=lambda *args: self.post("progress", args),
            )
            installer.ensure_version(version_id, version_json)

            required = (version_json.get("javaVersion") or {}).get("majorVersion") or 0
            override = (self._chosen_java_override() or self.cfg.java_override(version_id)
                        or self.cfg.get("java_path"))
            java = pick(required, override, runtime_paths(game_dir), refresh=True)
            if not java:
                raise RuntimeError(t("没找到可用的 Java，请先安装 Java 或在设置里指定 java.exe"))
            if required and java.major < required:
                raise RuntimeError(tf("这个版本需要 Java {} 以上，当前只有 Java {}", required, java.major))

            self.post("log", tf("使用 Java {}：{}", java.major, java.path))
            self.post("progress", (0, 0, 0, 0, ""))
            command = build_command(game_dir, version_id, version_json, java.path, username, memory)
            self.post("log", tf("启动命令：{}", _shorten(" ".join(command), 700)))

            log_file = os.path.join(cfgmod.data_dir(), "logs",
                                    f"game-{version_id}-{time.strftime('%Y%m%d-%H%M%S')}.log")
            process = start_process(command, game_dir, log_file)
            self.process = process
            self.post("log", tf("[完成] 游戏进程已启动（PID {}），日志同时写入 {}", process.pid, log_file))
            threading.Thread(target=self._pipe_output, args=(process, log_file), daemon=True).start()
        except Exception as error:  # noqa: BLE001
            self.post("log", tf("[错误] 启动失败：{}", error))
            self.post("ui", lambda: self._set_busy(False))
            self.post("ui", lambda: messagebox.showerror(t("启动失败"), str(error)))
            self.post("ui", lambda: self.var_status.set(t("启动失败")))

    def _pipe_output(self, process, log_file):
        try:
            handle = open(log_file, "a", encoding="utf-8", errors="replace")
        except OSError:
            handle = None
        try:
            for raw in iter(process.stdout.readline, b""):
                line = _decode(raw).rstrip()
                if not line:
                    continue
                if handle:
                    handle.write(line + "\n")
                    handle.flush()
                self.post("log", line)
        except Exception as error:  # noqa: BLE001
            self.post("log", tf("[错误] 读取游戏输出出错：{}", error))
        finally:
            if handle:
                handle.close()
            code = process.wait()
            self.process = None
            if code == 0:
                self.post("log", t("[完成] 游戏已正常退出"))
                self.post("ui", lambda: messagebox.showinfo(t("提示"), t("游戏已退出")))
            else:
                self.post("log", tf("[错误] 游戏异常退出（代码 {}），详细日志：{}", code, log_file))
                self.post("ui", lambda: messagebox.showerror(
                    t("游戏异常退出"), tf("退出代码 {}\n\n详细日志：\n{}", code, log_file)))
            self.post("ui", lambda: self._set_busy(False))
            self.post("ui", lambda: self.var_status.set(t("就绪")))

    # ---------------- 弹窗 ----------------
    def open_install_dialog(self):
        InstallDialog(self)

    def open_mods_dialog(self):
        ModsDialog(self)

    def open_settings(self):
        SettingsDialog(self)

    def open_about(self):
        messagebox.showinfo(
            t("关于 MCLite"),
            f"{APP_NAME} v{APP_VERSION}\n\n" + t(
                "一个用 Python 标准库写的轻量 Minecraft 启动器。\n"
                "• 自动扫描本机已安装的版本\n"
                "• 自动挑选合适的 Java（老版本用 8，新版本用 17+）\n"
                "• 离线登录（用户名随便填，单人游戏需要）\n"
                "• 一键从 Modrinth 下载模组\n"
                "• 界面支持中文 / English\n\n"
                "本软件与 Mojang、Microsoft 没有任何关系。\n"
                "请购买正版 Minecraft 支持开发者。"
            ),
        )

    def _on_close(self):
        if self.process and self.process.poll() is None:
            if not messagebox.askyesno(t("确认退出"), t("游戏还在运行，确定要关闭启动器吗？\n（游戏不会跟着关闭）")):
                return
        self.cfg.save()
        self.destroy()


class InstallDialog(tk.Toplevel):
    def __init__(self, app: App):
        super().__init__(app)
        self.app = app
        self.title(t("安装新版本"))
        self.geometry("760x600")
        self.configure(bg=C["bg"])
        self.transient(app)
        self.manifest = []
        self.busy = False
        # 窗口被关掉后，后台线程可能还在跑，靠这个标记别再往已销毁的控件写东西
        self._alive = True

        self.var_search = tk.StringVar()
        self.var_snapshots = tk.BooleanVar(value=False)
        self.var_status = tk.StringVar(value=t("正在获取版本列表…"))

        self._build()
        _center_dialog(self, app)
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        threading.Thread(target=self._load_manifest, daemon=True).start()

    def destroy(self):
        self._alive = False
        super().destroy()

    def _post_log(self, message: str):
        if self._alive:
            self.app.post("log", message)

    def _post_progress(self, *args):
        if self._alive:
            self.app.post("ui", lambda: self._progress(*args))

    def _build(self):
        top = tk.Frame(self, bg=C["bg"])
        top.pack(fill="x", padx=16, pady=(14, 8))
        ttk.Label(top, text=t("搜索")).pack(side="left")
        entry = ttk.Entry(top, textvariable=self.var_search, width=26)
        entry.pack(side="left", padx=(8, 14))
        entry.focus_set()
        ttk.Checkbutton(top, text=t("包含快照与远古版本"), variable=self.var_snapshots,
                        command=self._fill).pack(side="left")
        self.var_search.trace_add("write", lambda *_args: self._fill())

        holder = tk.Frame(self, bg=C["card"], highlightbackground=C["border"], highlightthickness=1)
        holder.pack(fill="both", expand=True, padx=16)
        self.tree = ttk.Treeview(holder, columns=("type", "date", "state"),
                                 show="tree headings", selectmode="browse")
        self.tree.heading("#0", text=t("版本"))
        self.tree.heading("type", text=t("类型"))
        self.tree.heading("date", text=t("发布时间"))
        self.tree.heading("state", text=t("状态"))
        self.tree.column("#0", width=240)
        self.tree.column("type", width=90, anchor="center")
        self.tree.column("date", width=150, anchor="center")
        self.tree.column("state", width=110, anchor="center")
        scroll = ttk.Scrollbar(holder, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")

        bottom = tk.Frame(self, bg=C["bg"])
        bottom.pack(fill="x", padx=16, pady=12)
        self.progress = ttk.Progressbar(bottom, mode="determinate", maximum=100)
        self.progress.pack(fill="x")
        ttk.Label(bottom, textvariable=self.var_status, style="Muted.TLabel").pack(anchor="w", pady=(4, 8))

        buttons = tk.Frame(bottom, bg=C["bg"])
        buttons.pack(fill="x")
        self.btn_install = tk.Button(buttons, text=t("安装所选版本"), command=self._install_selected,
                                     bg=C["accent"], fg="white", activebackground=C["accent_dark"],
                                     activeforeground="white", relief="flat", bd=0,
                                     padx=20, pady=8, cursor="hand2", font=FONT)
        self.btn_install.pack(side="right")
        tk.Button(buttons, text=t("关闭"), command=self.destroy, bg=C["card"], fg=C["text"],
                  relief="flat", bd=0, padx=18, pady=8, cursor="hand2", font=FONT).pack(side="right", padx=8)

    def _load_manifest(self):
        try:
            data = net.fetch_manifest(self.app.cfg.get("mirror"))
            self.manifest = data.get("versions", [])
            if not self._alive:
                return
            self.app.post("ui", lambda: self.var_status.set(tf("共 {} 个版本可选", len(self.manifest))))
            self.app.post("ui", self._fill)
        except Exception as error:  # noqa: BLE001
            if self._alive:
                self.app.post("ui", lambda: self.var_status.set(tf("获取版本列表失败：{}", error)))

    def _fill(self):
        keyword = self.var_search.get().strip().lower()
        show_all = self.var_snapshots.get()
        installed = {item["id"] for item in self.app.versions}
        for item in self.tree.get_children():
            self.tree.delete(item)
        count = 0
        for version in self.manifest:
            version_id = version.get("id", "")
            version_type = version.get("type", "")
            if not show_all and version_type != "release":
                continue
            if keyword and keyword not in version_id.lower():
                continue
            date = (version.get("releaseTime") or "")[:10]
            state = t("已安装") if version_id in installed else ""
            self.tree.insert("", "end", iid=version_id, text=version_id,
                             values=(version_type, date, state))
            count += 1
            if count >= 400:
                break
        if count == 0:
            self.var_status.set(t("没有匹配的版本"))

    def _install_selected(self):
        if self.busy:
            return
        selection = self.tree.selection()
        if not selection:
            messagebox.showwarning(t("提示"), t("先在上面选一个版本"), parent=self)
            return
        version_id = selection[0]
        entry = next((v for v in self.manifest if v.get("id") == version_id), None)
        if not entry:
            return
        self.busy = True
        self.btn_install.configure(state="disabled", text=t("安装中…"), bg=C["muted"])
        threading.Thread(target=self._install_worker, args=(entry,), daemon=True).start()

    def _install_worker(self, entry):
        version_id = entry["id"]
        game_dir = self.app.cfg.get("game_dir")
        try:
            self._post_log(tf("==== 开始安装 {} ====", version_id))
            if self._alive:
                self.app.post("ui", lambda: self.var_status.set(t("正在获取版本信息…")))
            version_json = net.fetch_version_json(entry["url"], self.app.cfg.get("mirror"))
            save_json(os.path.join(game_dir, "versions", version_id, version_id + ".json"), version_json)

            installer = Installer(
                game_dir,
                mirror=self.app.cfg.get("mirror"),
                threads=int(self.app.cfg.get("threads") or 8),
                on_log=self._post_log,
                on_progress=self._post_progress,
            )
            installer.ensure_version(version_id, version_json)
            self._post_log(tf("[完成] {} 安装完成", version_id))
            self.app.post("refresh", None)
            if self._alive:
                self.app.post("ui", lambda: self._finish(tf("{} 安装完成，可以启动啦", version_id)))
        except Exception as error:  # noqa: BLE001
            self._post_log(tf("[错误] 安装 {} 失败：{}", version_id, error))
            if self._alive:
                self.app.post("ui", lambda: self._finish(tf("安装失败：{}", error)))

    def _progress(self, files, total_files, done_bytes, total_bytes, current):
        if not self._alive:
            return
        if total_bytes:
            self.progress["value"] = min(100.0, done_bytes * 100.0 / total_bytes)
        elif total_files:
            self.progress["value"] = min(100.0, files * 100.0 / total_files)
        text = tf("{} / {} 个文件  ·  {} / {}", files, total_files,
                  net.human_size(done_bytes), net.human_size(total_bytes))
        if current:
            text += f"  ·  {current}"
        self.var_status.set(text)

    def _finish(self, message):
        if not self._alive:
            return
        self.busy = False
        self.btn_install.configure(state="normal", text=t("安装所选版本"), bg=C["accent"])
        self.var_status.set(message)
        self._fill()


class ModsDialog(tk.Toplevel):
    """从 Modrinth 搜模组、下载到 game_dir/mods。"""

    def __init__(self, app: App):
        super().__init__(app)
        self.app = app
        self.title(t("模组下载"))
        self.geometry("900x620")
        self.configure(bg=C["bg"])
        self.transient(app)
        self.results = []
        self.busy = False
        # 关窗后搜索结果/下载进度还在后台跑，靠这个标记别再碰已销毁的控件
        self._alive = True

        self.var_search = tk.StringVar()
        self.var_status = tk.StringVar(value=t("正在搜索…"))

        self.mc_version, self.loader, self.version_id = self._target()

        self._build()
        _center_dialog(self, app)
        self.protocol("WM_DELETE_WINDOW", self.destroy)
        threading.Thread(target=self._search_worker, args=("",), daemon=True).start()

    def destroy(self):
        self._alive = False
        super().destroy()

    def _post_log(self, message: str):
        if self._alive:
            self.app.post("log", message)

    def _post_status(self, message: str):
        if self._alive:
            self.app.post("ui", lambda: self.var_status.set(message))

    def _target(self):
        """根据左侧选中的版本，推断该搜哪个游戏版本、哪个加载器的模组。"""
        version_id = self.app.selected_id or (self.app.versions[0]["id"] if self.app.versions else "")
        item = next((v for v in self.app.versions if v["id"] == version_id), None)
        loader = mods.loader_key(item["loader"]) if item else ""
        return mods.mc_version_of(version_id), loader, version_id

    def _build(self):
        top = tk.Frame(self, bg=C["bg"])
        top.pack(fill="x", padx=16, pady=(14, 8))
        ttk.Label(top, text=t("搜索")).pack(side="left")
        entry = ttk.Entry(top, textvariable=self.var_search, width=30)
        entry.pack(side="left", padx=(8, 8))
        entry.focus_set()
        entry.bind("<Return>", lambda _e: self.do_search())
        tk.Button(top, text=t("搜索"), command=self.do_search, bg=C["accent"], fg="white",
                  activebackground=C["accent_dark"], activeforeground="white", relief="flat", bd=0,
                  padx=14, pady=4, cursor="hand2", font=FONT).pack(side="left")
        target = f"{self.version_id or '?'}"
        if self.mc_version:
            target += f"  ·  {self.mc_version}"
        target += f"  ·  {self.loader or t('原版')}"
        ttk.Label(top, text=tf("目标：{}", target), style="Muted.TLabel").pack(side="right")

        holder = tk.Frame(self, bg=C["card"], highlightbackground=C["border"], highlightthickness=1)
        holder.pack(fill="both", expand=True, padx=16)
        self.tree = ttk.Treeview(holder, columns=("author", "downloads", "desc"),
                                 show="tree headings", selectmode="browse")
        self.tree.heading("#0", text=t("模组"))
        self.tree.heading("author", text=t("作者"))
        self.tree.heading("downloads", text=t("下载量"))
        self.tree.heading("desc", text=t("说明"))
        self.tree.column("#0", width=250)
        self.tree.column("author", width=110, anchor="w")
        self.tree.column("downloads", width=90, anchor="e")
        self.tree.column("desc", width=380, anchor="w")
        scroll = ttk.Scrollbar(holder, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scroll.set)
        self.tree.pack(side="left", fill="both", expand=True)
        scroll.pack(side="right", fill="y")
        self.tree.bind("<Double-1>", lambda _e: self._install_selected())

        bottom = tk.Frame(self, bg=C["bg"])
        bottom.pack(fill="x", padx=16, pady=12)
        ttk.Label(bottom, textvariable=self.var_status, style="Muted.TLabel").pack(anchor="w", pady=(0, 8))

        buttons = tk.Frame(bottom, bg=C["bg"])
        buttons.pack(fill="x")
        self.btn_install = tk.Button(buttons, text=t("安装所选模组"), command=self._install_selected,
                                     bg=C["accent"], fg="white", activebackground=C["accent_dark"],
                                     activeforeground="white", relief="flat", bd=0,
                                     padx=20, pady=8, cursor="hand2", font=FONT)
        self.btn_install.pack(side="right")
        tk.Button(buttons, text=t("关闭"), command=self.destroy, bg=C["card"], fg=C["text"],
                  relief="flat", bd=0, padx=18, pady=8, cursor="hand2", font=FONT).pack(side="right", padx=8)
        tk.Button(buttons, text=t("打开 mods 文件夹"), command=self._open_mods_dir, bg=C["card"],
                  fg=C["accent"], relief="flat", bd=0, padx=14, pady=8, cursor="hand2",
                  font=FONT_SMALL).pack(side="left")

    # ---------- 搜索 ----------
    def do_search(self):
        if self.busy:
            return
        keyword = self.var_search.get().strip()
        self.var_status.set(t("正在搜索…"))
        threading.Thread(target=self._search_worker, args=(keyword,), daemon=True).start()

    def _search_worker(self, keyword):
        try:
            data = mods.search(keyword, self.mc_version, self.loader)
            hits = data.get("hits") or []
            if self._alive:
                self.app.post("ui", lambda: self._fill(hits))
        except Exception as error:  # noqa: BLE001
            self._post_status(tf("搜索失败：{}", error))

    def _fill(self, hits):
        if not self._alive:
            return
        self.results = hits
        for item in self.tree.get_children():
            self.tree.delete(item)
        for hit in hits:
            author = hit.get("author") or ""
            downloads = hit.get("downloads") or 0
            desc = (hit.get("description") or "").replace("\n", " ")
            if len(desc) > 70:
                desc = desc[:70] + " …"
            self.tree.insert("", "end", iid=hit.get("project_id") or hit.get("slug"),
                             text=hit.get("title") or hit.get("slug") or "",
                             values=(author, f"{downloads:,}", desc))
        self.var_status.set(tf("找到 {} 个模组", len(hits)) if hits else t("没有找到模组"))

    # ---------- 安装 ----------
    def _install_selected(self):
        if self.busy:
            return
        selection = self.tree.selection()
        if not selection:
            messagebox.showwarning(t("提示"), t("先选一个模组"), parent=self)
            return
        hit = next((h for h in self.results
                    if (h.get("project_id") or h.get("slug")) == selection[0]), None)
        if not hit:
            return
        if not self.loader:
            messagebox.showwarning(t("提示"), t("原版装模组要先装 Forge 或 Fabric"), parent=self)
            return
        self.busy = True
        self.btn_install.configure(state="disabled", text=t("下载中…"), bg=C["muted"])
        threading.Thread(target=self._install_worker, args=(hit,), daemon=True).start()

    def _install_worker(self, hit):
        title = hit.get("title") or hit.get("slug") or ""
        project_id = hit.get("project_id") or hit.get("slug")
        try:
            self._post_status(tf("正在下载 {} …", title))
            filename = mods.install(
                self.app.cfg.get("game_dir"), project_id, self.mc_version, self.loader,
                on_progress=self._file_progress,
            )
            if not filename:
                if self._alive:
                    self.app.post("ui", lambda: self._finish(
                        tf("这个模组没有适配 {} 的文件", self.mc_version or "?")))
                return
            self._post_log(tf("[完成] 模组已放进 mods 文件夹：{}", filename))
            if self._alive:
                self.app.post("ui", lambda: self._finish(tf("已安装：{}", filename)))
        except Exception as error:  # noqa: BLE001
            self._post_log(tf("[错误] 下载模组失败：{}", error))
            if self._alive:
                self.app.post("ui", lambda: self._finish(tf("下载失败：{}", error)))

    def _file_progress(self, done, total):
        if not self._alive:
            return
        if total:
            text = f"{net.human_size(done)} / {net.human_size(total)}"
        else:
            text = net.human_size(done)
        self.app.post("ui", lambda: self.var_status.set(text))

    def _finish(self, message):
        if not self._alive:
            return
        self.busy = False
        self.btn_install.configure(state="normal", text=t("安装所选模组"), bg=C["accent"])
        self.var_status.set(message)

    def _open_mods_dir(self):
        path = mods.mods_dir(self.app.cfg.get("game_dir"))
        try:
            os.makedirs(path, exist_ok=True)
            os.startfile(path)  # noqa: S606
        except OSError as error:
            messagebox.showwarning(t("提示"), str(error), parent=self)


class SettingsDialog(tk.Toplevel):
    def __init__(self, app: App):
        super().__init__(app)
        self.app = app
        self.title(t("设置"))
        self.geometry("620x480")
        self.configure(bg=C["bg"])
        self.transient(app)
        self.grab_set()

        self.var_game_dir = tk.StringVar(value=app.cfg.get("game_dir"))
        self.var_mirror = tk.StringVar(value=app.cfg.get("mirror") or "official")
        self.var_threads = tk.StringVar(value=str(app.cfg.get("threads") or 8))
        self.var_java = tk.StringVar(value=app.cfg.get("java_path") or "")
        self.var_language = tk.StringVar(value="中文" if i18n.get_lang() == "zh" else "English")

        self._build()
        _center_dialog(self, app)

    def _row(self, parent, label, widget_builder):
        row = tk.Frame(parent, bg=C["card"])
        row.pack(fill="x", padx=18, pady=10)
        ttk.Label(row, text=label, style="Card.TLabel", width=12).pack(side="left")
        widget_builder(row)

    def _build(self):
        card = tk.Frame(self, bg=C["card"], highlightbackground=C["border"], highlightthickness=1)
        card.pack(fill="both", expand=True, padx=16, pady=16)

        def game_dir_row(row):
            ttk.Entry(row, textvariable=self.var_game_dir).pack(side="left", fill="x", expand=True)
            tk.Button(row, text=t("浏览"), command=self._pick_game_dir, bg=C["card"], fg=C["accent"],
                      relief="flat", bd=0, cursor="hand2").pack(side="left", padx=8)

        def mirror_row(row):
            ttk.Combobox(row, textvariable=self.var_mirror, state="readonly", width=24,
                         values=["official", "bmclapi"]).pack(side="left")
            ttk.Label(row, text=t("official = 官方；bmclapi = 国内镜像"), style="CardMuted.TLabel").pack(
                side="left", padx=10)

        def threads_row(row):
            ttk.Spinbox(row, from_=1, to=32, width=6, textvariable=self.var_threads).pack(side="left")
            ttk.Label(row, text=t("下载线程数，网络差就调小"), style="CardMuted.TLabel").pack(side="left", padx=10)

        def java_row(row):
            ttk.Entry(row, textvariable=self.var_java).pack(side="left", fill="x", expand=True)
            tk.Button(row, text=t("浏览"), command=self._pick_java, bg=C["card"], fg=C["accent"],
                      relief="flat", bd=0, cursor="hand2").pack(side="left", padx=8)

        def language_row(row):
            ttk.Combobox(row, textvariable=self.var_language, state="readonly", width=24,
                         values=["中文", "English"]).pack(side="left")
            ttk.Label(row, text=t("切换后界面立刻变成所选语言"), style="CardMuted.TLabel").pack(
                side="left", padx=10)

        self._row(card, t("语言"), language_row)
        self._row(card, t("游戏目录"), game_dir_row)
        self._row(card, t("下载源"), mirror_row)
        self._row(card, t("下载线程"), threads_row)
        self._row(card, t("强制 Java"), java_row)
        ttk.Label(card, text=t("「强制 Java」留空表示自动挑选；一般不用填。"),
                  style="CardMuted.TLabel").pack(anchor="w", padx=18, pady=(0, 8))

        buttons = tk.Frame(self, bg=C["bg"])
        buttons.pack(fill="x", padx=16, pady=(0, 16))
        tk.Button(buttons, text=t("保存"), command=self._save, bg=C["accent"], fg="white",
                  activebackground=C["accent_dark"], activeforeground="white", relief="flat",
                  bd=0, padx=24, pady=8, cursor="hand2", font=FONT).pack(side="right")
        tk.Button(buttons, text=t("取消"), command=self.destroy, bg=C["card"], fg=C["text"],
                  relief="flat", bd=0, padx=20, pady=8, cursor="hand2", font=FONT).pack(side="right", padx=8)

    def _pick_game_dir(self):
        path = filedialog.askdirectory(parent=self, initialdir=self.var_game_dir.get() or os.getcwd())
        if path:
            self.var_game_dir.set(os.path.normpath(path))

    def _pick_java(self):
        path = filedialog.askopenfilename(parent=self, title=t("选择 java.exe"),
                                          filetypes=[(t("Java 可执行文件"), "java.exe"), (t("所有文件"), "*.*")])
        if path:
            self.var_java.set(os.path.normpath(path))

    def _save(self):
        game_dir = os.path.normpath(self.var_game_dir.get().strip())
        if not os.path.isdir(game_dir):
            messagebox.showwarning(t("提示"), tf("这个目录不存在：\n{}", game_dir), parent=self)
            return
        try:
            threads = max(1, min(32, int(self.var_threads.get())))
        except ValueError:
            messagebox.showwarning(t("提示"), t("下载线程要填数字"), parent=self)
            return
        new_lang = "zh" if self.var_language.get() == "中文" else "en"
        changed = new_lang != i18n.get_lang()

        self.app.cfg.set("game_dir", game_dir)
        self.app.cfg.set("mirror", self.var_mirror.get())
        self.app.cfg.set("threads", threads)
        self.app.cfg.set("java_path", self.var_java.get().strip())
        self.app.cfg.save()
        self.app.log(t("设置已保存"))
        self.destroy()

        if changed:
            # 先把弹窗关掉再重建主界面，顺序反了会自杀式销毁
            self.app.after(60, lambda: self.app.set_language(new_lang))
        else:
            self.app.refresh_versions()
            self.app.reload_java_list()


def _center_dialog(window: tk.Toplevel, parent: tk.Misc):
    """把小弹窗挪到主窗口中间偏上，别一开就贴在屏幕角上。"""
    window.update_idletasks()
    width, height = window.winfo_width(), window.winfo_height()
    x = parent.winfo_rootx() + (parent.winfo_width() - width) // 2
    y = parent.winfo_rooty() + max(20, (parent.winfo_height() - height) // 3)
    window.geometry(f"+{max(0, x)}+{max(0, y)}")
    window.lift()


def _decode(raw: bytes) -> str:
    for encoding in ("utf-8", "gbk"):
        try:
            return raw.decode(encoding)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", "replace")


def _shorten(text: str, limit: int) -> str:
    return text if len(text) <= limit else text[:limit] + " …"


def main():
    if os.name == "nt":
        try:
            from ctypes import windll

            windll.shcore.SetProcessDpiAwareness(1)
        except Exception:  # noqa: BLE001
            pass
    app = App()
    app.mainloop()

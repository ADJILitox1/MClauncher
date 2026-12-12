# -*- coding: utf-8 -*-
"""MCLite 入口。双击 启动MCLite.bat，或者命令行里 python main.py。"""

import os
import sys
import traceback

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from launcher.ui import main  # noqa: E402

if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001 - 兜底：把崩溃写进日志，别让窗口一闪就没
        from launcher import config as cfg

        crash_log = os.path.join(cfg.data_dir(), "crash.log")
        with open(crash_log, "a", encoding="utf-8") as handle:
            handle.write(traceback.format_exc() + "\n")
        try:
            import tkinter.messagebox as mb

            mb.showerror("MCLite 崩溃了", f"错误已记录到：\n{crash_log}\n\n{traceback.format_exc()[-800:]}")
        except Exception:  # noqa: BLE001
            pass
        raise

# 文件：utils/training_dialog.py
import os
import sys
import tkinter as tk
from tkinter import ttk

ROOT = os.path.abspath(os.path.join(__file__, "..", ".."))
if ROOT not in sys.path:
    sys.path.append(ROOT)

from utils.recognizer_facenet import (
    get_build_progress, centroids_count, reset_and_start_build
)

class TrainingDialog(tk.Toplevel):
    def __init__(self, master, full_reset=True):
        super().__init__(master)
        self.title("模型训练（向量库重建）")
        self.resizable(False, False)
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        # UI
        frm = ttk.Frame(self, padding=12)
        frm.grid(row=0, column=0, sticky="nsew")

        self.lbl = ttk.Label(frm, text="准备开始…")
        self.lbl.grid(row=0, column=0, sticky="w")

        self.pb = ttk.Progressbar(frm, orient="horizontal", length=360, mode="determinate")
        self.pb.grid(row=1, column=0, pady=8, sticky="ew")

        self.pct = ttk.Label(frm, text="0%")
        self.pct.grid(row=1, column=1, padx=(8,0))

        btns = ttk.Frame(frm)
        btns.grid(row=2, column=0, columnspan=2, pady=8, sticky="e")
        self.btn_close = ttk.Button(btns, text="关闭", command=self._on_close, state="disabled")
        self.btn_close.grid(row=0, column=1, padx=(8,0))

        # 开始重建（不在 UI 线程里做重活，仅触发后台任务）
        try:
            self.lbl.config(text="开始重建向量库…" + ("（全量）" if full_reset else "（增量）"))
            reset_and_start_build(full_reset=full_reset)
        except Exception as e:
            self.lbl.config(text=f"启动失败：{e}")
            self.btn_close.config(state="normal")
            return

        # 轮询进度
        self._poll()

    def _poll(self):
        built, total, building = get_build_progress()
        # 有时 total 可能暂时为 0（目录扫描未完成），做个保护
        if total <= 0:
            self.pb.configure(maximum=1, value=0)
            self.pct.config(text="0%")
            self.lbl.config(text="正在统计数据…")
        else:
            # 进度条
            self.pb.configure(maximum=total, value=built)
            pct = int(built * 100 / max(1, total))
            self.pct.config(text=f"{pct}%")
            self.lbl.config(text=f"正在构建向量库（{built}/{total}）…")

        if building:
            # 继续轮询
            self.after(200, self._poll)
        else:
            # 结束
            cnt = centroids_count()
            if cnt > 0:
                self.lbl.config(text=f"完成！可用向量数：{cnt}")
            else:
                self.lbl.config(text="完成，但未生成可用向量，请检查照片质量/是否有人脸。")
            self.btn_close.config(state="normal")

    def _on_close(self):
        try:
            self.destroy()
        except:
            pass

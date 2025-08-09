import os
import sys
import time
import cv2
import numpy as np
import tkinter as tk
from tkinter import messagebox
from PIL import Image, ImageTk, ImageFont, ImageDraw

ROOT = os.path.abspath(os.path.join(__file__, "..", ".."))
if ROOT not in sys.path:
    sys.path.append(ROOT)

from utils.recognizer_facenet import (
    recognize_face, start_async_build,
    centroids_count, get_build_progress
)
from utils.attendance_logger import AttendanceLogger
from utils.alarm_utils       import play_alert, stop_alert
from utils.blacklist_manager import find_entry_by_name

RECORD_DIR = os.path.join(ROOT, "attendance_records")
os.makedirs(RECORD_DIR, exist_ok=True)
logger = AttendanceLogger(RECORD_DIR)

FONT_FP = os.path.join(ROOT, "utils", "msyh.ttc")


class AttendanceApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("人脸识别打卡")
        self.protocol("WM_DELETE_WINDOW", self.on_close)

        self.cap = cv2.VideoCapture(0)
        self.frame_count = 0

        # 平滑/防抖
        self.skip_frames     = 2
        self.history_len     = 5
        self.none_thresh     = 3
        self.emp_thresh      = 5
        self.stranger_thresh = 8

        self.none_ct = 0
        self.emp_ct  = 0
        self.str_ct  = 0
        self.history = []  # (status, raw_conf, name)

        self.last_name = ""

        self.panel = tk.Label(self); self.panel.pack()
        self.status_lbl = tk.Label(self, font=("微软雅黑", 14)); self.status_lbl.pack(pady=5)
        try:
            self.font = ImageFont.truetype(FONT_FP, 28)
        except:
            self.font = ImageFont.load_default()

        # 后台建库
        start_async_build()
        self.after(10, self.video_loop)

    def video_loop(self):
        t0 = time.time()
        ok, frame = self.cap.read()
        if not ok or frame is None:
            self.status_lbl.config(text="摄像头打开失败")
            self.after(50, self.video_loop); return

        self.frame_count += 1
        built, total, building = get_build_progress()
        have_centroids = centroids_count() > 0

        if self.frame_count % self.skip_frames == 0 and have_centroids:
            small = cv2.resize(frame, (0, 0), fx=0.5, fy=0.5)
            try:
                res = recognize_face(small)
            except Exception:
                res = {"status":"no_face","name":None,"raw_conf":None}

            status = res.get("status")
            raw    = res.get("raw_conf") or 0.0
            name   = res.get("name")

            self.history.append((status, raw, name))
            if len(self.history) > self.history_len:
                self.history.pop(0)

            stats = [s for s,_,_ in self.history]
            names = [n for _,_,n in self.history if n]
            vote  = max(set(stats), key=stats.count) if stats else "no_face"
            med_name = max(set(names), key=names.count) if names else None

            if vote == "no_face":
                self.none_ct += 1
                self.emp_ct = self.str_ct = 0
                if self.none_ct >= self.none_thresh:
                    self._clear_display(); self.none_ct = 0
            else:
                self.none_ct = 0
                if vote == "blacklist" or (med_name and find_entry_by_name(med_name)):
                    # 新逻辑：识别直接返回 blacklist；旧逻辑兜底：员工命中但也在黑名单名册
                    self._alert_black(med_name if med_name else name)
                    self.emp_ct = self.str_ct = 0
                elif vote == "employee":
                    self.emp_ct += 1; self.str_ct = 0
                    if self.emp_ct >= self.emp_thresh:
                        if med_name and med_name != self.last_name:
                            stop_alert()
                            self.last_name = med_name
                            logger.log_entry(med_name)
                            self.status_lbl.config(text=f"{med_name} 已打卡")
                        self.emp_ct = 0
                else:
                    self.str_ct += 1; self.emp_ct = 0
                    if self.str_ct >= self.stranger_thresh:
                        play_alert("stranger")
                        messagebox.showwarning("陌生人警报", "检测到陌生人！")
                        stop_alert()
                        self.str_ct = 0

        # 画面渲染（显示进度但不阻塞识别）
        pil = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        draw = ImageDraw.Draw(pil)
        if building:
            draw.text((10,10), f"初始化员工特征…请稍候 ({built}/{total})", font=self.font, fill=(255,215,0))
        elif not have_centroids:
            draw.text((10,10), "未发现可用员工/黑名单特征，请先导入照片", font=self.font, fill=(255,140,0))
        elif self.last_name:
            draw.text((10,10), self.last_name, font=self.font, fill=(0,255,0))

        tkimg = ImageTk.PhotoImage(pil)
        self.panel.img = tkimg
        self.panel.config(image=tkimg)

        dt = time.time()-t0
        self.after(max(1, int((1/30 - dt)*1000)), self.video_loop)

    def _clear_display(self):
        if self.last_name:
            self.last_name = ""
            self.status_lbl.config(text="")

    def _alert_black(self, name):
        entry = find_entry_by_name(name)  # 可能返回 None（如果名单里没填这人信息）
        play_alert("stranger")
        if entry:
            messagebox.showwarning("黑名单警报", f"黑名单：{entry['name']}\n岗位：{entry['position']}\n原因：{entry['reason']}")
        else:
            messagebox.showwarning("黑名单警报", f"命中黑名单：{name}")
        stop_alert()

    def on_close(self):
        stop_alert()
        try: self.cap.release()
        except: pass
        self.destroy()


if __name__ == "__main__":
    AttendanceApp().mainloop()

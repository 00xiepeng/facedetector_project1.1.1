# 文件：utils/fatigue_monitor_gui.py

import os
import sys
import cv2
import threading
import tkinter as tk
import json
import time
import numpy as np
from tkinter import ttk, messagebox
from collections import deque
from PIL import Image, ImageDraw, ImageFont

# 确保能 import utils 包
BASE_DIR = os.path.abspath(os.path.join(__file__, '..', '..'))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from utils.fatigue_analyzer import FatigueAnalyzer
from utils.alarm_utils       import play_alert, stop_alert

# 日志路径
LOG_DIR  = os.path.join(BASE_DIR, 'logs')
os.makedirs(LOG_DIR, exist_ok=True)
LOG_PATH = os.path.join(LOG_DIR, 'fatigue.json')

# 摄像头窗口上中文绘制用字体
FONT_PATH = os.path.join(BASE_DIR, 'utils', 'msyh.ttc')
try:
    CV_FONT = ImageFont.truetype(FONT_PATH, 24)
except:
    CV_FONT = ImageFont.load_default()

ALERT_TYPE = "fatigue"

class FatigueMonitorGUI(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("疲劳监测")
        self.geometry("800x600")
        self.protocol("WM_DELETE_WINDOW", self._on_close)

        self.analyzer     = FatigueAnalyzer()
        self.metrics_hist = deque(maxlen=1000)
        self._running     = True
        self._alerting    = False
        self.alert_win    = None

        # —— 控制面板：阈值滑条 + 退出按钮 ——
        ctrl = ttk.Frame(self)
        ctrl.pack(fill='x', pady=5, padx=5)

        ttk.Label(ctrl, text="阈值：", font=("微软雅黑",12)).pack(side='left')
        self.thresh_var = tk.DoubleVar(value=0.6)
        slider = ttk.Scale(
            ctrl,
            from_=0.1, to=1.0, orient='horizontal',
            variable=self.thresh_var, length=300
        )
        slider.pack(side='left', padx=5)
        # 显示当前阈值数字
        self.thresh_lbl = ttk.Label(
            ctrl, text=f"{self.thresh_var.get():.2f}", font=("微软雅黑",12)
        )
        self.thresh_lbl.pack(side='left', padx=(0,20))
        # 每次滑动完更新数字
        slider.bind("<ButtonRelease-1>", lambda e: self.thresh_lbl.config(
            text=f"{self.thresh_var.get():.2f}"
        ))

        ttk.Button(ctrl, text="退出", command=self._on_close).pack(side='right')

        # —— 实时指标展示 ——
        info = ttk.Frame(self)
        info.pack(fill='x', padx=10, pady=5)
        self.labels = []
        for txt, col in [
            ("闭合度：--",   "purple"),
            ("眨眼率：--",   "blue"),
            ("哈欠率：--",   "brown"),
            ("离开率：--",   "orange"),
            ("疲劳评分：--", "green"),
        ]:
            lbl = ttk.Label(info, text=txt, font=("微软雅黑",12), foreground=col)
            lbl.pack(anchor='w', pady=2)
            self.labels.append(lbl)

        # 启动摄像头循环线程
        threading.Thread(target=self._video_loop, daemon=True).start()

    def _on_close(self):
        # 退出时写入 JSON 日志
        try:
            with open(LOG_PATH, 'w', encoding='utf-8') as f:
                json.dump(list(self.metrics_hist), f, ensure_ascii=False, indent=2)
        except Exception as e:
            print("写入日志失败:", e)
        self._running = False
        if self._alerting:
            stop_alert()
        self.destroy()

    def _show_alert(self):
        if self.alert_win and self.alert_win.winfo_exists():
            return
        self.alert_win = tk.Toplevel(self)
        self.alert_win.title("警报")
        ttk.Label(
            self.alert_win,
            text="检测到疲劳，请休息！",
            font=("微软雅黑",14),
            foreground="red"
        ).pack(padx=20, pady=10)
        ttk.Button(
            self.alert_win, text="我知道了", command=self._close_alert
        ).pack(pady=5)

    def _close_alert(self):
        if self.alert_win:
            self.alert_win.destroy()
        self.alert_win = None
        stop_alert()
        self._alerting = False

    def _video_loop(self):
        win = "Camera"
        cv2.namedWindow(win, cv2.WINDOW_NORMAL | cv2.WINDOW_KEEPRATIO)
        cv2.resizeWindow(win, 640, 480)
        cap = cv2.VideoCapture(0)

        try:
            while self._running:
                ret, frame = cap.read()
                if not ret:
                    break

                ts = time.time()
                score, m = self.analyzer.analyze(frame)
                closure   = m.get('closure', 1-m.get('ear',0))
                blink_rt  = m.get('blink_rate', 0.0)
                yawn_rt   = m.get('yawn_rate',  0.0)
                off_rt    = m.get('off_rate',   0.0)

                # 存历史
                self.metrics_hist.append({
                    'timestamp':  ts,
                    'closure':    closure,
                    'blink_rate': blink_rt,
                    'yawn_rate':  yawn_rt,
                    'off_rate':   off_rt,
                    'score':      score
                })

                # 告警逻辑：用滑条阈值
                thr = self.thresh_var.get()
                if score > thr and not self._alerting:
                    self._alerting = True
                    play_alert(ALERT_TYPE)
                    self._show_alert()
                elif score <= thr and self._alerting:
                    self._close_alert()

                # 更新实时标签
                texts = [
                    f"闭合度：{closure:.2f}",
                    f"眨眼率：{blink_rt:.2f}",
                    f"哈欠率：{yawn_rt:.2f}",
                    f"离开率：{off_rt:.2f}",
                    f"疲劳评分：{score:.2f}"
                ]
                for lbl, txt in zip(self.labels, texts):
                    lbl.config(text=txt)

                # 渲染到 OpenCV 窗口
                pil  = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
                draw = ImageDraw.Draw(pil)
                draw.text(
                    (10,40),
                    f"疲劳评分：{score:.2f}",
                    font=CV_FONT,
                    fill=(0,255,0)
                )
                disp = cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)
                cv2.imshow(win, disp)

                if cv2.waitKey(1) & 0xFF == ord('q'):
                    self._on_close()
                    break

        except Exception as e:
            messagebox.showerror("监测出错", str(e))
        finally:
            cap.release()
            cv2.destroyWindow(win)


if __name__ == "__main__":
    FatigueMonitorGUI().mainloop()

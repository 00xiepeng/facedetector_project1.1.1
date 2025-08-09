# utils/alarm_utils.py

import os
import threading
from pygame import mixer

# 初始化音频混合器（只需一次）
mixer.init()

# 项目根目录
BASE_DIR = os.path.abspath(os.path.join(__file__, '..', '..'))

# 告警音频文件路径映射
ALERT_DIR = os.path.join(BASE_DIR, 'music')
ALERT_FILES = {
    'stranger': os.path.join(ALERT_DIR, 'alert.mp3'),
    'fatigue': os.path.join(ALERT_DIR, '50 Cent - Intro.mp3'),
}

# 播放线程引用，方便停止
_current_channel = None

def play_alert(alert_type: str):
    """
    循环播放指定类型的告警音。
    alert_type: 'stranger' 或 'fatigue'
    """
    global _current_channel

    path = ALERT_FILES.get(alert_type)
    if not path or not os.path.exists(path):
        print(f"[alarm_utils] 未找到告警音频文件: {path}")
        return

    def _play_loop():
        mixer.music.load(path)
        mixer.music.play(loops=-1)    # 无限循环

    # 在后台线程启动播放，避免阻塞主线程
    t = threading.Thread(target=_play_loop, daemon=True)
    t.start()
    _current_channel = mixer.music

def stop_alert():
    """
    停止当前告警音的播放。
    """
    global _current_channel
    if _current_channel:
        _current_channel.stop()
        _current_channel = None

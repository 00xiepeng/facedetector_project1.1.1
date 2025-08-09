# 文件：utils/fatigue_analyzer.py

import cv2
import numpy as np
from collections import deque
import mediapipe as mp

class FatigueAnalyzer:
    def __init__(
        self,
        ear_threshold: float = 0.20,
        mar_threshold: float = 0.6,
        history_len: int    = 150
    ):
        """
        ear_threshold: EAR 阈值，低于此视为闭眼
        mar_threshold: MAR 阈值，高于此视为哈欠
        history_len:   滑动窗口长度，用于计算眨眼率 & 哈欠率 & 离开率
        """
        self.ear_thr = ear_threshold
        self.mar_thr = mar_threshold
        self.blink_hist = deque(maxlen=history_len)
        self.yawn_hist  = deque(maxlen=history_len)
        self.off_hist   = deque(maxlen=history_len)

        # MediaPipe FaceMesh
        self.fm = mp.solutions.face_mesh.FaceMesh(
            static_image_mode=False,
            max_num_faces=1,
            refine_landmarks=True,
            min_detection_confidence=0.5,
            min_tracking_confidence=0.5
        )

        # Landmark 索引
        self._LE = [33,160,158,133,153,144]
        self._RE = [362,385,387,263,373,380]
        self._MOUTH = [13,14,78,308]

    def analyze(self, frame: np.ndarray):
        """
        输入：BGR 图像
        返回：
          score (0~1),
          metrics: {
            "ear": EAR,
            "mar": MAR,
            "blink_rate": blink_rate,
            "yawn_rate": yawn_rate,
            "off_rate": off_rate
          }
        """
        img = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
        res = self.fm.process(img)
        ear = 0.0
        mar = 0.0
        off = 1  # 默认为无人脸

        if res.multi_face_landmarks:
            lm = res.multi_face_landmarks[0].landmark
            h, w, _ = frame.shape

            def to_pt(i):
                p = lm[i]
                return np.array([p.x * w, p.y * h])

            def ear_calc(idxs):
                p1,p2,p3,p4,p5,p6 = [to_pt(i) for i in idxs]
                # 竖直线 avg / 水平线
                ver = (np.linalg.norm(p2-p6) + np.linalg.norm(p3-p5)) / 2
                hor = np.linalg.norm(p1-p4)
                return (ver/hor) if hor>0 else 0

            left  = ear_calc(self._LE)
            right = ear_calc(self._RE)
            ear    = (left + right) / 2

            up    = to_pt(self._MOUTH[0])
            down  = to_pt(self._MOUTH[1])
            lft   = to_pt(self._MOUTH[2])
            rgt   = to_pt(self._MOUTH[3])
            mar   = np.linalg.norm(up-down) / np.linalg.norm(lft-rgt)

            off = 0  # 检到人脸

        # 事件标记
        blink = 1 if ear < self.ear_thr else 0
        yawn  = 1 if mar > self.mar_thr else 0

        self.blink_hist.append(blink)
        self.yawn_hist.append(yawn)
        self.off_hist.append(off)

        blink_rate = sum(self.blink_hist) / len(self.blink_hist)
        yawn_rate  = sum(self.yawn_hist)  / len(self.yawn_hist)
        off_rate   = sum(self.off_hist)   / len(self.off_hist)

        # 闭合度
        closure = 1 - ear

        # 综合评分：加大闭合度权重，保证长闭眼易报警
        score = (
            0.1 * blink_rate +
            0.1 * yawn_rate +
            0.7 * closure +
            0.1 * off_rate
        )
        score = max(0.0, min(1.0, score))

        return score, {
            "ear": ear,
            "mar": mar,
            "blink_rate": blink_rate,
            "yawn_rate": yawn_rate,
            "off_rate": off_rate
        }

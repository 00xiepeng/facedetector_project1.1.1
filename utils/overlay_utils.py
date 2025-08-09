# utils/overlay_utils.py
import cv2
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont

class TextDrawer:
    def __init__(self, font_paths=None, default_size=24):
        self.font = None
        self.font_size = default_size
        self.method = "cv2"
        self.font_path_used = None

        # 尝试 PIL + TrueType
        for p in (font_paths or []):
            if os.path.isfile(p):
                try:
                    self.font = ImageFont.truetype(p, self.font_size)
                    self.method = "pil"
                    self.font_path_used = p
                    break
                except:
                    continue
        if self.method=="cv2":
            # cv2 fallback
            pass

    def put_text(self, img, text, org, font_size=None, color=(0,255,0), thickness=1, bg_color=None):
        if font_size is not None:
            self.font_size = font_size
        x,y = org
        if self.method=="pil" and self.font:
            pil = Image.fromarray(cv2.cvtColor(img, cv2.COLOR_BGR2RGB))
            draw = ImageDraw.Draw(pil)
            # 文字背景
            w,h = draw.textbbox((0,0), text, font=self.font)[2:]
            if bg_color:
                draw.rectangle([x,y, x+w+4, y+h+4], fill=bg_color[::-1])
            draw.text((x, y), text, font=self.font, fill=color[::-1])
            img[:] = cv2.cvtColor(np.array(pil), cv2.COLOR_RGB2BGR)
        else:
            if bg_color:
                (w,h),_ = cv2.getTextSize(text, cv2.FONT_HERSHEY_SIMPLEX, 1.0, thickness)
                cv2.rectangle(img, (x,y), (x+w+4,y+h+4), bg_color, -1)
            cv2.putText(img, text, (x,y+h//2 if bg_color else (x,y)), cv2.FONT_HERSHEY_SIMPLEX,
                        self.font_size/30.0, color, thickness, cv2.LINE_AA)

    def draw_multiline(self, img, lines, start_pos=(10,30), line_spacing=28, **kwargs):
        x,y = start_pos
        for line in lines:
            self.put_text(img, line, (x,y), **kwargs)
            y += line_spacing

def draw_progress_bar(img, progress, bar_top_left, bar_bottom_right,
                      bar_bg_color=(200,200,200), bar_fill_color=(0,255,0),
                      border_color=(255,255,255), border_thickness=2,
                      text=None, text_drawer=None, text_font_size=20):
    x1,y1 = bar_top_left; x2,y2 = bar_bottom_right
    cv2.rectangle(img, (x1,y1), (x2,y2), bar_bg_color, -1)
    w = x2-x1; fill_w = int(w*max(0.0,min(progress,1.0)))
    cv2.rectangle(img, (x1,y1),(x1+fill_w,y2), bar_fill_color, -1)
    cv2.rectangle(img, (x1,y1),(x2,y2), border_color, border_thickness)
    if text and text_drawer:
        text_drawer.put_text(img, text, (x1+4, y1- text_font_size - 4),
                              font_size=text_font_size, color=(0,0,0), bg_color=(255,255,255))

import cv2
import numpy as np
from PIL import ImageFont, ImageDraw, Image
import os

class TextDrawer:
    def __init__(self, font_path=None, font_size=20):
        self.method = "pil"
        if font_path is None:
            font_path = "C:/Windows/Fonts/msyh.ttc"
        self.font_path_used = font_path
        if not os.path.exists(font_path):
            raise FileNotFoundError(f"字体文件未找到: {font_path}")
        self.font = ImageFont.truetype(font_path, font_size)
        self.font_size = font_size

    def draw_text(self, frame, text, position, color=(0, 255, 0)):
        img_pil = Image.fromarray(cv2.cvtColor(frame, cv2.COLOR_BGR2RGB))
        draw = ImageDraw.Draw(img_pil)
        draw.text(position, text, font=self.font, fill=color[::-1])
        return cv2.cvtColor(np.array(img_pil), cv2.COLOR_RGB2BGR)

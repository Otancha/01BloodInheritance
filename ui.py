# ui.py — วาดส่วนติดต่อผู้เล่น 2 มิติบนจอ (กล่องบทสนทนา เมนูเลือก สมุดหลักฐาน หน้าตอนจบ)
# ทุกฟังก์ชันเรียกในโหมด glOrtho(0, กว้าง, สูง, 0) แล้ว: จุด (0, 0) คือมุมซ้ายบนของจอ

import os
import numpy as np
from PIL import Image
from OpenGL.GL import *
import textrender
from textrender import make_text, draw_text, TextTexture

# ═════ [หมวด 14] เครื่องมือวาด 2 มิติและเมนู ═════
NO_BG = (0, 0, 0, 0)
GOLD = (232, 186, 110, 255)
CREAM = (246, 236, 214, 255)
DIM = (190, 170, 140, 255)


def load_image(path):
    """โหลดภาพ PNG (พื้นโปร่งใส) เป็น texture สำหรับวาดบนจอ"""
    img = Image.open(path).convert("RGBA")
    data = np.ascontiguousarray(np.array(img, dtype=np.uint8))
    tex = glGenTextures(1)
    glBindTexture(GL_TEXTURE_2D, tex)
    glPixelStorei(GL_UNPACK_ALIGNMENT, 1)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, img.width, img.height, 0, GL_RGBA, GL_UNSIGNED_BYTE, data)
    return TextTexture(tex, img.width, img.height)


def rect(x, y, w, h, color):
    glColor4f(*color)
    glBegin(GL_QUADS)
    glVertex2f(x, y); glVertex2f(x + w, y); glVertex2f(x + w, y + h); glVertex2f(x, y + h)
    glEnd()


def frame(x, y, w, h, color=(0.72, 0.55, 0.30, 1.0), width=1.5):
    glLineWidth(width)
    glColor4f(*color)
    glBegin(GL_LINE_LOOP)
    glVertex2f(x, y); glVertex2f(x + w, y); glVertex2f(x + w, y + h); glVertex2f(x, y + h)
    glEnd()
    glLineWidth(1.0)


def panel(x, y, w, h, alpha=0.88, border=True):
    rect(x, y, w, h, (0.07, 0.05, 0.04, alpha))
    if border:
        frame(x, y, w, h)


def image(tt, x, y, w, h, v0=0.0, v1=1.0, alpha=1.0, tint=(1.0, 1.0, 1.0)):
    """วาดภาพในกรอบ x, y, w, h ใช้เฉพาะช่วงแนวตั้ง v0..v1 ของภาพ (ตัดครึ่งบนเป็นภาพครึ่งตัว)"""
    glEnable(GL_TEXTURE_2D)
    glBindTexture(GL_TEXTURE_2D, tt.tex)
    glColor4f(tint[0], tint[1], tint[2], alpha)
    glBegin(GL_QUADS)
    glTexCoord2f(0.0, v0); glVertex2f(x, y)
    glTexCoord2f(1.0, v0); glVertex2f(x + w, y)
    glTexCoord2f(1.0, v1); glVertex2f(x + w, y + h)
    glTexCoord2f(0.0, v1); glVertex2f(x, y + h)
    glEnd()
    glDisable(GL_TEXTURE_2D)


def bust(tt, x_center, bottom, height, alpha=1.0, tint=(1.0, 1.0, 1.0), frac=0.52):
    """ภาพครึ่งตัวบน (ศีรษะถึงเอว) วางให้ขอบล่างอยู่ที่ bottom"""
    w = height * tt.w / (tt.h * frac)
    image(tt, x_center - w / 2, bottom - height, w, height, 0.0, frac, alpha, tint)
    return w


def text(s, x, y, size=22, color=CREAM, center=False, right=False):
    t = make_text(s, size, color=color, bg=NO_BG, pad=(4, 4))
    if center:
        x -= t.w / 2.0
    elif right:
        x -= t.w
    draw_text(t, x, y)
    return t


def wrap_thai(s, width):
    """ตัดบรรทัดภาษาไทยที่ช่องว่าง (ภาษาไทยเว้นวรรคระหว่างวลี) ไม่ให้ยาวเกิน width ตัวอักษร
    นับเฉพาะตัวที่กินที่ในบรรทัด (ไม่นับสระบน สระล่าง และวรรณยุกต์)"""
    def vis(t):
        return sum(1 for ch in t if not ("ั" == ch or "ิ" <= ch <= "ฺ" or "็" <= ch <= "๎"))
    lines, cur = [], ""
    for w in s.split(" "):
        if cur and vis(cur) + 1 + vis(w) > width:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w) if cur else w
    if cur:
        lines.append(cur)
    return lines


def dim_screen(w, h, alpha=0.6, color=(0.0, 0.0, 0.0)):
    rect(0, 0, w, h, (color[0], color[1], color[2], alpha))


class Menu:
    """เมนูเลือกตัวเลือก: layout = "cards" (การ์ดแนวนอนมีภาพ), "list" (รายการแนวตั้ง), "ending" (หน้าตอนจบ)"""

    def __init__(self, title, options, layout="list", subtitle="", on_back=None, ending=None):
        self.title, self.subtitle = title, subtitle
        self.options = options          # [{"label", "desc", "portrait", "cb"}]
        self.layout = layout
        self.sel = 0
        self.on_back = on_back
        self.ending = ending
        self.rects = []

    def move(self, d):
        self.sel = (self.sel + d) % len(self.options)

    def choose(self, i=None):
        if i is not None:
            if not (0 <= i < len(self.options)):
                return
            self.sel = i
        self.options[self.sel]["cb"]()

    def hit(self, mx, my):
        for i, (x, y, w, h) in enumerate(self.rects):
            if x <= mx <= x + w and y <= my <= y + h:
                return i
        return None

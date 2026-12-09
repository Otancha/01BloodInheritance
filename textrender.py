# textrender.py — วาดข้อความภาษาไทยด้วย Pillow แล้วส่งเป็น texture ให้ OpenGL
# (GLUT วาดตัวอักษรไทยเองไม่ได้)  ใช้: Pillow + numpy (python_general บทที่ 14), glOrtho, texture

import os
import numpy as np
from PIL import Image, ImageDraw, ImageFont, features
from OpenGL.GL import *

# ---- ตั้งค่าฟอนต์
# ลำดับการเลือก: (1) ไฟล์ฟอนต์ในโฟลเดอร์ fonts/ ของเกม เช่น Sarabun, Taviraj (แนะนำ)
#                (2) Tahoma ที่ติดมากับ macOS/Windows (มีตาราง OpenType ภาษาไทย)
#                (3) Thonburi (ฟอนต์ Apple แบบ AAT: ต้องวาดแบบ BASIC สระอาจไม่สวย)
HERE = os.path.dirname(os.path.abspath(__file__))
FONT_DIR = os.path.join(HERE, "fonts")
SYSTEM_FONTS = [
    ("/System/Library/Fonts/Supplemental/Tahoma.ttf", "RAQM"),
    ("/Library/Fonts/Tahoma.ttf", "RAQM"),
    ("C:/Windows/Fonts/LeelawUI.ttf", "RAQM"),
    ("C:/Windows/Fonts/tahoma.ttf", "RAQM"),
    ("/usr/share/fonts/opentype/tlwg/Loma.otf", "RAQM"),
    ("/System/Library/Fonts/Supplemental/Thonburi.ttc", "BASIC"),
    ("/System/Library/Fonts/Thonburi.ttc", "BASIC"),
]
HAS_RAQM = features.check("raqm")

_fonts = {}
_cache = {}


def font_candidates(bold=False):
    out = []
    if os.path.isdir(FONT_DIR):
        files = sorted(f for f in os.listdir(FONT_DIR) if f.lower().endswith((".ttf", ".otf")))
        want = [f for f in files if ("bold" in f.lower()) == bold] or files
        out += [(os.path.join(FONT_DIR, f), "RAQM") for f in want]
    out += SYSTEM_FONTS
    return out


def get_font(size, bold=False):
    key = (size, bold)
    if key in _fonts:
        return _fonts[key]
    font = None
    for path, layout in font_candidates(bold):
        if not os.path.exists(path):
            continue
        eng = ImageFont.Layout.RAQM if (layout == "RAQM" and HAS_RAQM) else ImageFont.Layout.BASIC
        try:
            font = ImageFont.truetype(path, size, layout_engine=eng)
            if key == (22, False):
                print("ฟอนต์ไทย:", path, "· layout:", "RAQM" if eng == ImageFont.Layout.RAQM else "BASIC")
            break
        except Exception as e:
            print("โหลดฟอนต์ไม่ได้:", path, e)
    if font is None:
        print("ไม่พบฟอนต์ไทย ใช้ฟอนต์พื้นฐานแทน")
        try:
            font = ImageFont.load_default(size=size)
        except Exception:
            font = ImageFont.load_default()
    _fonts[key] = font
    return font


class TextTexture:
    def __init__(self, tex, w, h):
        self.tex, self.w, self.h = tex, w, h


def make_text(text, size=22, color=(239, 230, 210, 255), bg=(18, 14, 11, 200), pad=(16, 10)):
    key = (text, size, color, bg, pad)
    if key in _cache:
        return _cache[key]
    font = get_font(size)
    probe = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    l, t, r, b = probe.textbbox((0, 0), text, font=font)
    extra = int(size * 0.35)                       # เผื่อสระบน/วรรณยุกต์
    w = int(r - l) + pad[0] * 2
    h = int(b - t) + pad[1] * 2 + extra
    img = Image.new("RGBA", (max(w, 4), max(h, 4)), bg)
    d = ImageDraw.Draw(img)
    d.text((pad[0] - l, pad[1] + extra // 2 - t), text, font=font, fill=color)
    data = np.ascontiguousarray(np.array(img, dtype=np.uint8))
    tex = glGenTextures(1)
    glBindTexture(GL_TEXTURE_2D, tex)
    glPixelStorei(GL_UNPACK_ALIGNMENT, 1)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)
    glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, img.width, img.height, 0, GL_RGBA, GL_UNSIGNED_BYTE, data)
    tt = TextTexture(tex, img.width, img.height)
    if len(_cache) > 200:                          # กันหน่วยความจำโตไม่หยุด
        for k in list(_cache)[:100]:
            glDeleteTextures([_cache[k].tex])
            del _cache[k]
    _cache[key] = tt
    return tt


def draw_text(tt, x, y, alpha=1.0):
    """วาดข้อความที่พิกัดหน้าจอ (0,0 = มุมซ้ายบน) — ต้องอยู่ในโหมด glOrtho แล้ว"""
    glEnable(GL_TEXTURE_2D)
    glBindTexture(GL_TEXTURE_2D, tt.tex)
    glColor4f(1.0, 1.0, 1.0, alpha)
    glBegin(GL_QUADS)
    glTexCoord2f(0.0, 0.0); glVertex2f(x, y)
    glTexCoord2f(1.0, 0.0); glVertex2f(x + tt.w, y)
    glTexCoord2f(1.0, 1.0); glVertex2f(x + tt.w, y + tt.h)
    glTexCoord2f(0.0, 1.0); glVertex2f(x, y + tt.h)
    glEnd()
    glDisable(GL_TEXTURE_2D)

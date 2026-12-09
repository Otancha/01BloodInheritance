# main.py — มรดกเลือด (Blood Inheritance) · จุดเริ่มโปรแกรม
# โครงสร้างตามสไลด์ pythonOpenGL บทที่ 2:
#   1) กำหนดสภาวะเริ่มต้น (init)  2) ลงทะเบียนฟังก์ชันเรียกกลับ (glut...Func)  3) ฟังก์ชันบริการ
# วิธีรัน:  cd ~/BloodInheritance   แล้ว   python main.py
# ปุ่ม: W A S D เดิน · ลากเมาส์ (กดปุ่มซ้ายค้าง) หมุนมุมมอง · ลูกศร เดิน/หัน · E ตรวจสอบ · F ไฟฉาย · Esc ออก

import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)                      # ให้หาไฟล์เจอเสมอ ไม่ว่าจะรันจากโฟลเดอร์ไหน
if HERE not in sys.path:
    sys.path.insert(0, HERE)

from OpenGL.GL import *
from OpenGL.GLU import *
from OpenGL.GLUT import *

import math
import numpy as np
import story
import shaders
import ui
from flow import FlowMixin
import textures
import textrender
from camera import Camera
from shaders import Shader, Renderer
from room import build_room_models, FAN_LIGHT
from scene import Scene

WIN_W, WIN_H = 1280, 720

# ═════ [หมวด 8] ตำแหน่งและสีของแสงทุกดวงในห้อง ═════
# แสง (ตำแหน่งในพิกัดโลก)
LAMP_POS = (0.20, 1.02, 3.73, 1.0)      # หลอดในโคมบนโต๊ะข้างเตียง
CEIL_POS = (FAN_LIGHT[0], FAN_LIGHT[1] - 0.05, FAN_LIGHT[2], 1.0)
FLOOR_POS = (2.62, 1.42, 3.48, 1.0)     # หลอดในโคมตั้งพื้น
MOON_DIR = (0.12, 0.8, -1.0, 0.0)       # w = 0 คือแสงแบบทิศทาง (มาจากหน้าต่างทิศเหนือ)
LIGHT_COL = {"bed": (1.0, 0.68, 0.38), "ceil": (1.0, 0.92, 0.80), "floor": (1.0, 0.72, 0.42)}
LIGHT_ID = {"bed": GL_LIGHT0, "ceil": GL_LIGHT1, "floor": GL_LIGHT4}
GLOW_MATS = {"bed": [("lampshade", 0.55), ("bulb", 3.0)], "floor": [("lampshade_f", 0.55), ("bulb_f", 2.5)],
             "ceil": [("dome", 1.6)]}


# ═════ [หมวด 9] สร้างเมตริกซ์ฉายเงาลงพื้น ═════
def shadow_matrix(light, y0):
    """เมตริกซ์ฉายเงาลงระนาบ y = y0 จากแสงจุด L:  M = (P·L) I - L Pᵀ  (P = ระนาบ (0, 1, 0, -y0))
    จุด v ใด ๆ ถูกฉายไปตามเส้นจาก L ผ่าน v จนชนระนาบ (ใช้การคูณเมตริกซ์ 4x4 แบบพิกัดเอกพันธ์)"""
    L = np.array(light, dtype=np.float64)
    P = np.array([0.0, 1.0, 0.0, -y0])
    M = np.dot(P, L) * np.identity(4) - np.outer(L, P)
    return np.ascontiguousarray(M.T, dtype=np.float32).flatten()   # OpenGL เก็บแบบหลักก่อน (column-major)

# ═════ [หมวด 2] แปลงปุ่ม (รวมแป้นภาษาไทย) เป็นคำสั่ง ═════
KEYMAP = {"w": "forward", "s": "back", "a": "left", "d": "right", "e": "use", "f": "flash"}
THAI_KEYS = {"ไ": "w", "ห": "s", "ฟ": "a", "ก": "d", "ำ": "e", "ด": "f"}   # แป้นไทยเกษมณี


def translate_key(key):
    if isinstance(key, bytes):
        if key == b"\x1b":
            return "esc"
        ch = None
        for enc in ("ascii", "utf-8", "tis-620"):
            try:
                ch = key.decode(enc)
                break
            except Exception:
                pass
    else:
        ch = str(key)
    if not ch:
        return None
    ch = THAI_KEYS.get(ch, ch.lower())
    return KEYMAP.get(ch)


# ═════ [หมวด 1] สถานะเกมและการเริ่มต้น OpenGL ═════
class Game(FlowMixin):
    def __init__(self):
        self.w, self.h = WIN_W, WIN_H
        self.held = set()
        self.dragging = False
        self.last_mouse = (0, 0)
        self.flash_on = False
        self.t0 = time.perf_counter()
        self.last = self.t0
        self.found = set()
        self.toast_text = None
        self.toast_until = 0.0
        self.lights = {"bed": True, "floor": True, "ceil": False}
        self.dialog = []            # บทที่กำลังอ่าน [(ผู้พูด, ข้อความ), ...]
        self.menu = None
        self.notebook = False
        self.fb = None
        self.piya_talks = 0

    # ------------------------------------------------------------ 1) สภาวะเริ่มต้น
    def init_gl(self):
        print("OpenGL:", glGetString(GL_VERSION).decode(errors="ignore"))
        print("GLSL  :", glGetString(GL_SHADING_LANGUAGE_VERSION).decode(errors="ignore"))
        glClearColor(0.0, 0.0, 0.0, 1.0)
        glEnable(GL_DEPTH_TEST)
        print("กำลังสร้าง texture ...")
        self.tex = textures.build_all()
        self.tex_size = dict(textures.LAST_ARRAYS)          # ขนาดภาพ (กว้าง, สูง) ใช้วาดเอกสารเต็มจอ
        self.shader = Shader()
        print("shader GLSL 120: ผ่าน")
        self.renderer = Renderer(self.shader, self.tex)
        self.quadric = gluNewQuadric()
        gluQuadricNormals(self.quadric, GLU_SMOOTH)
        gluQuadricTexture(self.quadric, GL_TRUE)
        print("กำลังสร้างห้อง ...")
        self.models = build_room_models(self.quadric)
        self.colliders = self.models["colliders"] + [(3.62, 4.60, 3.88, 4.85)]   # ตัว สิบตำรวจตรีปิยะ (ยืนกว้างราว 36 ซม.)
        self.shadow_m = shadow_matrix(CEIL_POS, 0.005)
        self.shadow_floor = shadow_matrix(FLOOR_POS, 0.005)
        self.scene = Scene(self, self.quadric)
        self.start_pose = (3.30, 4.30, -12.0, -8.0)
        self.camera = Camera(3.30, 4.30, yaw=-12.0, pitch=-8.0)
        self.setup_lights()
        self.init_flow()
        self.say(story.INTRO)
        self.toast("W A S D เดิน · ลากเมาส์มอง · E ตรวจสอบ/ใช้งาน · F ไฟฉาย · Space อ่านต่อ", 9.0)
        print("พร้อมเล่น")

    # ═════ [หมวด 8] ตั้งค่าแสง 5 ดวง และสวิตช์เปิดปิดไฟ ═════
    def setup_lights(self):
        # 0 โคมหัวเตียง: แสงเหลืองอุ่น ค่าลดทอน 1/(k0 + k1 d + k2 d^2)
        glLightfv(GL_LIGHT0, GL_DIFFUSE, (1.0, 0.70, 0.40, 1.0))
        glLightf(GL_LIGHT0, GL_CONSTANT_ATTENUATION, 1.0)
        glLightf(GL_LIGHT0, GL_LINEAR_ATTENUATION, 0.35)
        glLightf(GL_LIGHT0, GL_QUADRATIC_ATTENUATION, 0.45)
        # 1 ไฟเพดาน: หรี่
        glLightfv(GL_LIGHT1, GL_DIFFUSE, (0.42, 0.34, 0.25, 1.0))
        glLightf(GL_LIGHT1, GL_CONSTANT_ATTENUATION, 1.0)
        glLightf(GL_LIGHT1, GL_LINEAR_ATTENUATION, 0.22)
        glLightf(GL_LIGHT1, GL_QUADRATIC_ATTENUATION, 0.10)
        # 2 แสงจันทร์: ฟ้าเย็นอ่อน
        glLightfv(GL_LIGHT2, GL_DIFFUSE, (0.04, 0.06, 0.11, 1.0))
        # 4 โคมตั้งพื้นข้างโซฟา
        glEnable(GL_LIGHT4)
        glLightf(GL_LIGHT4, GL_CONSTANT_ATTENUATION, 1.0)
        glLightf(GL_LIGHT4, GL_LINEAR_ATTENUATION, 0.35)
        glLightf(GL_LIGHT4, GL_QUADRATIC_ATTENUATION, 0.40)
        glLightf(GL_LIGHT1, GL_LINEAR_ATTENUATION, 0.10)
        glLightf(GL_LIGHT1, GL_QUADRATIC_ATTENUATION, 0.05)
        for k in self.lights:
            self.apply_light(k)
        # 3 ไฟฉาย: spotlight มุมตัด 21 องศา
        glLightfv(GL_LIGHT3, GL_DIFFUSE, (1.0, 0.92, 0.78, 1.0))
        glLightf(GL_LIGHT3, GL_SPOT_CUTOFF, 21.0)
        glLightf(GL_LIGHT3, GL_SPOT_EXPONENT, 12.0)
        glLightf(GL_LIGHT3, GL_CONSTANT_ATTENUATION, 1.0)
        glLightf(GL_LIGHT3, GL_LINEAR_ATTENUATION, 0.09)
        glLightf(GL_LIGHT3, GL_QUADRATIC_ATTENUATION, 0.04)

    # ------------------------------------------------------------ ไฟในห้อง (สวิตช์และโคม)
    def apply_light(self, key):
        on = self.lights[key]
        c = LIGHT_COL[key]
        power = {"bed": 1.0, "floor": 1.6, "ceil": 2.2}[key] if on else 0.0
        glLightfv(LIGHT_ID[key], GL_DIFFUSE, (c[0] * power, c[1] * power, c[2] * power, 1.0))
        for mat, glow in GLOW_MATS[key]:
            t = list(shaders.MATERIALS[mat])
            t[5] = glow if on else 0.0
            shaders.MATERIALS[mat] = tuple(t)

    def toggle_light(self, key):
        self.lights[key] = not self.lights[key]
        self.apply_light(key)

    # ═════ [หมวด 15] ข้อความแจ้งเตือน และการพบหลักฐาน ═════
    def toast(self, text, seconds=3.5):
        self.toast_text = text
        self.toast_until = time.perf_counter() + seconds

    def found_evidence(self, key):
        ev = story.EVIDENCE[key]
        first = key not in self.found
        before = self.deduction_count()
        self.found.add(key)
        self.open_inspect(key)
        self.say(ev["lines"])
        if first:
            new = self.deduction_count() - before
            extra = f" · มีข้อสรุปใหม่ {new} ข้อ (Tab หน้า 2)" if new > 0 else ""
            self.toast(f"จดลงสมุด · หลักฐาน {ev['num']} {ev['name']}{extra}", 7.0)

    # ------------------------------------------------------------ อัปเดตทุกเฟรม
    # ═════ [หมวด 3] อัปเดตทุกเฟรม: เดิน หัน เลือกวัตถุ ═════
    def update(self, dt):
        if self.busy():
            self.held.clear()
        if self.fb is not None:
            self.update_flashback(dt)
        self.update_inspect(dt)
        fwd = ("forward" in self.held) - ("back" in self.held)
        side = ("right" in self.held) - ("left" in self.held)
        self.camera.move(fwd, side, dt, self.colliders)
        turn = ("turn_r" in self.held) - ("turn_l" in self.held)
        if turn:
            self.camera.look(90.0 * dt * turn, 0.0)
        self.scene.update(dt)
        if self.busy():
            self.scene.target = None
        else:
            self.scene.find_target(self.camera.eye(), self.camera.forward())

    # ------------------------------------------------------------ วาดภาพ
    # ═════ [หมวด 10] วาดภาพหนึ่งเฟรม ═════
    def render(self):
        if "cam_photo" not in self.tex and not self.capturing:
            self.capture_photo()
        now = time.perf_counter() - self.t0
        glViewport(0, 0, self.w, self.h)
        glClearStencil(0)
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT | GL_STENCIL_BUFFER_BIT)
        glEnable(GL_DEPTH_TEST)
        glDepthFunc(GL_LEQUAL)

        glMatrixMode(GL_PROJECTION)
        glLoadIdentity()
        gluPerspective(68.0, self.w / max(self.h, 1), 0.03, 30.0)
        glMatrixMode(GL_MODELVIEW)
        glLoadIdentity()
        # ไฟฉายติดกับกล้อง: ตั้งก่อน gluLookAt จึงอยู่ในพิกัดตา
        glLightfv(GL_LIGHT3, GL_POSITION, (0.15, -0.12, 0.0, 1.0))
        glLightfv(GL_LIGHT3, GL_SPOT_DIRECTION, (0.0, 0.0, -1.0))
        self.camera.apply()
        # แสงในห้อง: ตั้งหลัง gluLookAt จึงอยู่กับที่ในโลก
        glLightfv(GL_LIGHT0, GL_POSITION, LAMP_POS)
        glLightfv(GL_LIGHT1, GL_POSITION, CEIL_POS)
        glLightfv(GL_LIGHT2, GL_POSITION, MOON_DIR)
        glLightfv(GL_LIGHT4, GL_POSITION, FLOOR_POS)

        r = self.renderer
        m = self.models
        flicker = 1.0 - 0.035 * (math.sin(now * 7.3) * math.sin(now * 3.1 + 1.7)) ** 2
        r.begin(now, self.w, self.h, self.flash_on, 3.4 * flicker)
        # 1) พื้นไม้: เขียนค่า 1 ลง stencil = พื้นที่ที่ยอมให้มีเงา
        glEnable(GL_STENCIL_TEST)
        glStencilFunc(GL_ALWAYS, 1, 0xFF)
        glStencilOp(GL_KEEP, GL_KEEP, GL_REPLACE)
        m["floor"].draw(r)
        glDisable(GL_STENCIL_TEST)
        # 2) ห้อง เฟอร์นิเจอร์ ของที่ขยับได้
        m["room"].draw(r)
        if not self.past_view():
            m["crime"].draw(r)              # เทปตำรวจและป้ายหลักฐาน ไม่มีในอดีต
        elif self.fb is not None and self.fb["i"] >= len(story.FLASHBACK) - 1:
            m["body"].draw(r)               # ร่างผู้ตาย 3 มิติ ในช่วงสุดท้ายของฉากย้อนเหตุการณ์
        self.scene.draw_opaque(r)
        r.end()
        # ═════ [หมวด 9] วาดเงาด้วยเมตริกซ์ฉายเงา + stencil ═════
        # 3) เงาตกกระทบจากไฟเพดาน: วาดเฟอร์นิเจอร์ซ้ำด้วยเมตริกซ์ฉายเงา
        #    stencil test: วาดเฉพาะบนพื้น (ค่า 1) แล้วเพิ่มเป็น 2 กันเงาซ้อนกันเข้มเกิน
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glDepthMask(GL_FALSE)
        glEnable(GL_STENCIL_TEST)
        glStencilFunc(GL_EQUAL, 1, 0xFF)
        glStencilOp(GL_KEEP, GL_KEEP, GL_INCR)
        # แหล่งแสงที่ใช้ทำเงา: ไฟเพดาน (ถ้าเปิด) ไม่เช่นนั้นใช้โคมตั้งพื้น (ทอดเงาเฉพาะของที่เตี้ยกว่าโคม)
        src = "ceil" if self.lights["ceil"] else ("floor" if self.lights["floor"] else None)
        if src:
            glColor4f(0.0, 0.0, 0.0, 0.42 if src == "ceil" else 0.30)
            glPushMatrix()
            glMultMatrixf(self.shadow_m if src == "ceil" else self.shadow_floor)
            (m["casters"] if src == "ceil" else m["casters_low"]).draw_raw()
            glPopMatrix()
        glDisable(GL_STENCIL_TEST)
        # ═════ [หมวด 10] ของโปร่งใส แสงจันทร์ และ HUD ═════
        # 4) ของโปร่งใส: เงาสัมผัส เส้นชอล์ก แก้วน้ำ
        r.begin(now, self.w, self.h, self.flash_on, 3.4 * flicker)
        m["alpha"].draw(r)
        if not self.past_view():
            m["chalk"].draw(r)
        self.scene.draw_transparent(r)
        # 5) แสงจันทร์ลอดหน้าต่าง: บวกสีเพิ่ม (additive blending)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE)
        m["moon"].draw(r)
        glDepthMask(GL_TRUE)
        glDisable(GL_BLEND)
        r.end()
        if self.capturing:
            return
        if self.inspect is not None:
            self.draw_inspect_3d(now)
        self.draw_hud()

    # ═════ [หมวด 14] วาด HUD: เป้าเล็ง ป้ายบอกปุ่ม ═════
    def draw_hud(self):
        glMatrixMode(GL_PROJECTION)
        glLoadIdentity()
        glOrtho(0, self.w, self.h, 0, -1, 1)
        glMatrixMode(GL_MODELVIEW)
        glLoadIdentity()
        glDisable(GL_DEPTH_TEST)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)

        tgt = self.scene.target
        cx, cy = self.w / 2.0, self.h / 2.0
        if not self.busy():
            glColor4f(0.94, 0.90, 0.82, 0.9 if tgt else 0.45)
            s = 3.0 if tgt else 2.0
            glBegin(GL_QUADS)
            glVertex2f(cx - s, cy - s); glVertex2f(cx + s, cy - s)
            glVertex2f(cx + s, cy + s); glVertex2f(cx - s, cy + s)
            glEnd()
        if self.fb is None and self.inspect is None and not self.notebook and not (self.menu is not None and self.menu.layout == "ending"):
            top = textrender.make_text(f"{story.ROOM_NAME}  ·  หลักฐาน {len(self.found)}/{story.TOTAL_EVIDENCE}  ·  Tab สมุดหลักฐาน", 20)
            textrender.draw_text(top, 24, 20)
        elif self.fb is not None and self.menu is None:
            ui.text("ย้อนเหตุการณ์ · คืนวันที่ 17 พฤศจิกายน 2548", 28, 22, 22, ui.GOLD)
        if self.flash_on and not self.busy():
            fl = textrender.make_text("ไฟฉาย: เปิด", 18, color=(232, 196, 120, 255))
            textrender.draw_text(fl, self.w - fl.w - 24, 20)
        if tgt and not self.busy():
            p = textrender.make_text(f"[E]  {tgt.prompt()}", 22, color=(246, 226, 180, 255))
            textrender.draw_text(p, cx - p.w / 2.0, cy + 36)
        if self.inspect is not None:
            self.draw_inspect_hud()
        if self.notebook:
            self.draw_notebook()
        elif self.menu is not None:
            self.draw_menu()
        if self.dialog:
            self.draw_dialog()
        elif not self.busy() and self.toast_text and time.perf_counter() < self.toast_until:
            t = textrender.make_text(self.toast_text, 20, bg=(18, 14, 11, 225))
            textrender.draw_text(t, cx - t.w / 2.0, self.h - t.h - 40)

        glDisable(GL_BLEND)
        glEnable(GL_DEPTH_TEST)


game = Game()


# ================================================================ 3) ฟังก์ชันบริการ
# ═════ [หมวด 14] ตัดบรรทัดภาษาไทย ═════
def wrap_thai(text, width):
    """ตัดบรรทัดภาษาไทยที่ช่องว่าง (ภาษาไทยเว้นวรรคระหว่างวลี) ไม่ให้ยาวเกิน width ตัวอักษร"""
    words, lines, cur = text.split(" "), [], ""
    for w in words:
        if cur and len(cur) + 1 + len(w) > width:
            lines.append(cur)
            cur = w
        else:
            cur = (cur + " " + w) if cur else w
    if cur:
        lines.append(cur)
    return lines


# ═════ [หมวด 1] callback display และ reshape ═════
def display():
    game.render()
    glutSwapBuffers()


def reshape(w, h):
    game.w, game.h = max(w, 1), max(h, 1)


# ═════ [หมวด 2] callback คีย์บอร์ด เมาส์ ลากเมาส์ ═════
MENU_KEYS = {"forward": -1, "back": 1, "left": -1, "right": 1, "turn_l": -1, "turn_r": 1}


def raw_char(key):
    if isinstance(key, bytes):
        try:
            return key.decode("latin-1")
        except Exception:
            return ""
    return str(key)


def keyboard(key, x, y):
    k = translate_key(key)
    ch = raw_char(key)
    if game.inspect is not None:                      # กำลังถือหลักฐานดูใกล้ ๆ
        if k in ("left", "right", "turn_l", "turn_r"):
            game.inspect_switch(-1 if k in ("left", "turn_l") else 1)
        elif game.dialog:
            if k == "use" or ch in (" ", "\r"):
                game.advance()
            elif k == "esc":
                game.dialog = game.dialog[-1:]
                game.advance()
        elif k in ("use", "esc") or ch in (" ", "\r"):
            game.close_inspect()
        return
    if game.dialog:                                   # กำลังอ่านบท: ปุ่มยืนยันทุกแบบคือ อ่านต่อ
        if k == "use" or ch in (" ", "\r"):
            game.advance()
        elif k == "esc" and game.fb is None:
            game.dialog = game.dialog[-1:]              # ข้ามไปประโยคสุดท้าย (ยกเว้นฉากย้อนเหตุการณ์)
            game.advance()
        return
    if game.notebook:
        if ch == "\t" or k == "esc":
            game.notebook = False
        elif k in ("left", "right", "turn_l", "turn_r"):
            game.nb_page = 1 - game.nb_page
        elif ch in ("1", "2"):
            game.nb_page = int(ch) - 1
        return
    if game.menu is not None:
        m = game.menu
        if k in MENU_KEYS:
            m.move(MENU_KEYS[k])
        elif k == "use" or ch in (" ", "\r"):
            m.choose()
        elif ch.isdigit() and ch != "0":
            m.choose(int(ch) - 1)
        elif k == "esc" and m.on_back:
            m.on_back()
        return
    if game.fb is not None:
        return
    if k == "esc":
        game.pause()
    elif ch == "\t":
        game.notebook = True
    elif k == "use" or ch == " ":
        if k == "use":
            game.scene.use()
    elif k == "flash":
        game.flash_on = not game.flash_on
    elif k:
        game.held.add(k)
    elif isinstance(key, bytes) and key and key[0] > 127:
        game.toast("กรุณาเปลี่ยนแป้นพิมพ์เป็นภาษาอังกฤษ (ABC) เพื่อใช้ปุ่ม W A S D")


def keyboard_up(key, x, y):
    k = translate_key(key)
    if k:
        game.held.discard(k)


SPECIAL = {GLUT_KEY_UP: "forward", GLUT_KEY_DOWN: "back", GLUT_KEY_LEFT: "turn_l", GLUT_KEY_RIGHT: "turn_r"}


def special(key, x, y):
    if key in SPECIAL:
        if game.menu is not None and not game.dialog:
            game.menu.move(MENU_KEYS[SPECIAL[key]])
        elif not game.busy():
            game.held.add(SPECIAL[key])


def special_up(key, x, y):
    if key in SPECIAL:
        game.held.discard(SPECIAL[key])


def mouse(button, state, x, y):
    if button != GLUT_LEFT_BUTTON:
        return
    if game.inspect is not None:                      # ลาก = หมุนของ, คลิกเฉย ๆ = อ่านบทต่อ
        ins = game.inspect
        if state == GLUT_DOWN:
            ins["drag"] = (x, y, x, y)
        else:
            if ins["drag"] and abs(x - ins["drag"][0]) + abs(y - ins["drag"][1]) < 6 and game.dialog:
                game.advance()
            ins["drag"] = None
        return
    if state == GLUT_DOWN and game.dialog:
        game.advance()
        return
    if state == GLUT_DOWN and game.notebook:
        for i, (rx, ry, rw, rh) in enumerate(game.nb_rects):
            if rx <= x <= rx + rw and ry <= y <= ry + rh:
                game.nb_page = i
        return
    if state == GLUT_DOWN and game.menu is not None and not game.notebook:
        i = game.menu.hit(x, y)
        if i is not None:
            game.menu.choose(i)
        return
    game.dragging = (state == GLUT_DOWN) and not game.busy()
    game.last_mouse = (x, y)


def passive_motion(x, y):
    if game.menu is not None and not game.dialog:
        i = game.menu.hit(x, y)
        if i is not None:
            game.menu.sel = i


def motion(x, y):
    ins = game.inspect
    if ins is not None and ins["drag"]:
        x0, y0, lx, ly = ins["drag"]
        ins["yaw"] += (x - lx) * 0.5
        ins["pitch"] = max(-80.0, min(80.0, ins["pitch"] + (y - ly) * 0.5))
        ins["auto"] = False
        ins["drag"] = (x0, y0, x, y)
        return
    if game.dragging:
        dx = x - game.last_mouse[0]
        dy = y - game.last_mouse[1]
        game.camera.look(dx * 0.22, -dy * 0.22)
        game.last_mouse = (x, y)


# ═════ [หมวด 1] วนรอบเกมด้วย glutTimerFunc ═════
def timer(value):
    now = time.perf_counter()
    dt = min(now - game.last, 0.05)
    game.last = now
    game.update(dt)
    glutPostRedisplay()
    glutTimerFunc(16, timer, 0)


# ================================================================ 2) ลงทะเบียนและเริ่มวนรอบ
# ═════ [หมวด 1] ลงทะเบียน callback และเริ่ม glutMainLoop ═════
def main():
    glutInit(sys.argv)
    glutInitDisplayMode(GLUT_RGBA | GLUT_DOUBLE | GLUT_DEPTH | GLUT_STENCIL)
    glutInitWindowSize(WIN_W, WIN_H)
    glutCreateWindow(b"Blood Inheritance")         # ชื่อหน้าต่างต้องเป็น bytes (สไลด์บทที่ 6)
    game.init_gl()
    glutDisplayFunc(display)
    glutReshapeFunc(reshape)
    glutKeyboardFunc(keyboard)
    glutKeyboardUpFunc(keyboard_up)
    glutSpecialFunc(special)
    glutSpecialUpFunc(special_up)
    glutMouseFunc(mouse)
    glutMotionFunc(motion)
    glutPassiveMotionFunc(passive_motion)
    glutIgnoreKeyRepeat(1)
    glutTimerFunc(16, timer, 0)
    glutMainLoop()


if __name__ == "__main__":
    main()

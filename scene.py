# scene.py — ของที่ขยับได้ จุดหลักฐาน 7 จุด และระบบเลือกวัตถุด้วยการมอง (ห้องพักพิมพ์ใจ ฉบับไฟนอล)
# เลือกวัตถุ: cos(theta) = d·v  (d = ทิศที่มอง, v = ทิศจากตาไปหาวัตถุ, เวกเตอร์หนึ่งหน่วยทั้งคู่)
# แอนิเมชัน: มุม/ระยะ = ค่าสุดท้าย x smoothstep(t)  (เอกสาร Interpolation)
# บานพับ: T(p) · R(theta) · T(-p)  หมุนรอบจุดหมุน p  (เอกสาร Matrices)

import math
import os
import random
from OpenGL.GL import *
from OpenGL.GLU import *
import story
import shaders
from vecmath import vec3, dot, length, smoothstep
from room import (Model, sphere, decal, knob, pillow_shape, fan_blades, WARDROBE, VANITY, VANITY_DRAWERS, NIGHTSTAND,
                  WINDOW, TVSTAND, curtain_panels, CURTAIN_TOP, FAN, SUITCASE, MATTRESS_TOP, BED, TABLE, SWITCH, LETTER_POS, FLOOR_LAMP, RD, BIN)
HERE = os.path.dirname(os.path.abspath(__file__))
from shapes import tray, rounded_rect, polyline_tube, bbox, lathe, loft, ring, tube

shaders.MATERIALS.update({
    "tv_on":    ("tv_static", (0.85, 0.92, 1.0), 0.0, 0.0, 4, 1.3, 1.0),
    "fan_blur": ("white", (0.15, 0.35, 0.62), 0.0, 0.2, 8, 0.0, 0.35),
    "piya":     ("piya", (1.0, 1.0, 1.0), 0.0, 0.0, 4, 0.0, 1.0),
    "ruby":     ("white", (0.55, 0.02, 0.04), 0.0, 1.6, 96, 0.05, 1.0),
    "camera_body": ("aluminium", (0.85, 0.85, 0.88), 0.0, 1.2, 64, 0.0, 1.0),
    "nokia":    ("white", (0.07, 0.08, 0.11), 0.0, 0.45, 48, 0.0, 1.0),
    "lcd":      ("white", (0.55, 0.68, 0.45), 0.0, 0.3, 16, 0.25, 1.0),
    "case_pocket":   ("white", (0.20, 0.14, 0.10), 0.2, 0.05, 4, 0.0, 1.0),
    "receipt_paper": ("receipt", (1.0, 0.98, 0.94), 0.0, 0.05, 4, 0.0, 1.0),
})


# ═════ [หมวด 11] แอนิเมชันเปิดปิด จุดโต้ตอบ บานพับ ═════
class Anim:
    """ค่า t จาก 0 (ปิด) ถึง 1 (เปิด) เคลื่อนด้วยความเร็วคงที่ แล้วทำให้นุ่มด้วย smoothstep"""

    def __init__(self, speed=2.2):
        self.t = 0.0
        self.target = 0.0
        self.speed = speed

    def toggle(self):
        self.target = 0.0 if self.target > 0.5 else 1.0

    def update(self, dt):
        step = self.speed * dt
        if self.t < self.target:
            self.t = min(self.target, self.t + step)
        elif self.t > self.target:
            self.t = max(self.target, self.t - step)

    def e(self):
        return smoothstep(0.0, 1.0, self.t)

    def is_open(self):
        return self.t > 0.9


class Interactable:
    def __init__(self, key, center, prompt, on_use, min_cos=0.965, max_dist=1.9, requires=None):
        self.key = key
        self.center_fn = center if callable(center) else (lambda c=vec3(*center): c)
        self.prompt_fn = prompt if callable(prompt) else (lambda p=prompt: p)
        self.on_use = on_use
        self.min_cos = min_cos
        self.max_dist = max_dist
        self.requires = requires

    def center(self):
        return self.center_fn()

    def prompt(self):
        return self.prompt_fn()


def pivot(px, py, pz, angle, ax, ay, az):
    """หมุนรอบจุดหมุน: T(p) · R · T(-p)"""
    glTranslatef(px, py, pz)
    glRotatef(angle, ax, ay, az)
    glTranslatef(-px, -py, -pz)


def toggle_word(anim, open_word, close_word):
    return lambda: close_word if anim.target > 0.5 else open_word


class Scene:
    def __init__(self, game, quadric):
        self.game = game
        self.target = None
        q = quadric
        # ---- แอนิเมชันทั้งหมด
        self.wdoors = [Anim(1.6) for _ in range(3)]
        self.vdrawer = Anim(2.0)
        self.ndrawer = Anim(2.0)
        self.shutters = Anim(1.2)
        self.tvdoors = Anim(1.8)
        self.pillow = Anim(2.2)
        self.lid = Anim(1.4)
        self.anims = self.wdoors + [self.vdrawer, self.ndrawer, self.shutters, self.tvdoors, self.pillow, self.lid]
        self.fan_on = False
        self.fan_speed = 0.0
        self.fan_angle = 0.0
        self.tv_on = False
        self.seen_window = False

        x0, x1, z0, z1, h = WARDROBE
        self.door_span = []
        for i in range(3):
            za = z0 + 0.02 + i * (z1 - z0 - 0.04) / 3.0
            zb = za + (z1 - z0 - 0.04) / 3.0 - 0.004
            self.door_span.append((za, zb))

        def wdoor(i):
            def build(mb):
                za, zb = self.door_span[i]
                bbox(mb["wood"], x1 - 0.022, 0.10, za, x1 + 0.004, h - 0.06, zb, 0.004, 1.0)
                for ya, yb in ((1.06, 1.84), (0.20, 0.96)):
                    bbox(mb["wood_dark"], x1 + 0.002, ya, za + 0.06, x1 + 0.014, yb, zb - 0.06, 0.008, 1.0)
                kz = zb - 0.04 if i == 0 else za + 0.04
                sphere(mb["brass"], x1 + 0.025, 1.00, kz, 0.013)
            return build
        self.m_wdoor = [Model(wdoor(i), q) for i in range(3)]

        # ลิ้นชักขวาของโต๊ะเครื่องแป้ง + กล้องดิจิทัล
        vx0, vx1 = VANITY_DRAWERS[1]
        vz1, vh = VANITY[3], VANITY[4]

        def vdrawer(mb):
            bbox(mb["wood"], vx0, 0.56, vz1 - 0.025, vx1, vh - 0.035, vz1, 0.005, 1.0)
            bbox(mb["wood"], vx0 + 0.01, 0.56, vz1 - 0.33, vx1 - 0.01, 0.568, vz1 - 0.025, 0.002, 1.0)
            bbox(mb["wood"], vx0 + 0.01, 0.56, vz1 - 0.33, vx0 + 0.022, 0.68, vz1 - 0.025, 0.002, 1.0)
            bbox(mb["wood"], vx1 - 0.022, 0.56, vz1 - 0.33, vx1 - 0.01, 0.68, vz1 - 0.025, 0.002, 1.0)
            bbox(mb["wood"], vx0 + 0.01, 0.56, vz1 - 0.33, vx1 - 0.01, 0.68, vz1 - 0.318, 0.002, 1.0)
            knob(mb["brass"], (vx0 + vx1) / 2, 0.64, vz1)
            # กล้องดิจิทัลคอมแพ็กต์ (ขนาดจริง 9.5 x 6 x 2.5 ซม.)
            cx, cz = (vx0 + vx1) / 2, vz1 - 0.17
            bbox(mb["camera_body"], cx - 0.0475, 0.568, cz - 0.03, cx + 0.0475, 0.593, cz + 0.03, 0.006)
            lathe(mb["black_plastic"], cx + 0.02, 0.593, cz, [(0.018, 0.0), (0.016, 0.012), (0.012, 0.014), (0.0, 0.014)], 16)
            bbox(mb["black_plastic"], cx - 0.04, 0.5675, cz - 0.022, cx + 0.005, 0.568, cz + 0.022, 0.001)
        self.m_vdrawer = Model(vdrawer, q)

        # ลิ้นชักโต๊ะข้างเตียง (หน้าลิ้นชักหันทิศตะวันออก)
        nx0, nx1, nz0, nz1, nh = NIGHTSTAND

        def ndrawer(mb):
            bbox(mb["wood"], nx1 - 0.025, 0.41, nz0 + 0.02, nx1 + 0.002, nh - 0.035, nz1 - 0.02, 0.005, 1.0)
            bbox(mb["wood"], nx0 + 0.04, 0.41, nz0 + 0.03, nx1 - 0.025, 0.418, nz1 - 0.03, 0.002, 1.0)
            sphere(mb["brass"], nx1 + 0.012, 0.49, (nz0 + nz1) / 2, 0.013)
            lathe(mb["plastic_green"], 0.25, 0.418, 3.70, [(0.011, 0.0), (0.012, 0.045), (0.006, 0.05), (0.006, 0.065), (0.0, 0.066)], 12, cap_bot=True)
            bbox(mb["book_brown"], 0.12, 0.418, 3.80, 0.30, 0.435, 3.93, 0.003, 4.0)
        self.m_ndrawer = Model(ndrawer, q)

        # บานหน้าต่างกรอบไม้ 2 บาน กระจก 3 ช่องต่อบาน
        wx0, wx1, wy0, wy1 = WINDOW
        mid = (wx0 + wx1) / 2

        def leaf(xa, xb):
            def build(mb):
                ya, yb = wy0 + 0.05, wy1 - 0.05
                for (a, b, c, d) in ((xa, ya, xb, ya + 0.06), (xa, yb - 0.06, xb, yb), (xa, ya, xa + 0.05, yb), (xb - 0.05, ya, xb, yb)):
                    bbox(mb["wood_dark"], a, b, -0.05, c, d, -0.02, 0.004, 1.0)
                for k in (1, 2):
                    yk = ya + (yb - ya) * k / 3.0
                    bbox(mb["wood_dark"], xa + 0.05, yk - 0.015, -0.045, xb - 0.05, yk + 0.015, -0.025, 0.003, 1.0)
                sphere(mb["brass"], xb - 0.03 if xa < mid else xa + 0.03, (wy0 + wy1) / 2, -0.012, 0.012)
            return build

        def glass(xa, xb):
            def build(mb):
                mb["glass"].quad((0, 0, 1), [(xa + 0.05, wy0 + 0.11, -0.035), (xb - 0.05, wy0 + 0.11, -0.035),
                                             (xb - 0.05, wy1 - 0.11, -0.035), (xa + 0.05, wy1 - 0.11, -0.035)],
                                 [(0, 0), (1, 0), (1, 1), (0, 1)])
            return build
        self.m_leaf = [Model(leaf(wx0 + 0.05, mid), q), Model(leaf(mid, wx1 - 0.05), q)]
        self.m_leafglass = [Model(glass(wx0 + 0.05, mid), q), Model(glass(mid, wx1 - 0.05), q)]
        self.leaf_pivot = [(wx0 + 0.05, -1.0), (wx1 - 0.05, 1.0)]
        self.m_curtain = Model(curtain_panels, q)
        self.time = 0.0

        # บานตู้ทีวี 2 บาน
        tx0, tx1, tz0, tz1, th = TVSTAND

        def tvdoor(xa, xb, kx):
            def build(mb):
                bbox(mb["wood"], xa, 0.085, tz1 - 0.02, xb, th - 0.035, tz1, 0.004, 1.0)
                bbox(mb["wood_dark"], xa + 0.05, 0.13, tz1 - 0.002, xb - 0.05, th - 0.08, tz1 + 0.008, 0.006, 1.0)
                sphere(mb["brass"], kx, 0.30, tz1 + 0.015, 0.012)
            return build
        self.m_tvdoor = [Model(tvdoor(tx0 + 0.025, 4.495, 4.45), q), Model(tvdoor(4.505, tx1 - 0.025, 4.55), q)]
        self.tvdoor_pivot = [(tx0 + 0.025, -1.0), (tx1 - 0.025, 1.0)]
        self.m_tvon = Model(lambda mb: decal(mb["tv_on"], (0, 0, 1), (4.285, th + 0.065, 0.4425), (4.645, th + 0.065, 0.4425),
                                             (4.645, th + 0.395, 0.4425), (4.285, th + 0.395, 0.4425)), q)

        # ใบพัดลม + แผ่นเบลอเมื่อหมุนเร็ว
        self.m_blades = Model(lambda mb: fan_blades(mb["fan_blue"]), q)
        self.m_blur = Model(lambda mb: loft(mb["fan_blur"], [(0.03, 0.0, 0.0, 0.20, 0.20), (0.031, 0.0, 0.0, 0.0, 0.0)], axis="z", slices=32), q)

        # หมอนใบที่ยกได้
        bx0, bx1, bz0, bz1 = BED
        self.m_pillow = Model(lambda mb: pillow_shape(mb["pillowcase"], bx0 + 0.14, bx0 + 0.62, bz0 + 0.08, bz0 + 0.74,
                                                      MATTRESS_TOP - 0.01, 0.13), q)

        # ฝากระเป๋าเดินทาง + ใบเสร็จและจดหมายลาออกข้างใน
        sx0, sx1, sz0, sz1, sh = SUITCASE

        def lid(mb):
            # ฝากระเป๋า: เปลือกกลวงหันด้านเปิดลง บุผ้าด้านใน + กระเป๋าตาข่ายและสายรัดผ้า
            tray(mb["case_shell"], mb["case_lining"], sx0, sz0, sx1, sz1, sh + 0.11, sh, r=0.05, t=0.012, rb=0.02, s=3.0)
            loop = rounded_rect(sx0 - 0.002, sz0 - 0.002, sx1 + 0.002, sz1 + 0.002, 0.052)
            polyline_tube(mb["case_trim"], [(px, sh + 0.004, pz) for px, pz in loop + loop[:1]], 0.0045, 6)
            bbox(mb["case_pocket"], sx0 + 0.04, sh + 0.095, sz0 + 0.05, sx1 - 0.04, sh + 0.098, sz0 + 0.30, 0.002)
            for zz in (sz0 + 0.42, sz1 - 0.12):
                bbox(mb["case_trim"], sx0 + 0.013, sh + 0.096, zz - 0.012, sx1 - 0.013, sh + 0.099, zz + 0.012, 0.001)
            for zz in (sz0 + 0.12, sz1 - 0.12):                     # ตัวล็อกครึ่งบน
                bbox(mb["brass"], sx1 - 0.001, sh + 0.002, zz - 0.016, sx1 + 0.007, sh + 0.03, zz + 0.016, 0.002)
        self.m_lid = Model(lid, q)

        def papers(mb):
            decal(mb["receipt_paper"], (0, 1, 0), (sx0 + 0.08, sh - 0.024, sz0 + 0.30), (sx0 + 0.16, sh - 0.024, sz0 + 0.30),
                  (sx0 + 0.16, sh - 0.024, sz0 + 0.12), (sx0 + 0.08, sh - 0.024, sz0 + 0.12))
            decal(mb["paper"], (0, 1, 0), (sx0 + 0.20, sh - 0.022, sz0 + 0.42), (sx0 + 0.41, sh - 0.022, sz0 + 0.42),
                  (sx0 + 0.41, sh - 0.022, sz0 + 0.12), (sx0 + 0.20, sh - 0.022, sz0 + 0.12))
        self.m_papers = Model(papers, q)

        # ต่างหูทับทิม (ใต้โต๊ะเครื่องแป้ง)
        def earring(mb):
            ring(mb["gold"], (1.22, 0.006, 0.36), (0.3, 1.0, 0.2), 0.012, 0.0025, seg=18, sides=6)
            sphere(mb["ruby"], 1.226, 0.008, 0.372, 0.008, 10, 8)
        self.m_earring = Model(earring, q)

        # ถุงหลักฐานบนโต๊ะอาหาร: โทรศัพท์ Nokia + เศษกระดุมข้อมือทอง
        ty = TABLE[3]

        def bag_items(mb):
            bbox(mb["nokia"], 4.70, ty + 0.004, 3.80, 4.745, ty + 0.022, 3.905, 0.008)
            bbox(mb["lcd"], 4.708, ty + 0.0225, 3.81, 4.737, ty + 0.0235, 3.845, 0.001)
            lathe(mb["gold"], 4.86, ty + 0.004, 3.86, [(0.009, 0.0), (0.009, 0.003), (0.0, 0.004)], 14)
        self.m_bagitems = Model(bag_items, q)

        def bags(mb):
            bbox(mb["bag"], 4.68, ty + 0.002, 3.77, 4.77, ty + 0.03, 3.93, 0.01)
            bbox(mb["bag"], 4.83, ty + 0.002, 3.83, 4.90, ty + 0.012, 3.90, 0.005)
        self.m_bags = Model(bags, q)

        # ═════ [หมวด 12] สร้างแผ่นภาพตัวละครสูงเท่าคนจริง ═════
        # ตัวละครเป็นแผ่นภาพตั้งหันหากล้องเสมอ (billboard) สูงเท่าส่วนสูงจริง กว้างตามสัดส่วนภาพ
        self.piya_pos = (3.75, 4.70)
        self.m_actor = {}
        for key, fname, height in (("piya", "piya_silhouette", 1.72), ("somsak", "somsak", 1.68), ("phum", "phum", 1.78),
                                   ("ratri", "ratri", 1.60), ("bua", "bua", 1.58)):
            try:
                from PIL import Image
                iw, ih = Image.open(os.path.join(HERE, "assets", "portraits", fname + ".png")).size
            except Exception:
                iw, ih = 1, 3
            hw = 0.5 * height * iw / ih

            def build(mb, key=key, hw=hw, height=height):
                decal(mb[key], (0, 0, 1), (-hw, 0.0, 0.0), (hw, 0.0, 0.0), (hw, height, 0.0), (-hw, height, 0.0))
            self.m_actor[key] = Model(build, q)
        self.m_foot = Model(lambda mb: decal(mb["foot_shadow"], (0, 1, 0), (-0.32, 0.004, 0.22), (0.32, 0.004, 0.22),
                                             (0.32, 0.004, -0.22), (-0.32, 0.004, -0.22)), q)
        # ฉากย้อนเหตุการณ์: {ตัวละคร: [x, z, ความทึบ]}  ปิยะอยู่ข้างประตูตลอดเกมปกติ
        self.actors = {"piya": [self.piya_pos[0], self.piya_pos[1], 1.0]}

        # ═════ [หมวด 11] รายการจุดที่โต้ตอบได้ทั้งหมด ═════
        # ---- จุดที่โต้ตอบได้
        g = game
        lx, lz = LETTER_POS
        vcx = (vx0 + vx1) / 2
        self.items = [
            # หลักฐาน 7 จุด
            Interactable("letter", (lx, 0.02, lz), self.ev_prompt("letter"), lambda: g.found_evidence("letter"), min_cos=0.93, max_dist=2.3),
            Interactable("clock", (1.88, 0.03, 0.62), self.ev_prompt("clock"), lambda: g.found_evidence("clock"), min_cos=0.95, max_dist=2.2),
            Interactable("earring", (1.22, 0.01, 0.36), self.ev_prompt("earring"), lambda: g.found_evidence("earring"), min_cos=0.96, max_dist=2.2),
            Interactable("camera", lambda: vec3(vcx, 0.58, VANITY[3] - 0.17 + 0.30 * self.vdrawer.e()), self.ev_prompt("camera"),
                         lambda: g.found_evidence("camera"), min_cos=0.96, requires=lambda: self.vdrawer.is_open()),
            Interactable("bag", (4.80, ty + 0.03, 3.86), self.ev_prompt("bag"), lambda: g.found_evidence("bag"), min_cos=0.95),
            Interactable("photo", (4.95, 0.67, 0.20), self.ev_prompt("photo"), lambda: g.found_evidence("photo"), min_cos=0.96),
            Interactable("suitcase", (2.37, 0.12, 2.55), self.ev_prompt("suitcase"), lambda: g.found_evidence("suitcase"),
                         min_cos=0.95, requires=lambda: self.lid.is_open()),
            # ของที่ใช้งานได้
            Interactable("switch", (SWITCH[0], SWITCH[1], RD - 0.01), lambda: "ปิดไฟเพดาน" if g.lights["ceil"] else "เปิดไฟเพดาน",
                         lambda: g.toggle_light("ceil"), min_cos=0.97),
            Interactable("ceiling", (3.0, 2.6, 2.5), "โคมเพดาน", lambda: g.say(story.FLAVOR["ceiling"]), min_cos=0.985, max_dist=2.6),
            Interactable("bedlamp", (0.2, 1.0, 3.73), lambda: "ปิดโคมข้างเตียง" if g.lights["bed"] else "เปิดโคมข้างเตียง",
                         lambda: g.toggle_light("bed"), min_cos=0.96),
            Interactable("floorlamp", (FLOOR_LAMP[0], 1.40, FLOOR_LAMP[1]), lambda: "ปิดโคมตั้งพื้น" if g.lights["floor"] else "เปิดโคมตั้งพื้น",
                         lambda: g.toggle_light("floor"), min_cos=0.96),
            Interactable("window", (3.0, 1.55, -0.02), toggle_word(self.shutters, "เปิดหน้าต่าง", "ปิดหน้าต่าง"), self.use_window, min_cos=0.93, max_dist=2.4),
            Interactable("ndrawer", (0.42, 0.49, 3.775), toggle_word(self.ndrawer, "เปิดลิ้นชักโต๊ะข้างเตียง", "ปิดลิ้นชัก"),
                         lambda: self.ndrawer.toggle(), min_cos=0.96),
            Interactable("vdrawer", (vcx, 0.64, VANITY[3] + 0.01), toggle_word(self.vdrawer, "เปิดลิ้นชักโต๊ะเครื่องแป้ง", "ปิดลิ้นชัก"),
                         lambda: self.vdrawer.toggle(), min_cos=0.97),
            Interactable("tvdoors", (4.5, 0.30, 0.46), toggle_word(self.tvdoors, "เปิดบานตู้ทีวี", "ปิดบานตู้ทีวี"),
                         lambda: self.tvdoors.toggle(), min_cos=0.96),
            Interactable("tv", (4.46, 0.78, 0.44), lambda: "ปิดทีวี" if self.tv_on else "เปิดทีวี", self.use_tv, min_cos=0.96),
            Interactable("fan", (FAN[0], FAN[2], FAN[1]), lambda: "ปิดพัดลม" if self.fan_on else "เปิดพัดลม", self.use_fan, min_cos=0.95),
            Interactable("pillow", (0.38, MATTRESS_TOP + 0.07, BED[2] + 0.41), toggle_word(self.pillow, "ยกหมอน", "วางหมอนคืน"),
                         self.use_pillow, min_cos=0.95, max_dist=2.2),
            Interactable("lid", (2.37, 0.20, 2.55), toggle_word(self.lid, "เปิดฝากระเป๋าเดินทาง", "ปิดฝากระเป๋า"),
                         lambda: self.lid.toggle(), min_cos=0.95, requires=lambda: not self.lid.is_open()),
            Interactable("door", (3.0, 1.10, RD - 0.03), "ประตูทางเข้า", lambda: g.say(story.FLAVOR["door"]), min_cos=0.95),
            Interactable("piya", (self.piya_pos[0], 1.45, self.piya_pos[1]), lambda: ("สรุปคดีกับ สิบตำรวจตรีปิยะ" if len(g.found) >= story.ACCUSE_MIN else "คุยกับ สิบตำรวจตรีปิยะ"), g.talk_piya, min_cos=0.95, max_dist=2.4),
            Interactable("bin", (BIN[0], 0.32, BIN[1]), "ถังขยะ", lambda: g.say(story.FLAVOR["bin"]), min_cos=0.96),
            Interactable("calendar", (3.795, 1.63, RD - 0.01), "ปฏิทิน", lambda: g.say(story.FLAVOR["calendar"]), min_cos=0.97),
            Interactable("shrine", (4.5, 2.15, 0.12), "หิ้งพระ", lambda: g.say(story.FLAVOR["shrine"]), min_cos=0.975, max_dist=2.4),
        ]
        for i in range(3):
            za, zb = self.door_span[i]
            self.items.append(Interactable(f"wdoor{i}", (x1 + 0.01, 1.0, (za + zb) / 2),
                                           toggle_word(self.wdoors[i], f"เปิดตู้เสื้อผ้าบานที่ {i + 1}", "ปิดบานตู้"),
                                           self.wdoors[i].toggle, min_cos=0.97))

    # ------------------------------------------------------------ การใช้งาน
    def ev_prompt(self, key):
        name = story.EVIDENCE[key]["name"]
        return lambda: (f"ดูอีกครั้ง · {name}" if key in self.game.found else f"ตรวจสอบ · {name}")

    def use_window(self):
        self.shutters.toggle()
        if not self.seen_window:
            self.seen_window = True
            self.game.say(story.FLAVOR["window"])

    def use_tv(self):
        self.tv_on = not self.tv_on

    def use_fan(self):
        self.fan_on = not self.fan_on

    def use_pillow(self):
        self.pillow.toggle()
        if self.pillow.target > 0.5:
            self.game.say([(story.D, "ใต้หมอนว่างเปล่า ตำรวจตรวจไปแล้ว")])

    def update(self, dt):
        self.time += dt
        for a in self.anims:
            a.update(dt)
        goal = 720.0 if self.fan_on else 0.0
        self.fan_speed += (goal - self.fan_speed) * min(1.0, dt * 0.9)
        self.fan_angle = (self.fan_angle + self.fan_speed * dt) % 360.0

    # ═════ [หมวด 11] เลือกวัตถุด้วย dot product ═════
    def find_target(self, eye, fwd):
        """เลือกวัตถุที่ cos(theta) มากที่สุดในบรรดาที่ผ่านเงื่อนไข"""
        best, best_cos = None, -1.0
        for it in self.items:
            if it.requires is not None and not it.requires():
                continue
            v = it.center() - eye
            d = length(v)
            if d > it.max_dist or d < 1e-6:
                continue
            c = dot(fwd, v / d)
            if c >= it.min_cos and c > best_cos:
                best, best_cos = it, c
        self.target = best
        return best

    def use(self):
        if self.target is not None:
            self.target.on_use()

    def hl(self, *keys):
        return 1.0 if (self.target is not None and self.target.key in keys) else 0.0

    # ------------------------------------------------------------ วาด
    # ═════ [หมวด 11] วาดของขยับได้: บานพับ ลิ้นชัก ม่านปลิว (shear) ═════
    def draw_opaque(self, r):
        x1 = WARDROBE[1]
        for i in range(3):
            za, zb = self.door_span[i]
            hz, sg = (za, 1.0) if i == 0 else (zb, -1.0)
            glPushMatrix()
            pivot(x1 + 0.004, 0.0, hz, sg * 100.0 * self.wdoors[i].e(), 0.0, 1.0, 0.0)
            self.m_wdoor[i].draw(r, self.hl(f"wdoor{i}"))
            glPopMatrix()
        glPushMatrix()
        glTranslatef(0.0, 0.0, 0.30 * self.vdrawer.e())
        self.m_vdrawer.draw(r, self.hl("vdrawer", "camera"))
        glPopMatrix()
        glPushMatrix()
        glTranslatef(0.26 * self.ndrawer.e(), 0.0, 0.0)
        self.m_ndrawer.draw(r, self.hl("ndrawer"))
        glPopMatrix()
        for i in range(2):
            px, sg = self.leaf_pivot[i]
            glPushMatrix()
            pivot(px, 0.0, -0.02, sg * 100.0 * self.shutters.e(), 0.0, 1.0, 0.0)
            self.m_leaf[i].draw(r, self.hl("window"))
            glPopMatrix()
        for i in range(2):
            px, sg = self.tvdoor_pivot[i]
            glPushMatrix()
            pivot(px, 0.0, TVSTAND[3], sg * 95.0 * self.tvdoors.e(), 0.0, 1.0, 0.0)
            self.m_tvdoor[i].draw(r, self.hl("tvdoors"))
            glPopMatrix()
        if self.tv_on:
            glMatrixMode(GL_TEXTURE)
            glPushMatrix()
            glTranslatef(random.random(), random.random(), 0.0)
            glMatrixMode(GL_MODELVIEW)
            self.m_tvon.draw(r, self.hl("tv"))
            glMatrixMode(GL_TEXTURE)
            glPopMatrix()
            glMatrixMode(GL_MODELVIEW)
        fx, fz, fh, fyaw = FAN
        glPushMatrix()
        glTranslatef(fx, fh, fz)
        glRotatef(fyaw, 0.0, 1.0, 0.0)
        glRotatef(self.fan_angle, 0.0, 0.0, 1.0)
        self.m_blades.draw(r, self.hl("fan"))
        glPopMatrix()
        p = self.pillow.e()
        glPushMatrix()
        glTranslatef(0.28 * p, 0.16 * p, 0.0)
        pivot(BED[0] + 0.38, MATTRESS_TOP + 0.06, BED[2] + 0.41, 20.0 * p, 0.0, 0.0, 1.0)
        self.m_pillow.draw(r, self.hl("pillow"))
        glPopMatrix()
        # ม่านปลิวเมื่อเปิดหน้าต่าง: shear matrix  z' = z + s(t) * (y_ราว - y)  ชายผ้าขยับมากสุด หัวผ้าอยู่กับที่
        t = self.time
        s = self.shutters.e() * (0.10 + 0.06 * math.sin(1.3 * t) + 0.03 * math.sin(3.7 * t + 1.0))
        glPushMatrix()
        glMultMatrixf([1, 0, 0, 0,  0, 1, -s, 0,  0, 0, 1, 0,  0, 0, s * CURTAIN_TOP, 1])
        self.m_curtain.draw(r, self.hl("window") * 0.3)
        glPopMatrix()
        self.m_papers.draw(r, self.hl("suitcase"))
        glPushMatrix()
        pivot(SUITCASE[0], SUITCASE[4], 0.0, 90.0 * self.lid.e(), 0.0, 0.0, 1.0)      # ฝาตั้งฉาก พิงปลายเตียง
        self.m_lid.draw(r, self.hl("lid"))
        glPopMatrix()
        self.m_earring.draw(r, self.hl("earring"))
        if not self.game.past_view():
            self.m_bagitems.draw(r, self.hl("bag"))

    # ═════ [หมวด 11] กระจกหน้าต่าง ถุงหลักฐาน ใบพัดเบลอ ═════
    def draw_transparent(self, r):
        for i in range(2):
            px, sg = self.leaf_pivot[i]
            glPushMatrix()
            pivot(px, 0.0, -0.02, sg * 100.0 * self.shutters.e(), 0.0, 1.0, 0.0)
            self.m_leafglass[i].draw(r)
            glPopMatrix()
        if not self.game.past_view():
            self.m_bags.draw(r, self.hl("bag"))
        if self.fan_speed > 250.0:
            fx, fz, fh, fyaw = FAN
            glPushMatrix()
            glTranslatef(fx, fh, fz)
            glRotatef(fyaw, 0.0, 1.0, 0.0)
            self.m_blur.draw(r)
            glPopMatrix()
        # ═════ [หมวด 12] หมุนแผ่นภาพให้หันหากล้อง ═════
        # ตัวละคร: หมุนรอบแกน y ให้หันหากล้อง  มุม = atan2(กล้อง x - ตัวละคร x, กล้อง z - ตัวละคร z)
        cam = self.game.camera.pos
        order = sorted(self.actors.items(), key=lambda kv: -((cam[0] - kv[1][0]) ** 2 + (cam[2] - kv[1][1]) ** 2))
        for key, (px, pz, a) in order:          # วาดจากไกลไปใกล้ เพื่อให้การผสมสีโปร่งใสถูกต้อง
            if a <= 0.01:
                continue
            ang = math.degrees(math.atan2(cam[0] - px, cam[2] - pz))
            glPushMatrix()
            glTranslatef(px, 0.0, pz)
            self.draw_alpha(r, self.m_foot, "foot_shadow", a)
            glRotatef(ang, 0.0, 1.0, 0.0)
            self.draw_alpha(r, self.m_actor[key], key, a, self.hl("piya") * 0.5 if key == "piya" else 0.0)
            glPopMatrix()

    def draw_alpha(self, r, model, mat, a, hl=0.0):
        """วาดด้วยความทึบ a (ใช้ตอนตัวละครค่อย ๆ ปรากฏในฉากย้อนเหตุการณ์)"""
        t = shaders.MATERIALS[mat]
        if a < 0.999:
            shaders.MATERIALS[mat] = t[:6] + (t[6] * a,)
        model.draw(r, hl)
        shaders.MATERIALS[mat] = t

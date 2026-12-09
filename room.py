# room.py — ห้องพักพิมพ์ใจ ฉบับไฟนอล: ห้อง 6.0 x 5.0 ม. เพดาน 2.8 ม. (ไม่มีห้องน้ำ)
# พิกัด: x = 0..6.0 (ตะวันตก -> ตะวันออก), z = 0..5.0 (ผนังเหนือ/หน้าต่าง -> ผนังใต้/ประตู), y = ความสูง (เมตร)
# ตำแหน่งและขนาดทุกชิ้นตรงกับภาพร่างที่อนุมัติ (ตาราง FURNITURE_SIZES ท้ายไฟล์)
# รูปทรงโค้งสร้างจาก shapes.py และโปรไฟล์ที่ดึงจากภาพถ่ายของจริง (assets/profiles.json)

import math
import random
from collections import defaultdict
from OpenGL.GL import *
from OpenGL.GLU import *
from shapes import norm, cross, tray, rounded_rect, surface, soft_box, superquadric, lathe, loft, tube, polyline_tube, ring, bbox, patch, quad_auto

# ═════ [หมวด 6] ขนาดห้อง ═════
RW, RD, RH = 6.0, 5.0, 2.8
MAIN_DOOR = (2.55, 3.45)               # ประตูทางเข้า ผนังใต้ กว้าง 0.90 สูง 2.10
WINDOW = (2.40, 3.60, 0.90, 2.20)      # หน้าต่างผนังเหนือ x0, x1, y0, y1
FAN_LIGHT = (3.00, 2.68, 2.50)         # โคมเพดาน (ชื่อเดิมเพื่อให้ไฟล์อื่นใช้ต่อได้)
LAMP = (0.20, 0.60, 3.73)              # ฐานโคมไฟบนโต๊ะข้างเตียง


# ================================================================ เครื่องมือสร้างรูปทรง
# ═════ [หมวด 1] display list: เก็บรูปทรงแยกตามวัสดุ ═════
class MeshBuilder:
    def __init__(self):
        self.quads = []
        self.ops = []

    def quad(self, normal, pts, uvs):
        self.quads.append((normal, pts, uvs))

    def emit(self, quadric):
        if self.quads:
            glBegin(GL_QUADS)
            for n, pts, uvs in self.quads:
                if isinstance(n[0], (tuple, list)):          # normal รายจุด (ผิวโค้งเรียบ)
                    for nn, p, t in zip(n, pts, uvs):
                        glNormal3f(nn[0], nn[1], nn[2])
                        glTexCoord2f(t[0], t[1])
                        glVertex3f(p[0], p[1], p[2])
                else:
                    glNormal3f(n[0], n[1], n[2])
                    for p, t in zip(pts, uvs):
                        glTexCoord2f(t[0], t[1])
                        glVertex3f(p[0], p[1], p[2])
            glEnd()
        for op in self.ops:
            op(quadric)


class Model:
    """ชุด display list แยกตามวัสดุ"""

    def __init__(self, build_fn, quadric):
        mbs = defaultdict(MeshBuilder)
        build_fn(mbs)
        self.parts = []
        for mat, mb in mbs.items():
            lid = glGenLists(1)
            glNewList(lid, GL_COMPILE)
            mb.emit(quadric)
            glEndList()
            self.parts.append((mat, lid))

    def draw(self, renderer, highlight=0.0):
        for mat, lid in self.parts:
            renderer.apply_material(mat, highlight)
            glCallList(lid)

    def draw_raw(self):
        """วาดเฉพาะรูปทรง (ใช้ตอนวาดเงา)"""
        for mat, lid in self.parts:
            glCallList(lid)


def box(mb, x0, y0, z0, x1, y1, z1, s=1.0, skip=()):
    """กล่องสี่เหลี่ยม 6 หน้า (UV ตามขนาดจริงเป็นเมตร x s)"""
    if "px" not in skip:
        mb.quad((1, 0, 0), [(x1, y0, z0), (x1, y0, z1), (x1, y1, z1), (x1, y1, z0)],
                [(z0 * s, y0 * s), (z1 * s, y0 * s), (z1 * s, y1 * s), (z0 * s, y1 * s)])
    if "nx" not in skip:
        mb.quad((-1, 0, 0), [(x0, y0, z1), (x0, y0, z0), (x0, y1, z0), (x0, y1, z1)],
                [(z1 * s, y0 * s), (z0 * s, y0 * s), (z0 * s, y1 * s), (z1 * s, y1 * s)])
    if "py" not in skip:
        mb.quad((0, 1, 0), [(x0, y1, z0), (x0, y1, z1), (x1, y1, z1), (x1, y1, z0)],
                [(x0 * s, z0 * s), (x0 * s, z1 * s), (x1 * s, z1 * s), (x1 * s, z0 * s)])
    if "ny" not in skip:
        mb.quad((0, -1, 0), [(x0, y0, z0), (x1, y0, z0), (x1, y0, z1), (x0, y0, z1)],
                [(x0 * s, z0 * s), (x1 * s, z0 * s), (x1 * s, z1 * s), (x0 * s, z1 * s)])
    if "pz" not in skip:
        mb.quad((0, 0, 1), [(x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)],
                [(x0 * s, y0 * s), (x1 * s, y0 * s), (x1 * s, y1 * s), (x0 * s, y1 * s)])
    if "nz" not in skip:
        mb.quad((0, 0, -1), [(x1, y0, z0), (x0, y0, z0), (x0, y1, z0), (x1, y1, z0)],
                [(x1 * s, y0 * s), (x0 * s, y0 * s), (x0 * s, y1 * s), (x1 * s, y1 * s)])


def decal(mb, normal, bl, br, tr, tl):
    """แผ่นภาพหนึ่งแผ่น (ภาพทั้งภาพพอดีแผ่น) จุดเรียง ล่างซ้าย ล่างขวา บนขวา บนซ้าย"""
    mb.quad(normal, [bl, br, tr, tl], [(0, 1), (1, 1), (1, 0), (0, 0)])


# ═════ [หมวด 6] รูปทรงย่อยที่ใช้ซ้ำ: กล่อง แผ่นภาพ ทรงกระบอก ทรงกลม ลูกบิด ═════
def cylinder(mb, x, y, z, r0, r1, h, slices=24, caps="both"):
    """ทรงกระบอกตั้ง (แกน +y) ฐานอยู่ที่ (x, y, z)"""
    def op(q):
        glPushMatrix()
        glTranslatef(x, y, z)
        glRotatef(-90.0, 1.0, 0.0, 0.0)          # แกน z ของ GLU -> แกน y ของโลก
        gluCylinder(q, r0, r1, h, slices, 1)
        if caps in ("both", "bottom"):
            gluQuadricOrientation(q, GLU_INSIDE)
            gluDisk(q, 0.0, r0, slices, 1)
            gluQuadricOrientation(q, GLU_OUTSIDE)
        if caps in ("both", "top"):
            glTranslatef(0.0, 0.0, h)
            gluDisk(q, 0.0, r1, slices, 1)
        glPopMatrix()
    mb.ops.append(op)


def rod(mb, x, y, z, length, r, axis="z", slices=12):
    """แท่งกลมนอนตามแกน z หรือ x เริ่มที่ (x, y, z)"""
    def op(q):
        glPushMatrix()
        glTranslatef(x, y, z)
        if axis == "x":
            glRotatef(90.0, 0.0, 1.0, 0.0)
        gluCylinder(q, r, r, length, slices, 1)
        glPopMatrix()
    mb.ops.append(op)


def sphere(mb, x, y, z, r, slices=16, stacks=12):
    def op(q):
        glPushMatrix()
        glTranslatef(x, y, z)
        gluSphere(q, r, slices, stacks)
        glPopMatrix()
    mb.ops.append(op)


def rotated(mbs, mat, x, y, z, yaw, build_local, pitch=0.0):
    """สร้างชิ้นส่วนในพิกัดท้องถิ่น แล้วหมุนวางด้วย glTranslatef + glRotatef"""
    local = MeshBuilder()
    build_local(local)

    def op(q):
        glPushMatrix()
        glTranslatef(x, y, z)
        glRotatef(yaw, 0.0, 1.0, 0.0)
        if pitch:
            glRotatef(pitch, 1.0, 0.0, 0.0)
        local.emit(q)
        glPopMatrix()
    mbs[mat].ops.append(op)


class Place:
    """วางเฟอร์นิเจอร์: ออกแบบในพิกัดท้องถิ่น (x = กว้าง จาก -w/2..w/2, z = 0 ชิดผนัง -> หน้าเฟอร์นิเจอร์)
    แล้วหมุน 0/90/180/270 องศา (เมตริกซ์หมุนรอบแกน y) ไปวางที่ (ox, oz)"""

    def __init__(self, mbs, ox, oz, rot=0):
        self.mbs, self.ox, self.oz, self.rot = mbs, ox, oz, rot % 360

    def p(self, x, z):
        if self.rot == 0:
            return self.ox + x, self.oz + z
        if self.rot == 90:
            return self.ox + z, self.oz - x
        if self.rot == 180:
            return self.ox - x, self.oz - z
        return self.ox - z, self.oz + x

    def box(self, mat, x0, y0, z0, x1, y1, z1, s=1.0):
        ax, az = self.p(x0, z0)
        bx, bz = self.p(x1, z1)
        box(self.mbs[mat], min(ax, bx), y0, min(az, bz), max(ax, bx), y1, max(az, bz), s)

    def cyl(self, mat, x, y, z, r0, r1, h, slices=20, caps="both"):
        wx, wz = self.p(x, z)
        cylinder(self.mbs[mat], wx, y, wz, r0, r1, h, slices, caps)

    def sph(self, mat, x, y, z, r, slices=14, stacks=10):
        wx, wz = self.p(x, z)
        sphere(self.mbs[mat], wx, y, wz, r, slices, stacks)

    def aabb(self, x0, z0, x1, z1):
        ax, az = self.p(x0, z0)
        bx, bz = self.p(x1, z1)
        return (min(ax, bx), min(az, bz), max(ax, bx), max(az, bz))




def group(mbs, x, y, z, yaw, pitch, build):
    """สร้างชิ้นงานหลายวัสดุในพิกัดท้องถิ่น แล้ววางด้วย glTranslatef + glRotatef (ใช้ใน display list)"""
    local = defaultdict(MeshBuilder)
    build(local)
    for mat, lmb in local.items():
        def op(q, lmb=lmb):
            glPushMatrix()
            glTranslatef(x, y, z)
            glRotatef(yaw, 0.0, 1.0, 0.0)
            if pitch:
                glRotatef(pitch, 1.0, 0.0, 0.0)
            lmb.emit(q)
            glPopMatrix()
        mbs[mat].ops.append(op)


def knob(mb, x, y, z, r=0.013, depth=0.024, facing=1.0):
    """ปุ่มจับลิ้นชักไม้กลึง (หมุนโปรไฟล์รอบแกน z ที่ยื่นออกจากหน้าลิ้นชัก)"""
    prof = [(0.55, 0.0), (0.65, 0.25), (0.45, 0.45), (1.0, 0.75), (0.8, 0.95), (0.05, 1.0)]
    secs = [(z + facing * depth * t, x, y, r * k, r * k) for k, t in prof]
    loft(mb, secs, axis="z", slices=14)


# ================================================================ ผนังไทย
class Face:
    """ผิวผนังด้านหนึ่ง: plane 'z' (ผนังเหนือ/ใต้) หรือ 'x' (ผนังตะวันตก/ตะวันออก)  n = ทิศเข้าห้อง"""

    def __init__(self, plane, c, n):
        self.plane, self.c, self.n = plane, c, n

    def quad(self, mb, a0, a1, y0, y1, off=0.0, s=1.0):
        c = self.c + off * self.n
        uv = [(a0 * s, y0 * s), (a1 * s, y0 * s), (a1 * s, y1 * s), (a0 * s, y1 * s)]
        if self.plane == "z":
            mb.quad((0, 0, self.n), [(a0, y0, c), (a1, y0, c), (a1, y1, c), (a0, y1, c)], uv)
        else:
            mb.quad((self.n, 0, 0), [(c, y0, a0), (c, y0, a1), (c, y1, a1), (c, y1, a0)], uv)

    def block(self, mb, a0, a1, y0, y1, depth, b=0.004, back=0.0, s=2.0):
        """ชิ้นไม้ยื่นจากผนัง (ลบมุม) ระยะ back..depth จากผิวผนัง"""
        c0, c1 = sorted((self.c + back * self.n, self.c + depth * self.n))
        if self.plane == "z":
            bbox(mb, a0, y0, c0, a1, y1, c1, b, s)
        else:
            bbox(mb, c0, y0, a0, c1, y1, a1, b, s)





# ================================================================ ห้องพักพิมพ์ใจ ฉบับไฟนอล
import json
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
try:
    PROFILES = json.load(open(os.path.join(_HERE, "assets", "profiles.json")))
except Exception:                                   # ไม่มีไฟล์โปรไฟล์ -> ใช้รูปทรงสำรอง
    PROFILES = {}

WS = 1.0          # texture ไม้: ภาพ 1 แผ่น = 1 ม.
FS = 1.0 / 0.30   # texture ผ้า: ภาพ 1 แผ่น = 0.30 ม.


def wall_face(mbs, face, a0, a1, gaps=()):
    """ผนังปูนทาสี + บัวพื้นไม้สูง 10 ซม. + บัวเพดาน; gaps = [(g0, g1, ล่าง, บน)]"""
    cuts = sorted(gaps)
    cur = a0
    solid = []
    for g0, g1, gb, gt in cuts:
        if g0 > cur:
            solid.append((cur, g0))
        face.quad(mbs["wall"], g0, g1, gt, RH, s=0.4)
        if gb > 0:
            face.quad(mbs["wall"], g0, g1, 0.0, gb, s=0.4)
            face.block(mbs["wood_dark"], g0, g1, 0.0, 0.10, 0.015, b=0.003, s=WS)
        cur = g1
    if cur < a1:
        solid.append((cur, a1))
    for s0, s1 in solid:
        face.quad(mbs["wall"], s0, s1, 0.0, RH, s=0.4)
        face.block(mbs["wood_dark"], s0, s1, 0.0, 0.10, 0.015, b=0.003, s=WS)
    face.block(mbs["ceiling"], a0, a1, RH - 0.06, RH, 0.04, b=0.01, s=1.0)


def lathe_profile(mb, key, x, y, z, height, slices=32, fallback=None, ymin=None, ymax=None, cap_bot=True):
    """หมุนโปรไฟล์ที่ดึงจากภาพถ่ายของจริง (assets/profiles.json) ปรับสเกลให้สูงตามจริง"""
    prof = PROFILES.get(key) or fallback
    if not prof:
        return
    H = max(p[1] for p in prof)
    k = height / H
    pts = [(r * k, yy * k) for r, yy in prof]
    if ymin is not None or ymax is not None:
        lo = ymin if ymin is not None else -1
        hi = ymax if ymax is not None else 99
        pts = [p for p in pts if lo <= p[1] <= hi]
        if pts:
            base = pts[0][1]
            pts = [(r, yy - base) for r, yy in pts]
    if len(pts) < 2:
        return
    step = max(1, len(pts) // 60)
    pts = pts[::step] + ([pts[-1]] if (len(pts) - 1) % step else [])
    lathe(mb, x, y, z, pts + [(0.0, pts[-1][1])], slices=slices, s=3.0, cap_bot=cap_bot)


def vase_hollow(mb, key, x, y, z, height, thick=0.006, depth=0.25, slices=36):
    """แจกันกลวง: โปรไฟล์จากภาพจริงด้านนอก -> ขอบปาก -> ผนังด้านใน (ห่างเข้าไป thick) ลงลึก depth
    หมุนรอบแกนครั้งเดียว (lathe) normal ด้านในหันเข้าแกนเองเพราะโปรไฟล์ไล่ลง"""
    prof = PROFILES.get(key)
    if not prof:
        return
    H = max(p[1] for p in prof)
    k = height / H
    pts = [(r * k, yy * k) for r, yy in prof]
    step = max(1, len(pts) // 50)
    pts = pts[::step] + ([pts[-1]] if (len(pts) - 1) % step else [])
    top = pts[-1][1]
    inner = [(max(r - thick, 0.004), yy) for r, yy in reversed(pts) if yy >= top - depth]
    floor_y = inner[-1][1]
    lathe(mb, x, y, z, pts + inner + [(0.0, floor_y)], slices=slices, s=3.0, cap_bot=True)


def flower_head(mbs, c, d, size, petal="petal", heart="flower_heart"):
    """ดอกไม้หนึ่งดอก: กลีบรีโค้งเป็นถ้วย 2 ชั้นเรียงรอบแกนดอก d (แบบเบญจมาศ/เดซี่) + เกสรกลาง
    กลีบ: p(u, v) = c + r̂·(vL) + t̂·((u - 0.5)·w·sin(πv)) + d̂·(k·L·v²)"""
    n = norm(d)
    a = (0.0, 0.0, 1.0) if abs(n[2]) < 0.9 else (1.0, 0.0, 0.0)
    t1 = norm(cross(n, a))
    t2 = cross(n, t1)
    for ring_i, (count, L, w, curl, lift) in enumerate(((14, size, size * 0.32, 0.35, 0.0), (10, size * 0.7, size * 0.30, 0.7, 0.006))):
        for i in range(count):
            th = 2 * math.pi * (i + 0.5 * ring_i) / count
            rr = tuple(math.cos(th) * t1[k] + math.sin(th) * t2[k] for k in range(3))
            tt = tuple(-math.sin(th) * t1[k] + math.cos(th) * t2[k] for k in range(3))

            def f(u, v, rr=rr, tt=tt, L=L, w=w, curl=curl, lift=lift):
                along, side, up = v * L, (u - 0.5) * w * math.sin(math.pi * min(v * 1.1, 1.0)), curl * L * v * v + lift
                return tuple(c[k] + rr[k] * along + tt[k] * side + n[k] * up for k in range(3))
            patch(mbs[petal], f, 4, 5, out=lambda p: n, s=8.0)
    sphere(mbs[heart], c[0] + n[0] * 0.006, c[1] + n[1] * 0.006, c[2] + n[2] * 0.006, size * 0.22, 12, 8)


def rose_head(mbs, c, d, size):
    """ดอกกุหลาบ: กลีบเป็นแผ่นโค้งตามผิวกรวยรอบแกนดอก ซ้อนกัน 4 ชั้นจากตูมแน่นตรงกลางไปบานออกด้านนอก
    จุดบนกลีบ: p = c + n̂·y + (cos φ t̂1 + sin φ t̂2)·r(v)
    r(v) = r0 + เอียง·h·v + ม้วนปลาย·h·v³  (ชั้นนอกปลายกลีบม้วนออกแบบกุหลาบจริง)"""
    n = norm(d)
    a = (0.0, 0.0, 1.0) if abs(n[2]) < 0.9 else (1.0, 0.0, 0.0)
    t1 = norm(cross(n, a))
    t2 = cross(n, t1)
    k = size / 0.04
    # ชั้นนอกเริ่มต่ำกว่าแกนและกางกว้าง ชั้นในสูงและพันแน่น -> ดอกเป็นทรงถ้วยโดม ไม่ใช่แผ่นซ้อน
    rings = ((3, 200.0, 0.003, 0.028, 0.05, 0.00, 0.010),   # (จำนวนกลีบ, ความกว้างกลีบ (องศา), r0, ความสูง, เอียง, ม้วนปลาย, ยกจากฐาน)
             (4, 160.0, 0.007, 0.030, 0.15, 0.05, 0.004),
             (5, 130.0, 0.011, 0.030, 0.35, 0.20, -0.002),
             (5, 120.0, 0.014, 0.028, 0.50, 0.35, -0.008),
             (5, 115.0, 0.016, 0.025, 0.75, 0.45, -0.014))
    rng = random.Random(int(c[0] * 1000 + c[2] * 7919))       # สุ่มคงที่ต่อดอก: กลีบแต่ละกลีบไม่เหมือนกันเป๊ะ
    for ri, (count, span, r0, h, lean, curl, base) in enumerate(rings):
        for i in range(count):
            phi0 = math.radians(i * 360.0 / count + ri * 41.0 + rng.uniform(-12, 12))
            sp = math.radians(span * rng.uniform(0.9, 1.1))
            hs = rng.uniform(0.88, 1.12)

            def f(u, v, phi0=phi0, sp=sp, r0=r0 * k, h=h * k * hs, lean=lean, curl=curl * rng.uniform(0.8, 1.2), base=base * k, off=0.0):
                phi = phi0 + (u - 0.5) * sp
                top = h * (0.78 + 0.22 * math.sin(math.pi * u))           # ขอบบนกลีบกว้างมน
                y = base + v * top
                r = r0 + lean * h * v + curl * h * v ** 3
                r *= 1.0 - 0.05 * (1.0 - math.sin(math.pi * u))           # ขอบข้างกลีบโอบเข้าเล็กน้อย
                r += off
                rad = (math.cos(phi) * t1[0] + math.sin(phi) * t2[0], math.cos(phi) * t1[1] + math.sin(phi) * t2[1],
                       math.cos(phi) * t1[2] + math.sin(phi) * t2[2])
                return tuple(c[j] + n[j] * y + rad[j] * r for j in range(3))
            mat = "rose_petal_in" if ri < 2 else "rose_petal"
            # กลีบบางแผ่นเดียว ด้านในกลีบได้แสงถูกต้องเพราะ shader กลับทิศ normal เมื่อมองจากด้านหลัง (gl_FrontFacing)
            patch(mbs[mat], f, 10, 8, out=lambda p, c=c: tuple(p[j] - c[j] for j in range(3)), s=6.0)
    # แกนดอก: ทรงตูมทึบอยู่ใต้กลีบทุกชั้น มองผ่านช่องระหว่างกลีบจะเห็นเนื้อดอก ไม่เห็นทะลุ
    core = [(0.004, -0.018), (0.012, -0.012), (0.015, -0.002), (0.013, 0.010), (0.010, 0.019), (0.006, 0.026), (0.002, 0.029), (0.0, 0.030)]
    P, UV = [], []
    for i in range(20):
        th = 2 * math.pi * i / 20
        rad = tuple(math.cos(th) * t1[j] + math.sin(th) * t2[j] for j in range(3))
        P.append([tuple(c[j] + n[j] * yy * k + rad[j] * rr * k for j in range(3)) for rr, yy in core])
        UV.append([(i / 20.0, yy * 20) for rr, yy in core])
    surface(mbs["rose_petal_in"], P, UV, closed_u=True,
            out=lambda i, j: tuple(P[i][j][q] - (c[q] + n[q] * core[j][1] * k) for q in range(3)))
    # กลีบเลี้ยงสีเขียว 5 กลีบ ชี้ลงใต้ดอก
    for i in range(5):
        th = 2 * math.pi * i / 5
        rr = tuple(math.cos(th) * t1[j] + math.sin(th) * t2[j] for j in range(3))
        tt = tuple(-math.sin(th) * t1[j] + math.cos(th) * t2[j] for j in range(3))

        def sep(u, v, rr=rr, tt=tt):
            L, W = 0.022 * k, 0.007 * k
            return tuple(c[j] + rr[j] * (0.006 * k + v * L * 0.8) + tt[j] * (u - 0.5) * W * (1 - v) - n[j] * (v * L * 0.5) for j in range(3))
        patch(mbs["leaf"], sep, 2, 3, out=lambda p, c=c: tuple(p[j] - c[j] for j in range(3)), s=10.0)
    sphere(mbs["leaf"], c[0] - n[0] * 0.004, c[1] - n[1] * 0.004, c[2] - n[2] * 0.004, 0.007 * k, 10, 8)   # กระเปาะใต้ดอก


def bouquet(mbs, x, y_rim, z):
    """ช่อกุหลาบ 6 ดอก: ก้านโค้ง (ท่อหลายท่อน) ออกจากปากแจกัน ใบไม้ 2 ใบต่อก้าน"""
    for i in range(6):
        a = i * 2 * math.pi / 6 + 0.3
        spread = 0.06 + 0.03 * (i % 2)
        hgt = 0.17 + 0.04 * ((i * 7) % 3) / 2.0
        p0 = (x + 0.012 * math.cos(a), y_rim - 0.12, z + 0.012 * math.sin(a))
        p1 = (x + 0.02 * math.cos(a), y_rim, z + 0.02 * math.sin(a))
        p2 = (x + spread * 0.6 * math.cos(a), y_rim + hgt * 0.6, z + spread * 0.6 * math.sin(a))
        p3 = (x + spread * math.cos(a), y_rim + hgt, z + spread * math.sin(a))
        polyline_tube(mbs["stem"], [p0, p1, p2, p3], 0.0028, 6)
        d = (0.35 * math.cos(a), 1.0, 0.35 * math.sin(a))                  # ดอกตั้งขึ้น เอียงออกเล็กน้อย
        rose_head(mbs, p3, d, 0.032 + 0.004 * (i % 3))
        # ใบไม้: ผิวรีโค้ง ปลายแหลม
        for side in (-1, 1):
            base = tuple(p1[k] + (p2[k] - p1[k]) * (0.35 if side < 0 else 0.6) for k in range(3))
            out_dir = (math.cos(a + side * 0.9), 0.35, math.sin(a + side * 0.9))
            nd = norm(cross(out_dir, (0.0, 1.0, 0.0)))

            def leaf(u, v, base=base, out_dir=out_dir, nd=nd):
                L, W = 0.07, 0.022
                along = v * L
                width = (u - 0.5) * W * math.sin(math.pi * v)
                droop = -0.02 * v * v
                return (base[0] + out_dir[0] * along + nd[0] * width, base[1] + out_dir[1] * along + droop, base[2] + out_dir[2] * along + nd[2] * width)
            patch(mbs["leaf"], leaf, 3, 6, out=lambda p: (0.0, 1.0, 0.0), s=10.0)


# ---------------------------------------------------------------- โครงห้อง
# ═════ [หมวด 6] ผนัง พื้น เพดาน ═════
def room_shell(mbs):
    x0, x1, y0, y1 = WINDOW
    d0, d1 = MAIN_DOOR
    wall_face(mbs, Face("z", 0.0, 1), 0.0, RW, gaps=[(x0, x1, y0, y1)])
    wall_face(mbs, Face("z", RD, -1), 0.0, RW, gaps=[(d0, d1, 0.0, 2.10)])
    wall_face(mbs, Face("x", 0.0, 1), 0.0, RD)
    wall_face(mbs, Face("x", RW, -1), 0.0, RD)
    k = 1.0 / 1.2
    mbs["ceiling"].quad((0, -1, 0), [(0, RH, 0), (RW, RH, 0), (RW, RH, RD), (0, RH, RD)],
                        [(0, 0), (RW * k, 0), (RW * k, RD * k), (0, RD * k)])
    # ช่องหน้าต่าง (ผนังหนา 15 ซม.) ขอบปูนรอบช่อง
    W = mbs["wall"]
    W.quad((1, 0, 0), [(x0, y0, 0), (x0, y0, -0.15), (x0, y1, -0.15), (x0, y1, 0)], [(0, 0), (0.06, 0), (0.06, 0.5), (0, 0.5)])
    W.quad((-1, 0, 0), [(x1, y0, -0.15), (x1, y0, 0), (x1, y1, 0), (x1, y1, -0.15)], [(0, 0), (0.06, 0), (0.06, 0.5), (0, 0.5)])
    W.quad((0, -1, 0), [(x0, y1, 0), (x1, y1, 0), (x1, y1, -0.15), (x0, y1, -0.15)], [(0, 0), (0.5, 0), (0.5, 0.06), (0, 0.06)])
    # ช่องประตู
    for xx, n in ((d0, 1), (d1, -1)):
        W.quad((n, 0, 0), [(xx, 0, RD), (xx, 0, RD + 0.15), (xx, 2.10, RD + 0.15), (xx, 2.10, RD)], [(0, 0), (0.06, 0), (0.06, 0.8), (0, 0.8)])
    # โคมเพดานทรงโดมแก้วฝ้า
    cx, cy, cz = FAN_LIGHT
    lathe(mbs["brass"], cx, RH - 0.04, cz, [(0.11, 0.0), (0.12, 0.02), (0.11, 0.04)], slices=32)
    lathe(mbs["dome"], cx, RH - 0.17, cz, [(0.0, 0.0), (0.07, 0.01), (0.14, 0.05), (0.17, 0.10), (0.17, 0.13)], slices=40)


def floor_model(mbs):
    k = 1.0 / 2.4                         # ภาพกระเบื้อง 1 แผ่น = 2.4 ม. (8 x 8 แผ่น ขนาด 30 ซม.)
    mbs["floor"].quad((0, 1, 0), [(0, 0, 0), (0, 0, RD), (RW, 0, RD), (RW, 0, 0)],
                      [(0, 0), (0, RD * k), (RW * k, RD * k), (RW * k, 0)])


# ---------------------------------------------------------------- หน้าต่าง + วิวนอกบ้าน
# ═════ [หมวด 6] หน้าต่าง เหล็กดัด วิวกลางคืน ราวม่าน ═════
def window(mbs):
    x0, x1, y0, y1 = WINDOW
    D = mbs["wood_dark"]
    bbox(D, x0 - 0.08, y0 - 0.05, -0.16, x1 + 0.08, y0, 0.07, 0.006, WS)                  # ธรณี
    bbox(D, x0, y0, -0.06, x0 + 0.05, y1, 0.0, 0.004, WS)
    bbox(D, x1 - 0.05, y0, -0.06, x1, y1, 0.0, 0.004, WS)
    bbox(D, x0, y1 - 0.05, -0.06, x1, y1, 0.0, 0.004, WS)
    bbox(D, x0 - 0.07, y1, 0.0, x1 + 0.07, y1 + 0.07, 0.02, 0.004, WS)                    # คิ้วบน
    gz = -0.12
    I = mbs["iron"]
    for i in range(1, 6):
        tube(I, (x0 + 0.2 * i, y0, gz), (x0 + 0.2 * i, y1, gz), 0.006, 6)
    for yb in (y0 + 0.35, y0 + 0.95):
        bbox(I, x0, yb - 0.012, gz - 0.004, x1, yb + 0.012, gz + 0.004, 0.002)
    # วิวกลางคืน 4 ชั้น (ไกลออกไปทางเหนือ) ภาพเรืองแสงเอง ไม่รับแสงในห้อง
    cx = (x0 + x1) / 2
    for mat, dz, w, ybot, ytop in (("sky", -30.0, 60.0, -6.0, 22.0), ("far", -22.0, 40.0, -2.0, 6.0),
                                   ("tree", -8.0, 14.0, -1.2, 6.5), ("bush", -2.2, 5.0, -0.4, 1.4)):
        decal(mbs[mat], (0, 0, 1), (cx - w / 2, ybot, dz), (cx + w / 2, ybot, dz), (cx + w / 2, ytop, dz), (cx - w / 2, ytop, dz))
    mbs["ground"].quad((0, 1, 0), [(cx - 20, -0.6, -30), (cx - 20, -0.6, -0.15), (cx + 20, -0.6, -0.15), (cx + 20, -0.6, -30)],
                       [(0, 0), (0, 1), (1, 1), (1, 0)])
    # ราวม่าน + ม่านผ้าเขียวมัดรวบสองข้าง
    tube(mbs["brass"], (x0 - 0.56, y1 + 0.20, 0.08), (x1 + 0.56, y1 + 0.20, 0.08), 0.012, 12, cap=True)
    for xc in (x0 - 0.56, x1 + 0.56):
        sphere(mbs["brass"], xc, y1 + 0.20, 0.08, 0.025)


CURTAIN_TOP = WINDOW[3] + 0.17


# ═════ [หมวด 6] ม่านผ้า (ผลรวมคลื่นไซน์) ═════
def curtain_panels(mbs):
    """ม่านสองผืน (วาดใน scene.py เพื่อให้ปลิวตามลมเมื่อเปิดหน้าต่าง)"""
    x0, x1, y0, y1 = WINDOW
    # ม่านเปิดรูดไปสองข้าง ห้อยลงตามแรงโน้มถ่วง จีบผ้าไม่เท่ากันแบบผ้าจริง (ผลรวมคลื่นไซน์ 3 ความถี่)
    ytop, ybot = CURTAIN_TOP, 0.80
    for side in (-1, 1):
        edge = x0 if side < 0 else x1
        a, b = (edge - 0.50, edge - 0.06) if side < 0 else (edge + 0.06, edge + 0.50)
        ph = 0.7 if side < 0 else 2.3

        def curtain(u, v, a=a, b=b, side=side, ph=ph):
            # v = 0 บนราว, v = 1 ชายผ้า  ผ้ากว้างขึ้นเล็กน้อยที่ชาย (บานออกตามน้ำหนักผ้า)
            th = 2.0 * math.pi * (6.5 * u + 0.18 * math.sin(3.1 * u + ph)) + ph
            amp = 0.022 + 0.022 * v
            z = 0.095 + amp * math.sin(th) + 0.006 * math.sin(2.3 * th + 1.0) + 0.004 * v
            flare = 1.0 + 0.10 * v * v
            mid = (a + b) / 2
            x = mid + (u - 0.5) * (b - a) * flare - side * 0.015 * v * v
            y = ytop - v * (ytop - ybot) + (0.008 * math.sin(th * 0.5 + 0.4) if v > 0.97 else 0.0)
            return (x, y, z)
        patch(mbs["fabric_green"], curtain, 72, 30, out=lambda p: (0.0, 0.0, 1.0), s=FS)
        # ห่วงตะขอเล็ก ๆ ที่หัวม่าน ซ่อนอยู่หลังราว (มองไม่เห็นเป็นวง)
        for k in range(8):
            xk = a + (k + 0.5) * (b - a) / 8
            tube(mbs["brass"], (xk, ytop - 0.005, 0.085), (xk, y1 + 0.20, 0.08), 0.003, 5)


# ---------------------------------------------------------------- ตู้เสื้อผ้า 3 บาน (บานอยู่ใน scene.py)
WARDROBE = (0.0, 0.60, 0.15, 1.50, 2.00)


# ═════ [หมวด 6] ตู้เสื้อผ้า โต๊ะเครื่องแป้ง กระจก ═════
def wardrobe(mbs):
    x0, x1, z0, z1, h = WARDROBE
    T, D = mbs["wood"], mbs["wood_dark"]
    bbox(T, x0 + 0.02, 0.08, z0, x1 - 0.02, h - 0.05, z0 + 0.02, 0.004, WS)
    bbox(T, x0 + 0.02, 0.08, z1 - 0.02, x1 - 0.02, h - 0.05, z1, 0.004, WS)
    bbox(T, x0, 0.08, z0, x0 + 0.02, h - 0.05, z1, 0.002, WS)
    bbox(T, x0 + 0.02, 0.08, z0, x1 - 0.03, 0.10, z1, 0.002, WS)
    bbox(D, x0, 0.0, z0 + 0.02, x1 - 0.04, 0.08, z1 - 0.02, 0.004, WS)
    bbox(T, x0, h - 0.05, z0 - 0.02, x1 + 0.02, h, z1 + 0.02, 0.008, WS)
    bbox(D, x0, h, z0 - 0.01, x1 + 0.01, h + 0.05, z1 + 0.01, 0.01, WS)
    bbox(T, x0 + 0.02, 1.55, z0 + 0.02, x1 - 0.04, 1.57, z1 - 0.02, 0.003, WS)
    tube(mbs["aluminium"], (0.32, 1.45, z0 + 0.03), (0.32, 1.45, z1 - 0.03), 0.012, 10)
    for k in range(4):                         # ไม้แขวนว่าง (เสื้อผ้าเก็บใส่กระเป๋าแล้ว)
        zc = z0 + 0.25 + k * 0.23
        polyline_tube(mbs["metal_dark"], [(0.12, 1.33, zc), (0.32, 1.40, zc), (0.52, 1.33, zc), (0.12, 1.33, zc)], 0.0025, 5)
        polyline_tube(mbs["metal_dark"], [(0.32, 1.40, zc), (0.32, 1.45, zc)], 0.0025, 5)
    bbox(mbs["fabric_green"], 0.08, 0.10, z0 + 0.1, 0.5, 0.18, z0 + 0.5, 0.02, FS)    # ผ้าพับที่เหลือ
    for zc, mat, low in ((z0 + 0.84, "blouse", 0.78), (z0 + 1.12, "fabric_green", 0.70)):           # เสื้อที่ยังแขวนอยู่ 2 ตัว
        polyline_tube(mbs["metal_dark"], [(0.12, 1.33, zc), (0.32, 1.40, zc), (0.52, 1.33, zc), (0.12, 1.33, zc)], 0.0025, 5)
        polyline_tube(mbs["metal_dark"], [(0.32, 1.40, zc), (0.32, 1.45, zc)], 0.0025, 5)
        superquadric(mbs[mat], (0.32, (1.34 + low) / 2, zc), (1, 0, 0), (0, 1, 0), (0, 0, 1), (0.22, (1.34 - low) / 2, 0.018), 0.35, 0.6, 20, 10, FS)
    for zz in (z0 + 0.35, z0 + 0.75):                                                              # กล่องบนชั้นบน
        bbox(mbs["album"], 0.08, 1.57, zz, 0.48, 1.75, zz + 0.30, 0.004)
    return [(x0, z0 - 0.02, x1 + 0.03, z1 + 0.02)]


# ---------------------------------------------------------------- โต๊ะเครื่องแป้ง + กระจกวงรี + เก้าอี้ล้ม + ตะปูนาฬิกา
VANITY = (1.0, 2.0, 0.0, 0.45, 0.75)
VANITY_DRAWERS = [(1.06, 1.48), (1.52, 1.94)]        # ลิ้นชักขวา (ช่องที่ 2) มีกล้องดิจิทัล


def vanity(mbs):
    x0, x1, z0, z1, h = VANITY
    T, D = mbs["wood"], mbs["wood_dark"]
    bbox(T, x0 - 0.01, h - 0.03, z0, x1 + 0.01, h, z1 + 0.01, 0.006, WS)
    for lx in (x0 + 0.03, x1 - 0.03):
        for lz in (z0 + 0.04, z1 - 0.04):
            lathe(D, lx, 0.0, lz, [(0.014, 0.0), (0.018, 0.03), (0.014, 0.08), (0.022, 0.50), (0.025, 0.56), (0.025, h - 0.03)], slices=12)
    bbox(T, x0 + 0.02, 0.55, z0 + 0.02, x0 + 0.04, h - 0.03, z1 - 0.02, 0.002, WS)
    bbox(T, x1 - 0.04, 0.55, z0 + 0.02, x1 - 0.02, h - 0.03, z1 - 0.02, 0.002, WS)
    bbox(T, x0 + 0.02, 0.55, z0 + 0.02, x1 - 0.02, h - 0.03, z0 + 0.04, 0.002, WS)
    bbox(T, x0 + 0.02, 0.545, z0 + 0.04, x1 - 0.02, 0.555, z1 - 0.02, 0.002, WS)
    bbox(T, 1.48, 0.555, z1 - 0.03, 1.52, h - 0.03, z1 - 0.005, 0.002, WS)
    bbox(mbs["dark"], x0 + 0.04, 0.555, z1 - 0.04, x1 - 0.04, h - 0.03, z1 - 0.03)
    xa, xb = VANITY_DRAWERS[0]
    bbox(T, xa, 0.56, z1 - 0.025, xb, h - 0.035, z1, 0.005, WS)           # ลิ้นชักซ้าย (ปิดตาย)
    knob(mbs["brass"], (xa + xb) / 2, 0.64, z1)
    # กระจกวงรีบนเสาสองข้าง
    # เสาสองข้างตั้งบนฐานไม้ กระจกยึดกับเสาด้วยหมุดทองเหลือง (ปรับมุมก้มเงยได้แบบของจริง)
    bbox(D, 1.17, h, 0.045, 1.83, h + 0.035, 0.105, 0.008, WS)
    for px in (1.205, 1.795):
        bbox(D, px - 0.013, h + 0.035, 0.06, px + 0.013, 1.30, 0.09, 0.004, WS)
        sphere(mbs["wood_dark"], px, 1.30, 0.075, 0.016)
        tube(mbs["brass"], (px, 1.18, 0.075), (1.5 + (0.262 if px > 1.5 else -0.262), 1.18, 0.075), 0.006, 8)
        sphere(mbs["brass"], px + (-0.016 if px < 1.5 else 0.016), 1.18, 0.075, 0.012)
    loft(D, [(0.055, 1.5, 1.18, 0.27, 0.36), (0.07, 1.5, 1.18, 0.27, 0.36), (0.095, 1.5, 1.18, 0.27, 0.36)],
         axis="z", slices=48, cap_ends=True)
    loft(mbs["mirror_glass"], [(0.096, 1.5, 1.18, 0.235, 0.32), (0.097, 1.5, 1.18, 0.235, 0.32)],
         axis="z", slices=48, cap_ends=True)
    # ของบนโต๊ะ: ขวดน้ำหอม (จากโปรไฟล์แจกันย่อส่วน) ตลับแป้ง หวี
    lathe_profile(mbs["glass"], "vase", 1.86, h, 0.30, 0.13, slices=20)
    lathe(mbs["gold"], 1.15, h, 0.32, [(0.04, 0.0), (0.042, 0.008), (0.042, 0.018), (0.036, 0.022), (0.0, 0.023)], slices=24, cap_bot=True)
    bbox(mbs["dark"], 1.30, h, 0.30, 1.45, h + 0.006, 0.33, 0.002)
    # ตะปูแขวนนาฬิกา + รอยสีผนังเป็นวงจาง (นาฬิกาเคยแขวนตรงนี้)
    tube(mbs["metal_dark"], (1.5, 2.18, 0.0), (1.5, 2.185, 0.03), 0.003, 6)
    # นาฬิกาที่ตกพื้น (หน้าปัดหงายขึ้น เอียงเล็กน้อย)
    def clock(L):
        loft(L["wood_dark"], [(-0.02, 0.0, 0.0, 0.15, 0.15), (0.015, 0.0, 0.0, 0.15, 0.15)], axis="z", slices=40, cap_ends=True)
        decal(L["clock635"], (0, 0, 1), (-0.14, -0.14, 0.016), (0.14, -0.14, 0.016), (0.14, 0.14, 0.016), (-0.14, 0.14, 0.016))
    group(mbs, 1.88, 0.025, 0.62, 12.0, -86.0, clock)
    # เก้าอี้กลมล้มตะแคง
    def stool(L):
        lathe(L["fabric_green"], 0.0, 0.40, 0.0, [(0.0, 0.0), (0.17, 0.0), (0.18, 0.03), (0.16, 0.07), (0.0, 0.08)], slices=28)
        for i in range(4):
            a = math.pi * 0.25 + i * math.pi * 0.5
            tube(L["wood_dark"], (0.12 * math.cos(a), 0.40, 0.12 * math.sin(a)), (0.16 * math.cos(a), 0.0, 0.16 * math.sin(a)), 0.014, 8, cap=True)
        ring(L["wood_dark"], (0.0, 0.15, 0.0), (0.0, 1.0, 0.0), 0.145, 0.008, seg=24, sides=6)
    group(mbs, 1.72, 0.18, 0.95, -28.0, 90.0, stool)
    return [(x0 - 0.01, z0, x1 + 0.01, z1 + 0.02), (1.50, 0.75, 1.95, 1.15)]


# ---------------------------------------------------------------- ตู้ทีวี + ทีวีจอแก้ว + กรอบรูปครอบครัว + หิ้งพระ
TVSTAND = (3.9, 5.1, 0.0, 0.45, 0.55)


# ═════ [หมวด 6] ตู้ทีวี ทีวีจอแก้ว หิ้งพระ พัดลม ถังขยะ ═════
def tv_corner(mbs):
    x0, x1, z0, z1, h = TVSTAND
    T, D = mbs["wood"], mbs["wood_dark"]
    bbox(T, x0, h - 0.03, z0, x1, h, z1, 0.006, WS)
    bbox(T, x0, 0.06, z0, x0 + 0.02, h - 0.03, z1, 0.003, WS)
    bbox(T, x1 - 0.02, 0.06, z0, x1, h - 0.03, z1, 0.003, WS)
    bbox(T, x0 + 0.02, 0.06, z0, x1 - 0.02, 0.08, z1, 0.003, WS)
    bbox(T, x0 + 0.02, 0.06, z0, x1 - 0.02, h - 0.03, z0 + 0.015, 0.002, WS)
    bbox(D, x0 + 0.02, 0.0, z0 + 0.03, x1 - 0.02, 0.06, z1 - 0.03, 0.003, WS)
    bbox(T, 4.49, 0.08, z0 + 0.02, 4.51, h - 0.03, z1 - 0.01, 0.002, WS)
    # ภายในตู้: ชั้นวางกลางสูง 29 ซม. ทั้งสองช่อง แผ่นหลังสีเข้ม ของใช้วางบนชั้นและใต้ชั้น
    for xa, xb in ((x0 + 0.02, 4.49), (4.51, x1 - 0.02)):
        bbox(T, xa, 0.285, z0 + 0.015, xb, 0.303, z1 - 0.03, 0.002, WS)
        bbox(D, xa, 0.08, z0 + 0.015, xb, h - 0.03, z0 + 0.018, 0.0005, WS)                   # แผ่นหลังด้านใน
    for i in range(7):                                                                             # แผ่นวีซีดีในกล่องตั้งเรียง
        bbox(mbs["vcd_case_%d" % (i % 3)], 4.04 + i * 0.012, 0.303, 0.14, 4.050 + i * 0.012, 0.43, 0.27, 0.001)
    bbox(mbs["album"], 4.60, 0.303, 0.10, 4.90, 0.345, 0.34, 0.004)                              # อัลบั้มภาพ
    bbox(mbs["album"], 4.62, 0.345, 0.12, 4.88, 0.38, 0.32, 0.004)
    lathe(mbs["ceramic"], 4.98, 0.303, 0.30, [(0.04, 0.0), (0.045, 0.02), (0.05, 0.07), (0.0, 0.071)], slices=16, cap_bot=True)  # โถเซรามิก
    bbox(mbs["black_plastic"], 4.05, 0.10, 0.10, 4.45, 0.16, 0.38, 0.006)               # เครื่องเล่น VCD
    for i in range(4):
        bbox(mbs["fabric_green" if i % 2 else "paper"], 4.62 + i * 0.012, 0.08, 0.12, 4.632 + i * 0.012, 0.22, 0.30, 0.001)
    # ทีวีจอแก้ว 21 นิ้ว: กล่องหน้าลบมุมมน + ท้ายเรียวแบบหลอดภาพ
    tx0, tx1, ty0, ty1 = 4.24, 4.76, h, h + 0.45
    bbox(mbs["black_plastic"], tx0, ty0, 0.30, tx1, ty1, 0.44, 0.03)
    # ท้ายหลอดภาพเรียวลงต่อเนื่อง (loft หน้าตัดวงรีที่เล็กลงตามแกน z)
    loft(mbs["black_plastic"], [(0.31, 4.50, ty0 + 0.225, 0.245, 0.205), (0.24, 4.50, ty0 + 0.22, 0.225, 0.19),
                                (0.15, 4.50, ty0 + 0.21, 0.17, 0.145), (0.07, 4.50, ty0 + 0.20, 0.11, 0.095)],
         axis="z", slices=32, cap_ends=True)
    bbox(mbs["dark"], 4.27, ty0 + 0.05, 0.436, 4.66, ty0 + 0.41, 0.441, 0.004)                     # ขอบจอ
    decal(mbs["tv_glass"], (0, 0, 1), (4.285, ty0 + 0.065, 0.4415), (4.645, ty0 + 0.065, 0.4415),
          (4.645, ty0 + 0.395, 0.4415), (4.285, ty0 + 0.395, 0.4415))
    for k in range(3):
        sphere(mbs["metal_dark"], 4.70, ty0 + 0.34 - k * 0.06, 0.442, 0.012, 10, 8)
    # เสาอากาศหนวดกุ้ง: ฐานโดมวางบนหลังทีวีจริง แล้วก้านเสียบออกจากฐาน
    lathe(mbs["black_plastic"], 4.56, ty1, 0.37, [(0.035, 0.0), (0.033, 0.012), (0.022, 0.026), (0.0, 0.03)], slices=20)
    tube(mbs["aluminium"], (4.565, ty1 + 0.022, 0.37), (4.68, ty1 + 0.36, 0.33), 0.003, 6)
    tube(mbs["aluminium"], (4.555, ty1 + 0.022, 0.37), (4.43, ty1 + 0.33, 0.35), 0.003, 6)
    for tip in ((4.68, ty1 + 0.36, 0.33), (4.43, ty1 + 0.33, 0.35)):
        sphere(mbs["aluminium"], tip[0], tip[1], tip[2], 0.005, 8, 6)
    # กรอบรูปครอบครัว (หลักฐาน 6) เอียงพิงขาตั้ง
    def frame(L):
        bbox(L["gold"], -0.09, 0.0, -0.012, 0.09, 0.24, 0.0, 0.004, 6.0)
        decal(L["family_photo"], (0, 0, 1), (-0.075, 0.02, 0.0005), (0.075, 0.02, 0.0005), (0.075, 0.22, 0.0005), (-0.075, 0.22, 0.0005))
        bbox(L["gold"], -0.01, 0.0, -0.08, 0.01, 0.12, -0.07, 0.003, 6.0)
    group(mbs, 4.95, h, 0.20, -10.0, -10.0, frame)
    # หิ้งพระสูง 2.00 ม.
    bbox(D, 4.20, 2.00, 0.0, 4.80, 2.04, 0.25, 0.006, WS)
    bbox(D, 4.20, 1.96, 0.22, 4.80, 2.00, 0.25, 0.004, WS)
    for bx in (4.26, 4.74):
        tube(D, (bx, 1.84, 0.01), (bx, 1.99, 0.18), 0.012, 8)
    buddha(mbs, 4.50, 2.04, 0.11)
    for cx in (4.28, 4.72):
        lathe(mbs["brass"], cx, 2.04, 0.12, [(0.03, 0.0), (0.012, 0.01), (0.008, 0.05), (0.022, 0.055), (0.016, 0.06)], slices=14, cap_bot=True)
        lathe(mbs["candle"], cx, 2.10, 0.12, [(0.011, 0.0), (0.011, 0.10), (0.006, 0.108), (0.0, 0.11)], slices=12, cap_bot=True)
    lathe(mbs["ceramic"], 4.50, 2.04, 0.215, [(0.025, 0.0), (0.035, 0.035), (0.034, 0.045), (0.0, 0.045)], slices=16, cap_bot=True)
    return [(x0, z0, x1, z1 + 0.01)]


def buddha(mbs, x, y, z):
    """พระพุทธรูปปางมารวิชัยสูง 0.28 ม. จากภาพถ่ายด้านหน้า: ความกว้างแต่ละระดับมาจากภาพ ความลึกตามสัดส่วนองค์จริง"""
    prof = PROFILES.get("buddha_front")
    if not prof:
        lathe(mbs["bronze"], x, y, z, [(0.06, 0.0), (0.06, 0.05), (0.05, 0.08), (0.03, 0.18), (0.02, 0.22), (0.0, 0.28)], 20)
        return
    H = max(p[1] for p in prof)
    k = 0.28 / H
    secs = []
    for r, yy in prof[::2]:
        h = yy * k
        t = h / 0.28
        depth = 0.62 if t < 0.32 else (0.75 if t < 0.48 else (0.55 if t < 0.78 else 0.95))
        secs.append((y + h, x, z, max(r * k, 0.002), max(r * k * depth, 0.002)))
    secs.append((secs[-1][0] + 0.002, x, z, 0.0005, 0.0005))
    loft(mbs["bronze"], secs, axis="y", slices=28, cap_ends=True)


# ---------------------------------------------------------------- พัดลมตั้งพื้นตามภาพจริง (ใบพัดอยู่ใน scene.py)
FAN = (5.40, 0.40, 1.02, -50.0)      # x, z, ความสูงแกนใบพัด, หันหน้า (องศา)


def standing_fan(mbs):
    x, z, h, yaw = FAN
    lathe(mbs["fan_blue"], x, 0.03, z, [(0.20, 0.0), (0.205, 0.02), (0.20, 0.045), (0.17, 0.055), (0.05, 0.06), (0.0, 0.062)],
          slices=40, cap_bot=True)
    for i in range(3):
        a = 2 * math.pi * i / 3
        lathe(mbs["metal_dark"], x + 0.16 * math.cos(a), 0.0, z + 0.16 * math.sin(a), [(0.015, 0.0), (0.015, 0.03), (0.0, 0.031)], 8)
    lathe(mbs["chrome"], x, 0.09, z, [(0.035, 0.0), (0.03, 0.04), (0.02, 0.05)], slices=20)
    lathe(mbs["fan_white"], x, 0.14, z, [(0.016, 0.0), (0.016, 0.45)], slices=16)
    lathe(mbs["chrome"], x, 0.59, z, [(0.02, 0.0), (0.021, 0.06), (0.013, 0.07), (0.013, h - 0.72)], slices=16)
    sphere(mbs["dark"], x + 0.03, 0.62, z, 0.012)

    def head(L):
        bbox(L["fan_white"], -0.045, -0.35, -0.04, 0.045, -0.08, 0.04, 0.012)          # กล่องปุ่มกด
        bbox(L["fan_blue"], -0.03, -0.30, 0.039, 0.03, -0.12, 0.043, 0.002)
        for k in range(4):
            sphere(L["chrome"], 0.0, -0.27 + k * 0.035, 0.046, 0.011, 10, 8)
        fan_head(L)
    group(mbs, x, h, z, yaw, 0.0, head)
    return [(x - 0.21, z - 0.21, x + 0.21, z + 0.21)]


def fan_head(L):
    """มอเตอร์ ตะแกรงลวดซี่ถี่ วงแหวนกลาง ป้ายกลาง (ใบพัดแยกไว้หมุนใน scene)"""
    W = L["fan_white"]
    loft(W, [(-0.20, 0.0, 0.0, 0.03, 0.03), (-0.18, 0.0, 0.0, 0.07, 0.07), (-0.10, 0.0, 0.0, 0.08, 0.08),
             (-0.05, 0.0, 0.0, 0.07, 0.07), (-0.03, 0.0, 0.0, 0.03, 0.03), (0.0, 0.0, 0.0, 0.012, 0.012)], axis="z", slices=24, cap_ends=True)
    G = L["chrome"]
    R = 0.215
    ring(G, (0.0, 0.0, 0.02), (0.0, 0.0, 1.0), R + 0.004, 0.006, seg=56, sides=6)
    for zc in (0.075, -0.035):
        ring(G, (0.0, 0.0, zc), (0.0, 0.0, 1.0), R, 0.0035, seg=56, sides=5)
    ring(G, (0.0, 0.0, 0.1), (0.0, 0.0, 1.0), 0.12, 0.004, seg=40, sides=5)
    for i in range(48):
        a = 2.0 * math.pi * i / 48.0
        c, s = math.cos(a), math.sin(a)
        polyline_tube(G, [(0.06 * c, 0.06 * s, 0.11), (0.14 * c, 0.14 * s, 0.10), (R * c, R * s, 0.075), (R * c, R * s, 0.02)], 0.0014, 4)
    for i in range(24):
        a = 2.0 * math.pi * i / 24.0
        c, s = math.cos(a), math.sin(a)
        polyline_tube(G, [(0.05 * c, 0.05 * s, -0.05), (R * c, R * s, -0.035), (R * c, R * s, 0.02)], 0.0016, 4)
    loft(G, [(0.105, 0.0, 0.0, 0.06, 0.06), (0.112, 0.0, 0.0, 0.058, 0.058), (0.116, 0.0, 0.0, 0.035, 0.035),
             (0.117, 0.0, 0.0, 0.002, 0.002)], axis="z", slices=28)
    loft(L["fan_blue"], [(0.117, 0.0, 0.0, 0.025, 0.025), (0.119, 0.0, 0.0, 0.002, 0.002)], axis="z", slices=20)


def fan_blades(mb):
    """ใบพัด 3 ใบ หนา 3 มม. (ผิวหน้า-หลังแยกกัน 3 มม. ไม่ทับกัน) ทรงใบกว้างปลายมนตามภาพจริง"""
    loft(mb, [(0.0, 0.0, 0.0, 0.04, 0.04), (0.05, 0.0, 0.0, 0.038, 0.038), (0.06, 0.0, 0.0, 0.02, 0.02),
              (0.062, 0.0, 0.0, 0.002, 0.002)], axis="z", slices=20)
    for k in range(3):
        ac = 2.0 * math.pi * k / 3.0
        for off, sg in ((0.0015, 1.0), (-0.0015, -1.0)):
            def blade(u, v, ac=ac, off=off):
                r = 0.036 + 0.16 * u
                width = 0.9 + 0.5 * u
                if u > 0.65:
                    width *= math.sqrt(max(0.0, 1.0 - ((u - 0.65) / 0.35) ** 2)) * 0.85 + 0.15
                th = ac + (v - 0.5) * width + 0.30 * u
                zz = 0.03 + 0.03 * (v - 0.5) * (1.0 - 0.5 * u) + off
                return (r * math.cos(th), r * math.sin(th), zz)
            patch(mb, blade, 12, 10, out=lambda p, sg=sg: (0.0, 0.0, sg), s=6.0)


# ---------------------------------------------------------------- ถังขยะ
BIN = (5.75, 0.30)


def waste_bin(mbs):
    x, z = BIN
    lathe(mbs["bin_grey"], x, 0.0, z, [(0.10, 0.0), (0.125, 0.30), (0.13, 0.312), (0.128, 0.32), (0.12, 0.316),
                                      (0.116, 0.30), (0.093, 0.012), (0.0, 0.012)], slices=32, cap_bot=True)
    sphere(mbs["paper"], x + 0.03, 0.08, z - 0.02, 0.05, 9, 7)
    sphere(mbs["paper"], x - 0.04, 0.12, z + 0.03, 0.04, 9, 7)
    return [(x - 0.14, z - 0.14, x + 0.14, z + 0.14)]


# ---------------------------------------------------------------- เตียง 5 ฟุต (หัวเตียงชิดผนังตะวันตก) + หมอนข้างหนึ่งใบ (อีกใบใน scene)
BED = (0.0, 2.05, 1.85, 3.45)
MATTRESS_TOP = 0.52


# ═════ [หมวด 6] เตียง ผ้าห่ม หมอน โต๊ะข้างเตียง โคมไฟ กระเป๋าเดินทาง ═════
def bed(mbs):
    x0, x1, z0, z1 = BED
    T, D = mbs["wood"], mbs["wood_dark"]
    # หัวเตียงโค้ง
    for zz in (z0, z1 - 0.07):
        bbox(D, x0, 0.0, zz, x0 + 0.07, 1.00, zz + 0.07, 0.008, WS)
        lathe(D, x0 + 0.035, 1.00, zz + 0.035, [(0.04, 0.0), (0.042, 0.015), (0.025, 0.03), (0.035, 0.055), (0.012, 0.08), (0.0, 0.085)], 16)
    arch = lambda zz: 0.88 + 0.12 * math.sin(math.pi * (zz - z0 - 0.07) / (z1 - z0 - 0.14))
    n = 28
    for i in range(n):
        za = z0 + 0.07 + (z1 - z0 - 0.14) * i / n
        zb = z0 + 0.07 + (z1 - z0 - 0.14) * (i + 1) / n
        ya, yb = arch(za), arch(zb)
        for xx, nx in ((x0 + 0.055, 1.0), (x0 + 0.015, -1.0)):
            quad_auto(T, (nx, 0, 0), [(xx, 0.42, za), (xx, 0.42, zb), (xx, yb, zb), (xx, ya, za)],
                      [(za, 0.42), (zb, 0.42), (zb, yb), (za, ya)])
        quad_auto(T, (0, 1, 0), [(x0 + 0.015, ya, za), (x0 + 0.055, ya, za), (x0 + 0.055, yb, zb), (x0 + 0.015, yb, zb)],
                  [(0, za), (0.04, za), (0.04, zb), (0, zb)])
    for zz in (z0 + 0.45, z0 + 0.80, z0 + 1.15):
        bbox(D, x0 + 0.05, 0.50, zz - 0.18, x0 + 0.06, 0.80, zz + 0.18, 0.01, WS)          # ลูกฟักนูน
    # ปลายเตียงเตี้ย
    bbox(D, x1 - 0.06, 0.0, z0, x1, 0.55, z0 + 0.06, 0.006, WS)
    bbox(D, x1 - 0.06, 0.0, z1 - 0.06, x1, 0.55, z1, 0.006, WS)
    bbox(T, x1 - 0.045, 0.25, z0 + 0.06, x1 - 0.015, 0.52, z1 - 0.06, 0.006, WS)
    # แม่แคร่ข้าง
    bbox(T, x0 + 0.07, 0.18, z0 + 0.005, x1 - 0.06, 0.32, z0 + 0.035, 0.005, WS)
    bbox(T, x0 + 0.07, 0.18, z1 - 0.035, x1 - 0.06, 0.32, z1 - 0.005, 0.005, WS)
    # ที่นอนหุ้มผ้าปูขาว
    bbox(mbs["sheet"], x0 + 0.08, 0.30, z0 + 0.04, x1 - 0.06, MATTRESS_TOP, z1 - 0.04, 0.035, 4.0)
    # หมอนใบที่สอง (ใบแรกอยู่ใน scene ยกได้)
    pillow_shape(mbs["pillowcase"], x0 + 0.14, x0 + 0.62, z1 - 0.74, z1 - 0.08, MATTRESS_TOP - 0.01, 0.13)
    # ผ้าห่มสีเขียว คลุมที่นอนแล้วห้อยลงสองข้าง "นอกแม่แคร่" เสมอ
    # ระยะห้อย a = ครึ่งความกว้างเตียง + 1.5 ซม. (แม่แคร่ยื่นถึงครึ่งความกว้าง - 0.5 ซม.) ผ้าจึงไม่ทะลุไม้
    cz = (z0 + z1) / 2
    a, rho, top, bottom = (z1 - z0) / 2 + 0.015, 0.05, MATTRESS_TOP + 0.02, 0.24
    L1, L2, L3 = a - rho, math.pi * rho * 0.5, top - rho - bottom
    Lh = L1 + L2 + L3
    xb0, xb1 = x0 + 0.78, x1 - 0.05

    def blanket(u, v):
        t = (u * 2.0 - 1.0) * Lh
        sg, t = (1.0 if t >= 0 else -1.0), abs(t)
        x = xb0 + (xb1 - xb0) * v
        if t <= L1:
            zz, y = t, top + 0.006 * math.sin(x * 21.0 + t * 8.0) * math.sin(t * 3.0)
        elif t <= L1 + L2:
            ph = (t - L1) / rho
            zz, y = L1 + rho * math.sin(ph), top - rho + rho * math.cos(ph)
        else:
            d = t - L1 - L2
            zz = a + 0.03 * d + 0.010 * (0.5 + 0.5 * math.sin(x * 17.0 + sg)) * d / L3     # คลื่นผ้าออกด้านนอกเท่านั้น
            y = top - rho - d
        y += 0.04 * math.exp(-((v * (xb1 - xb0)) / 0.07) ** 2) * (1.0 if t < L1 + L2 else 0.4)
        return (x, y, cz + sg * zz)
    patch(mbs["fabric_green"], blanket, 40, 30, out=lambda p: (0.0, p[1] - 0.40, p[2] - cz), s=FS)
    return [(x0, z0, x1, z1)]


def pillow_shape(mb, x0, x1, z0, z1, y0, H):
    """หมอนนุ่ม: ผิวบนและล่างโป่งตามฟังก์ชัน (sin(pi u) sin(pi v))^0.6"""
    yc = y0 + H * 0.5
    cx, cz = (x0 + x1) * 0.5, (z0 + z1) * 0.5
    for sg in (1.0, -1.0):
        def f(u, v, sg=sg):
            b = (math.sin(math.pi * u) * math.sin(math.pi * v)) ** 0.6
            return (x0 + (x1 - x0) * u, yc + sg * (H * 0.5 * b), z0 + (z1 - z0) * v)
        patch(mb, f, 16, 12, out=lambda p, sg=sg: (p[0] - cx, sg * 0.6 + (p[1] - yc), p[2] - cz), s=4.0)


# ---------------------------------------------------------------- โต๊ะข้างเตียง + โคมไฟจากภาพจริง (ลิ้นชักอยู่ใน scene)
NIGHTSTAND = (0.0, 0.40, 3.55, 4.00, 0.60)
LAMP_H = 0.56


def nightstand(mbs):
    x0, x1, z0, z1, h = NIGHTSTAND
    T, D = mbs["wood"], mbs["wood_dark"]
    bbox(T, x0, h - 0.03, z0 - 0.01, x1 + 0.01, h, z1 + 0.01, 0.006, WS)
    for zz in (z0, z1 - 0.02):
        bbox(T, x0, 0.06, zz, x1, h - 0.03, zz + 0.02, 0.003, WS)
    bbox(T, x0, 0.06, z0, x0 + 0.015, h - 0.03, z1, 0.002, WS)
    bbox(T, x0, 0.06, z0, x1, 0.08, z1, 0.003, WS)
    bbox(T, x0, 0.39, z0, x1 - 0.02, 0.405, z1, 0.002, WS)
    bbox(mbs["dark"], x1 - 0.03, 0.405, z0 + 0.02, x1 - 0.025, h - 0.03, z1 - 0.02)
    for lx in (x0 + 0.02, x1 - 0.04):
        for lz in (z0 + 0.02, z1 - 0.04):
            bbox(D, lx, 0.0, lz, lx + 0.03, 0.06, lz + 0.03, 0.004, WS)
    for i, (mat, w) in enumerate((("book_red", 0.035), ("book_green", 0.03), ("book_blue", 0.04))):
        zz = z0 + 0.05 + 0.05 * i
        bbox(mbs[mat], 0.05, 0.08, zz, 0.30, 0.30 - 0.02 * i, zz + w, 0.003, 4.0)
    lamp(mbs, x0 + 0.20, h, 3.73, LAMP_H)
    bbox(mbs["plastic_white"], 0.0, 0.28, 3.40, 0.012, 0.36, 3.48, 0.004, 8.0)                  # ปลั๊กไฟ
    return [(x0, z0 - 0.01, x1 + 0.02, z1 + 0.01)]


def lamp(mbs, x, y, z, height):
    """โคมไฟตั้งโต๊ะจากภาพถ่าย: ฐานไม้กลึง (55% ล่าง) + แหวนทองเหลือง + โป๊ะผ้า (45% บน)"""
    split = height * 0.53
    lathe_profile(mbs["wood_dark"], "lamp", x, y + 0.012, z, height, slices=32, ymax=split,
                  fallback=[(0.06, 0), (0.07, 0.05), (0.04, 0.12), (0.05, 0.2), (0.015, 0.3)])
    lathe(mbs["brass"], x, y, z, [(0.065, 0.0), (0.068, 0.006), (0.066, 0.012), (0.0, 0.0125)], slices=32)
    prof = PROFILES.get("lamp")
    if prof:
        H = max(p[1] for p in prof)
        k = height / H
        pts = [(r * k, yy * k) for r, yy in prof if yy * k >= split + 0.05]
        pts = pts[::max(1, len(pts) // 30)]
        base = pts[0][1]
        lathe(mbs["lampshade"], x, y + base, z, [(r, yy - base) for r, yy in pts], slices=40, s=3.0)
    tube(mbs["brass"], (x, y + split - 0.02, z), (x, y + split + 0.09, z), 0.006, 8)
    sphere(mbs["bulb"], x, y + split + 0.13, z, 0.03, 12, 10)


# ---------------------------------------------------------------- กระเป๋าเดินทาง (ฝาอยู่ใน scene)
SUITCASE = (2.15, 2.60, 2.20, 2.90, 0.12)


def suitcase(mbs):
    """กระเป๋าเดินทางหนังวางราบ 70 x 45 ซม.: ตัวกระเป๋าเป็นเปลือกกลวงบุผ้า (ฝาอยู่ใน scene.py เปิดได้)"""
    x0, x1, z0, z1, h = SUITCASE
    tray(mbs["case_shell"], mbs["case_lining"], x0, z0, x1, z1, 0.0, h, r=0.05, t=0.012, rb=0.02, s=3.0)
    # เส้นขอบหนังรอบรอยต่อฝา (piping)
    loop = rounded_rect(x0 - 0.002, z0 - 0.002, x1 + 0.002, z1 + 0.002, 0.052)
    polyline_tube(mbs["case_trim"], [(px, h - 0.004, pz) for px, pz in loop + loop[:1]], 0.0045, 6)
    # เสื้อผ้าพับซ้อนกัน 2 กอง กองละ 3 ชั้น (สูงถึง 9.3 ซม.)
    for zs, mats in (((z0 + 0.03, z0 + 0.34), ("blouse", "sheet", "fabric_green")), ((z0 + 0.36, z1 - 0.03), ("sheet", "blouse", "pillowcase"))):
        for k, mat in enumerate(mats):
            soft_box(mbs[mat], x0 + 0.025, 0.012 + k * 0.027, zs[0] + 0.004 * k, x1 - 0.025, 0.012 + (k + 1) * 0.027, zs[1] - 0.004 * k, 0.22, FS, 20, 8)
    # หูหิ้วด้านข้าง (ฝั่งตรงข้ามบานพับ): ฐานยึด 2 จุด + ด้ามโค้ง
    hz = (z0 + z1) / 2
    for zz in (hz - 0.075, hz + 0.075):
        bbox(mbs["case_trim"], x1 - 0.002, h - 0.05, zz - 0.018, x1 + 0.012, h - 0.02, zz + 0.018, 0.004)
    polyline_tube(mbs["case_trim"], [(x1 + 0.006 + 0.04 * math.sin(math.pi * k / 10), h - 0.035, hz - 0.075 + 0.15 * k / 10) for k in range(11)], 0.009, 8)
    # ตัวล็อกทองเหลืองครึ่งล่าง และบานพับด้านหลัง
    for zz in (z0 + 0.12, z1 - 0.12):
        bbox(mbs["brass"], x1 - 0.001, h - 0.035, zz - 0.02, x1 + 0.006, h - 0.002, zz + 0.02, 0.002)
    for zz in (z0 + 0.2, z1 - 0.2):
        bbox(mbs["metal_dark"], x0 - 0.006, h - 0.03, zz - 0.025, x0 + 0.001, h - 0.001, zz + 0.025, 0.002)
    # ปุ่มรองกันพื้นสึก 4 มุม
    for xx in (x0 + 0.06, x1 - 0.06):
        for zz in (z0 + 0.06, z1 - 0.06):
            lathe(mbs["case_trim"], xx, -0.008, zz, [(0.012, 0.0), (0.012, 0.008), (0.0, 0.009)], slices=10)
    return [(x0, z0, x1, z1)]


# ---------------------------------------------------------------- โซฟา 3 ที่นั่ง (หันไปทางตะวันออก) + พรม + โต๊ะกลาง + แจกัน
SOFA = (2.75, 3.60, 1.40, 3.30)


# ═════ [หมวด 6] โซฟาเบาะซูเปอร์ควอดริก โต๊ะกลาง โคมตั้งพื้น ═════
def sofa(mbs):
    x0, x1, z0, z1 = SOFA
    F, D = mbs["fabric_green"], mbs["wood_dark"]
    # ทุกชิ้นเป็นเบาะทรงซูเปอร์ควอดริก (กล่องขอบมนนุ่ม) ไม่มีขอบเหลี่ยม
    soft_box(F, x0 + 0.02, 0.11, z0 + 0.03, x1 - 0.02, 0.33, z1 - 0.03, 0.22, FS)                  # ฐาน
    soft_box(F, x0, 0.12, z0 + 0.04, x0 + 0.20, 0.86, z1 - 0.04, 0.35, FS, 32, 16)                   # พนักพิง
    for zz in (z0, z1 - 0.18):                                                                      # ที่วางแขนม้วนกลม
        soft_box(F, x0 + 0.02, 0.12, zz, x1, 0.56, zz + 0.18, 0.28, FS)
        superquadric(F, ((x0 + x1) / 2 + 0.01, 0.58, zz + 0.09), (1, 0, 0), (0, 1, 0), (0, 0, 1),
                     ((x1 - x0) / 2, 0.065, 0.10), 1.0, 0.25, 28, 12, FS)
    for k in range(3):                                                                              # เบาะนั่ง 3 ลูก (ป่องตรงกลาง)
        za = z0 + 0.19 + k * 0.505
        soft_box(F, x0 + 0.20, 0.30, za + 0.006, x1 - 0.03, 0.47, za + 0.499, 0.30, FS)
        superquadric(F, (x0 + 0.27, 0.635, za + 0.2525), (0.94, 0.34, 0), (-0.34, 0.94, 0), (0, 0, 1),
                     (0.085, 0.175, 0.245), 0.38, 0.32, 28, 14, FS)                                 # เบาะพิงเอนไปหลัง 20 องศา
    for (lx, lz) in ((x0 + 0.06, z0 + 0.06), (x1 - 0.08, z0 + 0.06), (x0 + 0.06, z1 - 0.08), (x1 - 0.08, z1 - 0.08)):
        lathe(D, lx, 0.0, lz, [(0.016, 0.0), (0.022, 0.12)], slices=10, cap_bot=True)
    pillow_shape(mbs["cushion"], x0 + 0.26, x0 + 0.66, z0 + 0.20, z0 + 0.60, 0.44, 0.14)            # หมอนอิง
    return [(x0, z0, x1, z1)]


def living(mbs):
    # พรม 2.0 x 1.4 ม. หนา 1 ซม.
    rx0, rx1, rz0, rz1 = 3.3, 4.7, 1.35, 3.35
    bbox(mbs["rug_edge"], rx0, 0.0, rz0, rx1, 0.009, rz1, 0.004, 3.0)
    decal(mbs["rug2"], (0, 1, 0), (rx0, 0.0095, rz1), (rx0, 0.0095, rz0), (rx1, 0.0095, rz0), (rx1, 0.0095, rz1))
    # โต๊ะกลางไม้
    x0, x1, z0, z1, h = 3.9, 4.45, 1.85, 2.85, 0.42
    bbox(mbs["wood"], x0, h - 0.035, z0, x1, h, z1, 0.008, WS)
    bbox(mbs["wood"], x0 + 0.04, 0.10, z0 + 0.04, x1 - 0.04, 0.12, z1 - 0.04, 0.004, WS)
    for lx in (x0 + 0.03, x1 - 0.03):
        for lz in (z0 + 0.03, z1 - 0.03):
            lathe(mbs["wood_dark"], lx, 0.0, lz, [(0.018, 0.0), (0.022, 0.05), (0.02, 0.30), (0.024, h - 0.035)], slices=12)
    # แจกันเซรามิกจากภาพจริง สูง 0.36 ม. กลวงด้านใน (ผนังหนา 6 มม.) + ช่อดอกกุหลาบแดง
    vase_hollow(mbs["vase"], "vase", 4.17, h, 2.20, 0.36, thick=0.006, depth=0.30)
    lathe(mbs["water_dark"], 4.17, h + 0.09, 2.20, [(0.072, 0.0), (0.0, 0.0005)], slices=24)        # น้ำในแจกัน
    bouquet(mbs, 4.17, h + 0.36, 2.20)
    bbox(mbs["paper"], 4.20, h, 2.50, 4.38, h + 0.01, 2.75, 0.002)
    # โคมตั้งพื้น สูง 1.60 ม.
    fx, fz = FLOOR_LAMP
    lathe(mbs["brass"], fx, 0.0, fz, [(0.17, 0.0), (0.17, 0.015), (0.12, 0.03), (0.03, 0.045), (0.015, 0.06)], slices=32, cap_bot=True)
    lathe(mbs["brass"], fx, 0.06, fz, [(0.012, 0.0), (0.012, 1.30)], slices=12)
    lathe(mbs["lampshade_f"], fx, 1.32, fz, [(0.20, 0.0), (0.19, 0.01), (0.13, 0.26), (0.125, 0.27)], slices=40, s=3.0)
    sphere(mbs["bulb_f"], fx, 1.42, fz, 0.035, 12, 10)
    return [(x0, z0, x1, z1), (fx - 0.17, fz - 0.17, fx + 0.17, fz + 0.17)]


FLOOR_LAMP = (2.62, 3.48)


# ---------------------------------------------------------------- โต๊ะอาหารกลม + เก้าอี้ 2 ตัว + ถุงหลักฐาน + แฟ้มคดี
TABLE = (4.90, 4.00, 0.45, 0.75)


# ═════ [หมวด 6] โต๊ะอาหาร เก้าอี้ ผนังฝั่งประตู ปฏิทิน ═════
def dining(mbs):
    x, z, r, h = TABLE
    T, D = mbs["wood"], mbs["wood_dark"]
    lathe(T, x, h - 0.035, z, [(0.0, 0.0), (r - 0.01, 0.0), (r, 0.008), (r, 0.027), (r - 0.01, 0.035), (0.0, 0.035)], slices=56, s=WS)
    lathe(D, x, 0.05, z, [(0.05, 0.0), (0.04, 0.05), (0.055, 0.12), (0.035, 0.25), (0.04, 0.55), (0.06, 0.62), (0.06, h - 0.085)], slices=20)
    for a in (0, 90, 180, 270):
        c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
        group(mbs, x, 0.0, z, a, 0.0, lambda L: bbox(L["wood_dark"], 0.0, 0.0, -0.03, 0.30, 0.06, 0.03, 0.01, WS))
    decal(mbs["lace"], (0, 1, 0), (x - 0.26, h + 0.001, z + 0.26), (x - 0.26, h + 0.001, z - 0.26), (x + 0.26, h + 0.001, z - 0.26), (x + 0.26, h + 0.001, z + 0.26))
    # แฟ้มคดี
    bbox(mbs["casefile_cover"], 4.95, h, 3.95, 5.23, h + 0.012, 4.17, 0.002, 3.0)
    decal(mbs["casefile"], (0, 1, 0), (4.96, h + 0.0125, 4.16), (5.22, h + 0.0125, 4.16), (5.22, h + 0.0125, 3.96), (4.96, h + 0.0125, 3.96))
    cols = [(x, z, r)]
    for cx, yaw in ((4.22, 90.0), (5.58, -90.0)):
        group(mbs, cx, 0.0, z, yaw, 0.0, chair)
        cols.append((cx, z, 0.22))
    return [(cx - rr, cz - rr, cx + rr, cz + rr) for cx, cz, rr in cols]


def chair(L):
    """เก้าอี้ไม้พนักซี่ เบาะผ้าเขียว (พิกัดท้องถิ่น: หันหน้าไป +z)"""
    D = L["wood_dark"]
    for lx in (-0.19, 0.17):
        tube(D, (lx + 0.01, 0.0, -0.18), (lx + 0.01, 1.0, -0.19), 0.016, 8, cap=True)          # ขาหลัง/เสาพนัก
        tube(D, (lx + 0.01, 0.0, 0.18), (lx + 0.01, 0.45, 0.18), 0.016, 8, cap=True)
    bbox(D, -0.20, 0.43, -0.20, 0.20, 0.46, 0.20, 0.006, WS)
    bbox(L["fabric_green"], -0.18, 0.46, -0.17, 0.18, 0.50, 0.19, 0.02, FS)
    bbox(D, -0.19, 0.90, -0.205, 0.19, 0.98, -0.175, 0.008, WS)
    for k in range(3):
        bx = -0.09 + k * 0.09
        bbox(D, bx - 0.012, 0.46, -0.198, bx + 0.012, 0.90, -0.182, 0.004, WS)
    bbox(D, -0.19, 0.12, -0.19, 0.19, 0.14, -0.17, 0.004, WS)


# ---------------------------------------------------------------- ผนังใต้: ประตู สวิตช์ ปฏิทิน + ภาพวิวเหนือหัวเตียง
SWITCH = (2.30, 1.20)


def south_wall_items(mbs):
    d0, d1 = MAIN_DOOR
    D = mbs["wood_dark"]
    for xa, xb in ((d0 - 0.08, d0), (d1, d1 + 0.08)):
        bbox(D, xa, 0.0, RD - 0.03, xb, 2.18, RD + 0.02, 0.006, WS)
    bbox(D, d0 - 0.08, 2.10, RD - 0.03, d1 + 0.08, 2.18, RD + 0.02, 0.006, WS)
    bbox(mbs["door"], d0, 0.0, RD - 0.005, d1, 2.10, RD + 0.03, 0.004, WS)
    for ya, yb in ((1.20, 1.96), (0.16, 1.06)):
        bbox(mbs["wood"], d0 + 0.11, ya, RD - 0.018, d1 - 0.11, yb, RD - 0.004, 0.014, WS)
    knob(mbs["brass"], d0 + 0.09, 1.00, RD - 0.005, r=0.026, depth=-0.06)
    bbox(mbs["brass"], d0 + 0.12, 1.26, RD - 0.012, d0 + 0.30, 1.30, RD - 0.005, 0.003)           # กลอนประตู
    sx, sy = SWITCH
    bbox(mbs["plastic_white"], sx - 0.04, sy - 0.06, RD - 0.012, sx + 0.04, sy + 0.06, RD, 0.004, 8.0)
    # ปฏิทินห้างทอง พ.ย. 2548
    decal(mbs["calendar2548"], (0, 0, -1), (3.97, 1.40, RD - 0.004), (3.62, 1.40, RD - 0.004), (3.62, 1.87, RD - 0.004), (3.97, 1.87, RD - 0.004))
    tube(mbs["metal_dark"], (3.795, 1.92, RD), (3.795, 1.925, RD - 0.02), 0.003, 5)
    # ภาพวิวในกรอบเหนือหัวเตียง (ผนังตะวันตก)
    bbox(D, 0.0, 1.28, 2.25, 0.03, 1.80, 3.05, 0.006, WS)
    decal(mbs["painting"], (1, 0, 0), (0.031, 1.32, 3.01), (0.031, 1.32, 2.29), (0.031, 1.76, 2.29), (0.031, 1.76, 3.01))
    return [(d0 - 0.1, RD - 0.05, d1 + 0.1, RD)]


# ---------------------------------------------------------------- ประกอบห้อง
FURN_LOW = None
FURN_TALL = None


# ═════ [หมวด 6] ประกอบห้อง และของที่เกิดเหตุ ═════
def build_static(mbs):
    colliders = []
    room_shell(mbs)
    window(mbs)
    for fn in FURN_LOW + FURN_TALL + [south_wall_items]:
        colliders += fn(mbs)
    return colliders


def crime_scene(mbs):
    """ของที่ตำรวจทิ้งไว้หลังเกิดเหตุ: เทปกั้นประตู ป้ายหมายเลขหลักฐาน (ซ่อนในฉากย้อนเหตุการณ์)"""
    d0, d1 = MAIN_DOOR
    for sg in (1, -1):                                                                              # เทปตำรวจไขว้
        y_a, y_b = (1.62, 1.08) if sg > 0 else (1.08, 1.62)
        dx = d1 - d0 + 0.2
        ang = math.atan2(y_b - y_a, dx)
        w = 0.035
        ox, oy = -math.sin(ang) * w, math.cos(ang) * w
        zt = RD - 0.03 - (0.004 if sg > 0 else 0.008)
        p0 = (d0 - 0.10, y_a); p1 = (d1 + 0.10, y_b)
        decal(mbs["tape"], (0, 0, -1), (p1[0] - ox, p1[1] - oy, zt), (p0[0] - ox, p0[1] - oy, zt),
              (p0[0] + ox, p0[1] + oy, zt), (p1[0] + ox, p1[1] + oy, zt))
    marker_tents(mbs)


def build_chalk(mbs):
    pts = [body_pt(0, 0), body_pt(2.2, 0), body_pt(2.2, 1.2), body_pt(0, 1.2)]
    mbs["chalk"].quad((0, 1, 0), [(p[0], 0.006, p[1]) for p in pts], [(0, 0), (1, 0), (1, 1), (0, 1)])


# ═════ [หมวด 15] ร่างผู้ตาย 3 มิติ (ฉากย้อนเหตุการณ์) ═════
def build_body(mbs):
    """ร่างผู้ตายนอนคว่ำแบบ 3 มิติ (ฉากย้อนเหตุการณ์) วางตามเส้นชอล์กพอดี
    ใช้แกนท้องถิ่น 3 แกน: ตามลำตัว D, ขึ้น U, ขวาง P แล้วสร้างทรงรีแต่ละส่วนด้วยซูเปอร์ควอดริก"""
    D3 = (BODY_DIR[0], 0.0, BODY_DIR[1])
    P3 = (BODY_PERP[0], 0.0, BODY_PERP[1])
    U3 = (0.0, 1.0, 0.0)

    def at(X, Y, y):
        x, z = body_pt(X, Y)
        return (x, y, z)

    def blob(mat, X, Y, y, rd, ru, rp, e=1.0):
        superquadric(mbs[mat], at(X, Y, y), D3, U3, P3, (rd, ru, rp), e, e, 22, 12, 4.0)

    def limb(mat, pts, r0, r1):
        """แขนขาเป็นท่อเรียวต่อกัน ข้อต่อปิดด้วยทรงกลม"""
        n = len(pts) - 1
        for k in range(n):
            ra = r0 + (r1 - r0) * k / n
            rb = r0 + (r1 - r0) * (k + 1) / n
            pa, pb = at(pts[k][0], pts[k][1], ra), at(pts[k + 1][0], pts[k + 1][1], rb)
            loft_between(mbs[mat], pa, pb, ra, rb)
            sphere(mbs[mat], pb[0], pb[1], pb[2], rb * 0.98, 12, 8)
    blob("skin", 0.40, 0.60, 0.10, 0.115, 0.095, 0.085)                     # ศีรษะล้าน หันข้าง
    blob("skin", 0.55, 0.60, 0.075, 0.07, 0.055, 0.065)                     # คอ
    blob("hair", 0.47, 0.60, 0.115, 0.06, 0.07, 0.092, 0.9)                 # ผมข้างศีรษะ (หัวล้านกลาง)
    blob("shirt_body", 0.60, 0.60, 0.10, 0.05, 0.07, 0.11, 0.6)             # ปกเสื้อ
    blob("blood_wet", 0.37, 0.63, 0.188, 0.04, 0.012, 0.035)                # แผลที่ศีรษะ
    blob("blood_wet", 0.62, 0.62, 0.155, 0.07, 0.012, 0.08)                 # คราบเลือดไหลลงปกเสื้อ
    blob("shirt_body", 0.86, 0.60, 0.115, 0.31, 0.115, 0.215, 0.75)         # ลำตัวท้วม
    blob("pants", 1.14, 0.60, 0.105, 0.15, 0.10, 0.17, 0.8)                 # สะโพก
    limb("shirt_body", [(0.64, 0.42), (0.42, 0.31), (0.18, 0.28)], 0.050, 0.040)        # แขนขวาเหยียดไปเขียนอักษร
    blob("skin", 0.11, 0.28, 0.03, 0.05, 0.028, 0.038)                      # มือขวา
    limb("skin", [(0.07, 0.29), (-0.02, 0.33)], 0.010, 0.009)               # นิ้วชี้แตะตัวอักษร
    limb("shirt_body", [(0.64, 0.78), (0.86, 0.94), (0.79, 0.98)], 0.050, 0.042)        # แขนซ้ายงอ
    blob("skin", 0.74, 0.99, 0.038, 0.045, 0.036, 0.042)                    # กำปั้นซ้าย (กำเศษกระดุม)
    limb("pants", [(1.15, 0.53), (1.58, 0.46), (1.97, 0.42)], 0.075, 0.052)              # ขาขวา
    limb("pants", [(1.15, 0.67), (1.56, 0.74), (1.95, 0.80)], 0.075, 0.052)              # ขาซ้าย
    blob("shoe", 2.03, 0.42, 0.045, 0.075, 0.045, 0.045, 0.5)
    blob("shoe", 2.01, 0.80, 0.045, 0.075, 0.045, 0.045, 0.5)
    # ไม้เท้า (อาวุธ) ตกอยู่ข้างร่าง: ก้านตรง + หัวโค้ง
    pa, pb = at(0.95, 1.30, 0.012), at(1.75, 1.55, 0.012)
    loft_between(mbs["wood_dark"], pa, pb, 0.012, 0.011)
    ring(mbs["brass"], at(0.95, 1.38, 0.012), (0.0, 1.0, 0.0), 0.08, 0.011, seg=18, sides=8, arc=(0.0, math.pi))


def loft_between(mb, pa, pb, ra, rb, sides=12):
    """ท่อเรียวจากจุด pa (รัศมี ra) ถึง pb (รัศมี rb) วางตามแนวใดก็ได้"""
    d = (pb[0] - pa[0], pb[1] - pa[1], pb[2] - pa[2])
    L = math.sqrt(d[0] ** 2 + d[1] ** 2 + d[2] ** 2)
    t = (d[0] / L, d[1] / L, d[2] / L)
    ref = (0.0, 1.0, 0.0) if abs(t[1]) < 0.9 else (1.0, 0.0, 0.0)
    u = (t[1] * ref[2] - t[2] * ref[1], t[2] * ref[0] - t[0] * ref[2], t[0] * ref[1] - t[1] * ref[0])
    ul = math.sqrt(sum(c * c for c in u))
    u = tuple(c / ul for c in u)
    w = (t[1] * u[2] - t[2] * u[1], t[2] * u[0] - t[0] * u[2], t[0] * u[1] - t[1] * u[0])
    P = []
    for i in range(sides):
        a = 2.0 * math.pi * i / sides
        ca, sa = math.cos(a), math.sin(a)
        P.append([tuple(p[k] + r * (ca * u[k] + sa * w[k]) for k in range(3)) for p, r in ((pa, ra), (pb, rb))])
    UV = [[(i / sides, 0.0), (i / sides, L)] for i in range(sides)]
    C = [pa, pb]
    surface(mb, P, UV, closed_u=True, out=lambda i, j: tuple(P[i][j][k] - C[j][k] for k in range(3)))



# ═════ [หมวด 6] ป้ายหมายเลขหลักฐาน เงาสัมผัส คราบเลือด ═════
def marker_tents(mbs):
    """ป้ายหมายเลขหลักฐานพับตั้งของตำรวจ (ขนาดจริง 9 x 5 ซม.)"""
    for num, x, y, z, yaw in ((1, 1.45, 0.0, 4.55, 180.0), (2, 2.08, 0.0, 0.70, 180.0), (3, 1.25, 0.0, 0.62, 180.0),
                              (5, 4.70, 0.75, 3.70, 180.0), (6, 5.06, 0.55, 0.30, 180.0), (7, 2.38, 0.0, 3.00, 180.0)):
        marker_tent(mbs, num, x, y, z, yaw)


def marker_tent(mbs, num, x, y, z, yaw=0.0):
    w, h, d = 0.045, 0.05, 0.028
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))

    def rot(px, py, pz):
        return (x + px * c + pz * s, y + py, z - px * s + pz * c)
    m = mbs[f"marker_{num}"]
    for side in (1.0, -1.0):
        bl, br = rot(-w * side, 0.0, d * side), rot(w * side, 0.0, d * side)
        tr, tl = rot(w * side, h, 0.0), rot(-w * side, h, 0.0)
        ny, nz = d, h * side
        ln = math.sqrt(ny * ny + nz * nz)
        decal(m, (nz / ln * s, ny / ln, nz / ln * c), bl, br, tr, tl)


def floor_model_wrap(mbs):
    floor_model(mbs)


def build_shadow_casters(mbs, which="low"):
    tmp = defaultdict(MeshBuilder)
    for fn in (FURN_LOW if which == "low" else FURN_LOW + FURN_TALL):
        fn(tmp)
    for k, v in tmp.items():
        mbs[k] = v


# เส้นชอล์ก: ศีรษะที่ (1.30, 4.25) เท้าชี้ไปทาง (2.85, 3.80) ร่างสูง 1.68 ม.
HEAD = (1.30, 4.25)
_dx, _dz = 2.85 - 1.30, 3.80 - 4.25
_L = math.hypot(_dx, _dz)
BODY_DIR = (_dx / _L, _dz / _L)
BODY_PERP = (BODY_DIR[1], -BODY_DIR[0])                     # ตั้งฉากกับลำตัว (หมุน 90 องศา)


def body_pt(X, Y):
    """แปลงพิกัดบนภาพชอล์ก (เมตร) เป็นพิกัดพื้นห้อง"""
    u, v = X - 0.42, Y - 0.60
    return (HEAD[0] + BODY_DIR[0] * u + BODY_PERP[0] * v, HEAD[1] + BODY_DIR[1] * u + BODY_PERP[1] * v)


LETTER_POS = body_pt(-0.05, 0.36)


def build_transparent(mbs):
    a = mbs["ao"]
    for (x0, z0, x1, z1, g) in ((0.0, 1.85, 2.05, 3.45, 0.12), (0.0, 0.15, 0.60, 1.50, 0.08), (1.0, 0.0, 2.0, 0.45, 0.05),
                                (3.9, 0.0, 5.1, 0.45, 0.06), (0.0, 3.55, 0.40, 4.00, 0.05), (2.75, 1.40, 3.60, 3.30, 0.10),
                                (3.9, 1.85, 4.45, 2.85, 0.05), (2.15, 2.20, 2.60, 2.90, 0.04), (4.45, 3.55, 5.35, 4.45, 0.06),
                                (5.2, 0.2, 5.6, 0.6, 0.05)):
        decal(a, (0, 1, 0), (x0 - g, 0.003, z1 + g), (x1 + g, 0.003, z1 + g), (x1 + g, 0.003, z0 - g), (x0 - g, 0.003, z0 - g))
    decal(mbs["faded"], (0, 0, 1), (1.32, 1.87, 0.002), (1.68, 1.87, 0.002), (1.68, 2.23, 0.002), (1.32, 2.23, 0.002))
    # คราบเลือดใต้ศีรษะ
    hx, hz = HEAD
    decal(mbs["blood"], (0, 1, 0), (hx - 0.30, 0.0045, hz + 0.24), (hx + 0.30, 0.0045, hz + 0.24), (hx + 0.30, 0.0045, hz - 0.24), (hx - 0.30, 0.0045, hz - 0.24))
    # อักษร พ ด้วยเลือด (อ่านได้เมื่อยืนหันหน้าไปทางเหนือ)
    lx, lz = LETTER_POS
    s = 0.11
    decal(mbs["blood_letter"], (0, 1, 0), (lx - s, 0.0065, lz + s), (lx + s, 0.0065, lz + s), (lx + s, 0.0065, lz - s), (lx - s, 0.0065, lz - s))


# ═════ [หมวด 8] แสงจันทร์ลอดหน้าต่างตกพื้น ═════
def build_moonlight(mbs):
    """แสงจันทร์จากหน้าต่างเหนือตกพื้น: ฉายมุมหน้าต่างตามทิศแสง (0.12, 0.8, -1)"""
    x0, x1, y0, y1 = WINDOW
    Lx, Ly, Lz = 0.12, 0.8, -1.0

    def land(x, y):
        k = y / Ly
        return (x - Lx * k, 0.008, -Lz * k)
    decal(mbs["moon"], (0, 1, 0), land(x0, y0), land(x1, y0), land(x1, y1), land(x0, y1))


# ═════ [หมวด 6] ประกอบห้องและรายการขนาดจริง ═════
FURN_LOW = [bed, nightstand, suitcase, sofa, living, dining, vanity, waste_bin]
FURN_TALL = [wardrobe, tv_corner, standing_fan]


def build_room_models(quadric):
    colliders = []

    def static(mbs):
        colliders.extend(build_static(mbs))
    return {"room": Model(static, quadric), "floor": Model(floor_model, quadric),
            "casters": Model(lambda m: build_shadow_casters(m, "all"), quadric),
            "casters_low": Model(lambda m: build_shadow_casters(m, "low"), quadric),
            "alpha": Model(build_transparent, quadric), "moon": Model(build_moonlight, quadric),
            "crime": Model(crime_scene, quadric), "chalk": Model(build_chalk, quadric), "body": Model(build_body, quadric),
            "colliders": colliders}


FURNITURE_SIZES = {
    "ห้อง": (6.00, 5.00, 2.80), "ตู้เสื้อผ้า 3 บาน": (1.35, 0.60, 2.05), "โต๊ะเครื่องแป้ง": (1.00, 0.45, 0.75),
    "กระจกวงรี": (0.54, 0.04, 0.72), "หน้าต่าง": (1.20, 0.15, 1.30), "ตู้ทีวี": (1.20, 0.45, 0.55),
    "ทีวีจอแก้ว 21 นิ้ว": (0.52, 0.48, 0.45), "พัดลมตั้งพื้น 16 นิ้ว": (0.43, 0.40, 1.24), "เตียง 5 ฟุต": (2.05, 1.60, 1.00),
    "โต๊ะข้างเตียง": (0.40, 0.45, 0.60), "โคมไฟตั้งโต๊ะ": (0.29, 0.29, 0.56), "โซฟา 3 ที่นั่ง": (0.85, 1.90, 0.85),
    "พรม": (1.40, 2.00, 0.01), "โต๊ะกลาง": (0.55, 1.00, 0.42), "แจกัน": (0.15, 0.15, 0.36), "โคมตั้งพื้น": (0.40, 0.40, 1.60),
    "โต๊ะอาหารกลม": (0.90, 0.90, 0.75), "เก้าอี้": (0.40, 0.40, 1.00), "ประตู": (0.90, 0.035, 2.10),
    "กระเป๋าเดินทาง": (0.45, 0.70, 0.12), "พระพุทธรูป": (0.12, 0.09, 0.28), "ร่างผู้ตาย (เส้นชอล์ก)": (0.60, 1.68, 0.0),
}

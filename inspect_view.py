# inspect_view.py — มุมมองหยิบหลักฐานขึ้นมาดูใกล้ ๆ
# ของชิ้นเล็ก: โมเดล 3 มิติวางที่จุดกำเนิด ลากเมาส์หมุนรอบแกน y (yaw) และแกน x (pitch)
#   ตำแหน่งบนจอ = Projection · T(0, 0, -d) · Rx(pitch) · Ry(yaw) · p
#   ระยะกล้อง d = รัศมีวัตถุ / tan(มุมมอง / 2) เพื่อให้วัตถุเต็มจอพอดีไม่ว่าเล็กหรือใหญ่
# เอกสารและภาพถ่าย: แสดงเป็นภาพเต็มจอ 2 มิติ

import math
from OpenGL.GL import *
from OpenGL.GLU import *
import shaders
from room import Model, sphere, decal
from shapes import bbox, lathe, loft, ring, tube, soft_box

shaders.MATERIALS.update({
    "phone_screen": ("phone_lcd", (1.0, 1.0, 1.0), 0.0, 0.3, 32, 0.55, 1.0),
    "cuff_face":    ("cufflink_face", (1.0, 1.0, 1.0), 0.0, 1.3, 64, 0.05, 1.0),
    "cam_lcd":      ("cam_photo", (1.0, 1.0, 1.0), 0.0, 0.4, 32, 0.75, 1.0),
    "keys":         ("white", (0.55, 0.57, 0.60), 0.0, 0.6, 32, 0.0, 1.0),
    "lens_glass":   ("white", (0.04, 0.05, 0.08), 0.0, 2.0, 128, 0.0, 1.0),
    "flash_window": ("white", (0.90, 0.90, 0.86), 0.0, 1.2, 64, 0.1, 1.0),
})

# ═════ [หมวด 13] โมเดลหลักฐานและการวาดแบบหมุนดู ═════
FOV = 30.0

# ชุดของที่ดูได้ในแต่ละหลักฐาน: ("3d", โมเดล, รัศมี (เมตร), ชื่อ, yaw เริ่มต้น) หรือ ("2d", [ชื่อภาพ], ชื่อ)
INSPECT = {
    "clock": [("3d", "clock", 0.17, "นาฬิกาแขวน · เข็มค้างที่ 6 โมง 35 นาที", 0.0)],
    "earring": [("3d", "earring", 0.022, "ต่างหูทองฝังทับทิม · มีข้างเดียว", 20.0)],
    "camera": [("3d", "camera", 0.06, "กล้องดิจิทัลของพิมพ์ใจ · ภาพล่าสุดอยู่บนจอด้านหลัง", 200.0),
               ("2d", ["cam_photo"], "ภาพล่าสุดในกล้อง · 17 พฤศจิกายน 2548 เวลา 18.50 นาฬิกา")],
    "bag": [("3d", "phone", 0.068, "โทรศัพท์ของเสี่ยสมบัติ", 0.0),
            ("2d", ["phone_lcd"], "บันทึกการโทรในโทรศัพท์ของเสี่ยสมบัติ"),
            ("3d", "cufflink", 0.016, "เศษกระดุมข้อมือทองสลักอักษร ว จากมือซ้ายผู้ตาย", 15.0)],
    "photo": [("2d", ["family"], "ภาพครอบครัวครบรอบ 30 ปีบริษัท · 15.30 นาฬิกา")],
    "suitcase": [("2d", ["receipt_doc", "resign_doc"], "ใบเสร็จร้านข้าวต้ม และจดหมายลาออกของพิมพ์ใจ")],
}


def b_clock(mb):
    loft(mb["wood_dark"], [(-0.02, 0.0, 0.0, 0.150, 0.150), (0.012, 0.0, 0.0, 0.162, 0.162),
                           (0.022, 0.0, 0.0, 0.150, 0.150), (0.022, 0.0, 0.0, 0.142, 0.142)], axis="z", slices=48, cap_ends=True)
    decal(mb["clock635"], (0, 0, 1), (-0.142, -0.142, 0.023), (0.142, -0.142, 0.023), (0.142, 0.142, 0.023), (-0.142, 0.142, 0.023))
    sphere(mb["brass"], 0.0, 0.0, 0.026, 0.006, 10, 8)


def b_earring(mb):
    ring(mb["gold"], (0.0, 0.006, 0.0), (0.0, 0.0, 1.0), 0.010, 0.0018, seg=28, sides=8)
    ring(mb["gold"], (0.0, -0.011, 0.0), (0.0, 0.0, 1.0), 0.0065, 0.0012, seg=24, sides=6)
    sphere(mb["ruby"], 0.0, -0.011, 0.0, 0.0058, 18, 14)
    tube(mb["gold"], (0.0, 0.016, 0.0), (0.0, 0.024, -0.004), 0.0008, 6)


def b_camera(mb):
    soft_box(mb["camera_body"], -0.0475, -0.03, -0.0125, 0.0475, 0.03, 0.0125, 0.18, 1.0, 32, 14)
    loft(mb["black_plastic"], [(0.010, 0.018, 0.0, 0.019, 0.019), (0.021, 0.018, 0.0, 0.018, 0.018),
                               (0.024, 0.018, 0.0, 0.015, 0.015), (0.030, 0.018, 0.0, 0.0135, 0.0135)], axis="z", slices=28, cap_ends=True)
    sphere(mb["lens_glass"], 0.018, 0.0, 0.026, 0.0105, 18, 12)
    bbox(mb["flash_window"], -0.040, 0.012, 0.0115, -0.022, 0.022, 0.0135, 0.002)
    lathe(mb["aluminium"], -0.028, 0.029, 0.0, [(0.006, 0.0), (0.0062, 0.003), (0.0, 0.0035)], slices=16)
    bbox(mb["black_plastic"], -0.045, -0.024, -0.0132, 0.016, 0.024, -0.0125, 0.001)
    # จอหลัง: ภาพที่คัดลอกจากหน้าจอ (แถวล่างของภาพอยู่ที่ t = 0) มองจากด้านหลังจึงสลับซ้ายขวา
    mb["cam_lcd"].quad((0, 0, -1), [(0.013, -0.021, -0.0134), (-0.043, -0.021, -0.0134), (-0.043, 0.021, -0.0134), (0.013, 0.021, -0.0134)],
                       [(0, 0), (1, 0), (1, 1), (0, 1)])
    for k in range(3):
        sphere(mb["keys"], 0.030, 0.012 - k * 0.012, -0.0128, 0.0035, 8, 6)


def b_phone(mb):
    soft_box(mb["nokia"], -0.024, -0.0565, -0.011, 0.024, 0.0565, 0.011, 0.32, 1.0, 32, 16)
    decal(mb["phone_screen"], (0, 0, 1), (-0.0175, 0.006, 0.0112), (0.0175, 0.006, 0.0112), (0.0175, 0.040, 0.0112), (-0.0175, 0.040, 0.0112))
    soft_box(mb["keys"], -0.012, -0.006, 0.006, 0.012, 0.002, 0.0125, 0.4, 1.0, 16, 8)
    for r in range(4):
        for c in range(3):
            x, y = -0.012 + c * 0.012, -0.017 - r * 0.0095
            soft_box(mb["keys"], x - 0.0045, y - 0.0032, 0.008, x + 0.0045, y + 0.0032, 0.0122, 0.45, 1.0, 12, 6)


def b_cufflink(mb):
    s = 0.0095
    decal(mb["cuff_face"], (0, 0, 1), (-s, -s, 0.0016), (s, -s, 0.0016), (s, s, 0.0016), (-s, s, 0.0016))
    decal(mb["cuff_face"], (0, 0, -1), (s, -s, -0.0016), (-s, -s, -0.0016), (-s, s, -0.0016), (s, s, -0.0016))
    tube(mb["gold"], (-0.002, 0.0, -0.0016), (-0.002, 0.0, -0.011), 0.0012, 8)
    bbox(mb["gold"], -0.009, -0.0015, -0.013, 0.004, 0.0015, -0.011, 0.0006)


BUILDERS = {"clock": b_clock, "earring": b_earring, "camera": b_camera, "phone": b_phone, "cufflink": b_cufflink}


class Inspector:
    def __init__(self, quadric):
        self.models = {k: Model(fn, quadric) for k, fn in BUILDERS.items()}

    def draw(self, r, w, h, item, yaw, pitch, now):
        """วาดของ 3 มิติกลางจอ: ล้าง depth แล้วตั้งกล้องใหม่ แสงไฟฉายจากตาผู้เล่นส่องตรงไปที่ของ"""
        _, key, radius, _, _ = item
        glClear(GL_DEPTH_BUFFER_BIT)
        # วาดเฉพาะพื้นที่ระหว่างหัวข้อด้านบนกับกล่องบทสนทนาด้านล่าง ไม่ให้ของถูกบัง
        top, bottom = 92, 196
        vh = max(h - top - bottom, 50)
        glViewport(0, bottom, w, vh)
        glMatrixMode(GL_PROJECTION)
        glLoadIdentity()
        gluPerspective(FOV, w / vh, radius * 0.2, radius * 20.0)
        glMatrixMode(GL_MODELVIEW)
        glLoadIdentity()
        glLightfv(GL_LIGHT3, GL_POSITION, (0.0, 0.0, 0.0, 1.0))
        glLightfv(GL_LIGHT3, GL_SPOT_DIRECTION, (0.0, 0.0, -1.0))
        glLightfv(GL_LIGHT0, GL_POSITION, (-radius * 4, radius * 5, radius * 2, 1.0))
        glLightfv(GL_LIGHT0, GL_DIFFUSE, (0.55, 0.48, 0.40, 1.0))
        glLightfv(GL_LIGHT3, GL_DIFFUSE, (0.50, 0.47, 0.42, 1.0))
        d = radius / math.tan(math.radians(FOV / 2)) * 1.2
        glTranslatef(0.0, 0.0, -d)
        glRotatef(pitch, 1.0, 0.0, 0.0)
        glRotatef(yaw, 0.0, 1.0, 0.0)
        r.begin(now, w, h, True, 3.0)
        self.models[key].draw(r)
        r.end()
        glLightfv(GL_LIGHT3, GL_DIFFUSE, (1.0, 0.92, 0.78, 1.0))
        glViewport(0, 0, w, h)

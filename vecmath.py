# vecmath.py — คณิตศาสตร์เวกเตอร์และการหาค่าแทรกที่ใช้ทั้งเกม
# อ้างอิง: เอกสาร Matrices and vector บทที่ 8 (ขนาด, เวกเตอร์หนึ่งหน่วย, dot, cross)
#         เอกสาร Interpolation (linear, bilinear)

import math
import numpy as np


# ═════ [หมวด 4] ฟังก์ชันเวกเตอร์และการแทรกค่า ═════
def vec3(x, y, z):
    return np.array([x, y, z], dtype=np.float64)


def length(v):
    """|u| = sqrt(ux^2 + uy^2 + uz^2)"""
    return math.sqrt(float(np.dot(v, v)))


def normalize(v):
    """เวกเตอร์หนึ่งหน่วย v = u / |u|"""
    n = length(v)
    if n < 1e-9:
        return v * 0.0
    return v / n


def dot(a, b):
    """ผลคูณแบบจุด a·b = ax*bx + ay*by + az*bz = |a||b|cos(theta)"""
    return float(a[0] * b[0] + a[1] * b[1] + a[2] * b[2])


def cross(a, b):
    """ผลคูณไขว้ a×b (สูตรที่ถูกต้อง: แถวที่สาม = ax*by - ay*bx)"""
    return np.array([
        a[1] * b[2] - a[2] * b[1],
        a[2] * b[0] - a[0] * b[2],
        a[0] * b[1] - a[1] * b[0],
    ], dtype=np.float64)


def lerp(a, b, t):
    """การหาค่าแทรกเชิงเส้น: (1 - t)a + tb"""
    return a + (b - a) * t


def clamp(x, lo, hi):
    return max(lo, min(hi, x))


def smoothstep(e0, e1, x):
    """ค่าแทรกแบบ Hermite เหมือน smoothstep() ใน GLSL"""
    t = clamp((x - e0) / (e1 - e0), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)


def bilinear_upsample(grid, out_h, out_w):
    """ขยายตารางค่า (gh x gw) เป็นภาพ (out_h x out_w) ด้วยการหาค่าแทรกเชิงเส้นแบบทวิ
    f(x,y) = (1-b)[(1-a)Q11 + aQ21] + b[(1-a)Q12 + aQ22]
    a = (x - x1)/(x2 - x1), b = (y - y1)/(y2 - y1)   (เอกสาร Interpolation)
    ขอบซ้าย-ขวา บน-ล่าง วนกลับมาต่อกัน เพื่อให้ texture ปูต่อกันได้ไม่เห็นรอย
    """
    gh, gw = grid.shape
    x = np.arange(out_w) * (gw / out_w)
    y = np.arange(out_h) * (gh / out_h)
    x1 = np.floor(x).astype(int)
    y1 = np.floor(y).astype(int)
    x2 = (x1 + 1) % gw
    y2 = (y1 + 1) % gh
    a = (x - x1)[None, :]
    b = (y - y1)[:, None]
    q11 = grid[y1[:, None], x1[None, :]]
    q21 = grid[y1[:, None], x2[None, :]]
    q12 = grid[y2[:, None], x1[None, :]]
    q22 = grid[y2[:, None], x2[None, :]]
    f_y1 = (1.0 - a) * q11 + a * q21
    f_y2 = (1.0 - a) * q12 + a * q22
    return (1.0 - b) * f_y1 + b * f_y2

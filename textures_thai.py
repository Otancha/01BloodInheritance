# textures_thai.py — texture ของห้องแม่บ้านแบบไทย (สร้างด้วย numpy ตามขนาดจริงเป็นเมตร)
# ทุก texture ระบุว่า "ภาพ 1 แผ่น = กี่เมตร" เพื่อให้ลายไม้ ลายผ้า กระเบื้อง มีขนาดเท่าของจริง
# ถ้ามีไฟล์ภาพถ่ายจริงชื่อเดียวกันใน assets/textures/ เกมจะใช้ภาพถ่ายแทน (ดู load_photo_overrides)

import os
import numpy as np
from PIL import Image, ImageDraw
from textures import fbm, colorize, to_rgba, grid, seg_dist

HERE = os.path.dirname(os.path.abspath(__file__))
PHOTO_DIR = os.path.join(HERE, "assets", "textures")


# ═════ [หมวด 7] ลายไม้สัก ผนัง เพดาน ═════
def _tile_noise(rng, h, w, cells, octaves=4):
    cells = (max(1, min(cells[0], h)), max(1, min(cells[1], w)))      # กันตารางใหญ่กว่าภาพ
    return fbm(rng, h, w, cells=cells, octaves=octaves)


# ---------------------------------------------------------------- ไม้สัก
def teak(rng, size=512, dark=(84, 48, 22), light=(166, 108, 58)):
    """ไม้สักเลื่อยตามเสี้ยน (ภาพ 1 แผ่น = 0.5 ม.): เสี้ยนตรงยาวตามแนวตั้ง เส้นสีเข้มบาง ๆ โค้งเล็กน้อย"""
    h = w = size
    yy, xx = grid(h, w)
    warp = _tile_noise(rng, h, w, (2, 4), 3) - 0.5
    X = xx / w + 0.035 * np.sin(yy / h * 2 * np.pi) + 0.06 * warp
    lines = _tile_noise(rng, h, w, (2, 64), 2)
    streak = 0.5 + 0.5 * np.sin(2 * np.pi * (X * 26.0 + lines * 2.0))
    streak = np.clip((streak - 0.78) * 4.5, 0, 1)
    tone = _tile_noise(rng, h, w, (2, 6), 3)
    fibre = _tile_noise(rng, h, w, (4, 160), 2)
    val = 0.55 * tone + 0.35 * fibre + 0.10 - 0.30 * streak
    rgb = colorize(val, dark, light)
    pores = _tile_noise(rng, h, w, (96, 256), 1) > 0.78
    rgb[pores] *= 0.88
    return to_rgba(rgb)


def parquet(rng, size=1024):
    """พื้นปาร์เก้ไม้สักลายสาน (ภาพ 1 แผ่น = 0.60 ม.): ช่องละ 0.30 ม. มีไม้ 5 ซี่ สลับทิศ"""
    h = w = size
    yy, xx = grid(h, w)
    cell = size // 2
    strip = cell // 5
    out = np.zeros((h, w, 3))
    base = teak(rng, 256, dark=(70, 38, 18), light=(150, 92, 50)).astype(np.float64)[..., :3]
    for cy in range(2):
        for cx in range(2):
            vertical = (cx + cy) % 2 == 0
            for k in range(5):
                tone = 0.80 + 0.35 * rng.random()
                ox, oy = rng.integers(0, 256), rng.integers(0, 256)
                if vertical:
                    x0, x1, y0, y1 = cx * cell + k * strip, cx * cell + (k + 1) * strip, cy * cell, (cy + 1) * cell
                    tile = base[(np.arange(y1 - y0)[:, None] + oy) % 256, (np.arange(x1 - x0)[None, :] * 2 + ox) % 256]
                else:
                    x0, x1, y0, y1 = cx * cell, (cx + 1) * cell, cy * cell + k * strip, cy * cell + (k + 1) * strip
                    tile = base[(np.arange(x1 - x0)[None, :] + oy) % 256, (np.arange(y1 - y0)[:, None] * 2 + ox) % 256]
                out[y0:y1, x0:x1] = tile * tone
    # ร่องรอยต่อ
    seam = np.zeros((h, w), bool)
    for cy in range(2):
        for cx in range(2):
            vertical = (cx + cy) % 2 == 0
            for k in range(6):
                p = (cx * cell + k * strip) if vertical else (cy * cell + k * strip)
                p = min(p, size - 1)
                if vertical:
                    seam[cy * cell:(cy + 1) * cell, max(p - 1, 0):p + 1] = True
                else:
                    seam[max(p - 1, 0):p + 1, cx * cell:(cx + 1) * cell] = True
    seam[:, :2] = seam[:, -2:] = seam[:2, :] = seam[-2:, :] = True
    seam[:, cell - 1:cell + 1] = True
    seam[cell - 1:cell + 1, :] = True
    out[seam] *= 0.35
    wear = _tile_noise(rng, h, w, (3, 3), 4)
    out *= (0.85 + 0.25 * wear)[..., None]
    return to_rgba(out)


# ---------------------------------------------------------------- ผนัง เพดาน
def wall_thai(rng, size=1024):
    """ผนังปูนฉาบทาสีเขียวอ่อนซีด (ภาพ 1 แผ่น = 2 ม.): ทาสีไม่เรียบ คราบน้ำไหลจากด้านบน"""
    h = w = size
    yy, xx = grid(h, w)
    n = _tile_noise(rng, h, w, (4, 4), 6)
    fine = _tile_noise(rng, h, w, (128, 128), 2)
    rgb = colorize(0.55 * n + 0.45 * fine, (178, 186, 158), (214, 219, 194))
    # คราบน้ำไหลเป็นทางยาว (เข้มขึ้นด้านบนของภาพ v=1 คือด้านบน)
    streak = _tile_noise(rng, h, w, (1, 24), 3)
    top = (yy / h) ** 3
    stain = np.clip((streak - 0.55) * 3.0, 0, 1) * top
    rgb *= (1.0 - 0.10 * stain)[..., None]
    blotch = np.clip((_tile_noise(rng, h, w, (6, 6), 4) - 0.62) * 4.0, 0, 1)
    rgb *= (1.0 - 0.12 * blotch)[..., None]
    rgb = rgb[::-1]                     # แถวแรกของภาพ = v=0 ในการ์ด (ให้ด้านบนอยู่ v=1)
    return to_rgba(rgb)


def ceiling_board(rng, size=512):
    """ฝ้ายิปซัมแผ่น 0.60 x 1.20 ม. (ภาพ 1 แผ่น = 1.2 ม.) มีรอยต่อและคราบน้ำรั่ว"""
    h = w = size
    yy, xx = grid(h, w)
    n = _tile_noise(rng, h, w, (4, 4), 5)
    rgb = colorize(n, (196, 192, 180), (222, 218, 206))
    seam = (np.abs(xx - w / 2) < 1.5) | (xx < 1.5) | (yy < 1.5)
    rgb[seam] *= 0.72
    return to_rgba(rgb)


# ---------------------------------------------------------------- ผ้า
def weave(rng, h, w, threads):
    yy, xx = grid(h, w)
    a = 0.5 + 0.5 * np.sin(xx / w * threads * 2 * np.pi)
    b = 0.5 + 0.5 * np.sin(yy / h * threads * 2 * np.pi)
    return 0.5 * (a * b) + 0.5 * _tile_noise(rng, h, w, (64, 64), 2)


def floral(rng, size=512, base=(186, 98, 96), flower=(244, 222, 180), leaf=(96, 128, 82), center=(214, 150, 60)):
    """ผ้าห่มลายดอก (ภาพ 1 แผ่น = 0.5 ม.): ดอกไม้ 5 กลีบวางเยื้องแบบลายผ้า พร้อมใบไม้"""
    h = w = size
    yy, xx = grid(h, w)
    rgb = colorize(_tile_noise(rng, h, w, (8, 8), 3), np.array(base) * 0.88, base)
    pts = []
    for gy in range(4):
        for gx in range(4):
            pts.append(((gx + 0.5 * (gy % 2) + 0.2 * rng.random()) / 4.0, (gy + 0.2 * rng.random()) / 4.0,
                        rng.random() * 6.28, 0.040 + 0.012 * rng.random()))
    for (cx, cy, rot, R) in pts:
        for ox in (-1, 0, 1):
            for oy in (-1, 0, 1):
                dx = xx / w - (cx + ox)
                dy = yy / h - (cy + oy)
                r = np.sqrt(dx * dx + dy * dy)
                th = np.arctan2(dy, dx) + rot
                # ใบไม้สองใบ
                for la in (0.9, 3.6):
                    lx = cx + ox + 1.6 * R * np.cos(la + rot)
                    ly = cy + oy + 1.6 * R * np.sin(la + rot)
                    dl = np.sqrt((xx / w - lx) ** 2 * 2.2 + (yy / h - ly) ** 2) - 0.75 * R
                    rgb[dl < 0] = leaf
                petal = R * (0.62 + 0.38 * np.abs(np.cos(2.5 * th)))
                m = r < petal
                rgb[m] = np.array(flower) * (0.88 + 0.12 * (1 - r[m] / R))[:, None]
                rgb[r < 0.28 * R] = center
    rgb *= (0.86 + 0.14 * weave(rng, h, w, 160))[..., None]
    return to_rgba(rgb)


def cotton(rng, color, size=256, threads=100):
    """ผ้าฝ้ายสีเรียบ (ภาพ 1 แผ่น = 0.25 ม.)"""
    v = weave(rng, size, size, threads)
    tone = _tile_noise(rng, size, size, (4, 4), 3)
    rgb = np.array(color, float)[None, None, :] * (0.82 + 0.12 * v + 0.10 * tone)[..., None]
    return to_rgba(rgb)


def plaid(rng, size=256, c0=(168, 46, 40), c1=(60, 40, 80), c2=(230, 210, 170)):
    """ผ้าขาวม้าลายตาราง (ภาพ 1 แผ่น = 0.25 ม.)"""
    h = w = size
    yy, xx = grid(h, w)
    def band(p):
        q = (p / size * 4.0) % 1.0
        return np.where(q < 0.45, 0, np.where(q < 0.55, 2, 1))
    bx, by = band(xx), band(yy)
    cols = np.array([c0, c1, c2], float)
    rgb = 0.5 * cols[bx] + 0.5 * cols[by]
    rgb *= (0.84 + 0.16 * weave(rng, h, w, 90))[..., None]
    return to_rgba(rgb)


def net(rng, size=256):
    """มุ้งไนลอนสีขาว (ภาพ 1 แผ่น = 0.1 ม.): ตาข่ายโปร่ง"""
    h = w = size
    yy, xx = grid(h, w)
    cells = 24
    gx = np.abs(((xx / w * cells) % 1.0) - 0.5)
    gy = np.abs(((yy / h * cells) % 1.0) - 0.5)
    line = np.maximum(gx, gy) > 0.36
    alpha = np.where(line, 210.0, 40.0)
    rgb = np.full((h, w, 3), 238.0)
    return to_rgba(rgb, alpha)


# ---------------------------------------------------------------- เส้นชอล์กรูปคนขนาดจริง
BODY_LEN, BODY_WID = 2.2, 1.2      # ขนาดแผ่นภาพบนพื้น (เมตร)


def body_distance(X, Y):
    """ระยะ (เมตร) จากจุดถึงขอบร่างชายสูง 1.70 ม. นอนหงาย (ค่าลบ = อยู่ในร่าง)
    สัดส่วนตามมาตรฐานร่างกาย: ศีรษะยาว 0.23 กว้าง 0.16, ไหล่กว้าง 0.44, ต้นแขน 0.30,
    แขนท่อนล่าง 0.25, มือ 0.19, สะโพก 0.38, ต้นขา 0.44, หน้าแข้ง 0.42"""
    def ell(cx, cy, a, b):
        return (np.sqrt(((X - cx) / a) ** 2 + ((Y - cy) / b) ** 2) - 1.0) * min(a, b)

    def cap(a, b, r):
        return seg_dist(X, Y, a[0], a[1], b[0], b[1]) - r

    def smin(a, b, k=0.018):
        hh = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
        return b * (1 - hh) + a * hh - k * hh * (1 - hh)

    parts = [
        ell(0.42, 0.61, 0.115, 0.080),                                   # ศีรษะ (เอียงเล็กน้อย)
        cap((0.52, 0.605), (0.60, 0.60), 0.055),                         # คอ
        cap((0.64, 0.41), (0.64, 0.79), 0.050),                          # แนวไหล่ (กว้างรวม 0.48)
        cap((0.70, 0.60), (0.86, 0.60), 0.170),                          # อก
        cap((0.86, 0.60), (1.04, 0.60), 0.145),                          # เอว
        cap((1.13, 0.51), (1.13, 0.69), 0.095),                          # สะโพก (กว้างรวม 0.37)
        cap((0.64, 0.41), (0.43, 0.20), 0.048),                          # ต้นแขนขวา (ยกขึ้น) 0.30
        cap((0.43, 0.20), (0.20, 0.12), 0.038),                          # แขนท่อนล่างขวา 0.25
        cap((0.20, 0.12), (0.07, 0.09), 0.040),                          # มือขวา
        cap((0.64, 0.79), (0.92, 0.99), 0.048),                          # ต้นแขนซ้าย (กางออก)
        cap((0.92, 0.99), (1.16, 1.05), 0.038),                          # แขนท่อนล่างซ้าย
        cap((1.16, 1.05), (1.30, 1.08), 0.040),                          # มือซ้าย
        cap((1.16, 0.54), (1.59, 0.50), 0.075),                          # ต้นขาขวา 0.44
        cap((1.59, 0.50), (2.00, 0.48), 0.050),                          # หน้าแข้งขวา 0.42
        cap((2.00, 0.48), (2.08, 0.46), 0.040),                          # เท้าขวา
        cap((1.16, 0.66), (1.56, 0.80), 0.075),                          # ต้นขาซ้าย (งอเข่า)
        cap((1.56, 0.80), (1.94, 0.71), 0.050),                          # หน้าแข้งซ้าย
        cap((1.94, 0.71), (2.02, 0.75), 0.040),                          # เท้าซ้าย
    ]
    d = parts[0]
    for p in parts[1:]:
        d = smin(d, p)
    return d


def chalk_body(rng, w=1024, h=560):
    """เส้นชอล์กขนาดจริง: แผ่นภาพ 2.2 x 1.2 ม. (u = ตามความยาวลำตัว, v = ด้านกว้าง)"""
    yy, xx = grid(h, w)
    X = xx / w * BODY_LEN
    Y = yy / h * BODY_WID
    d = body_distance(X, Y)
    line = np.abs(d - 0.018) < 0.010
    rough = _tile_noise(rng, h, w, (48, 96), 3)
    skip = _tile_noise(rng, h, w, (6, 12), 3)
    alpha = np.where(line, 235.0 * np.clip(0.35 + 0.9 * rough, 0, 1) * np.where(skip > 0.30, 1.0, 0.45), 0.0)
    dust = np.clip(0.03 - np.abs(d - 0.018), 0, 0.03) / 0.03 * 40.0 * rough
    alpha = np.maximum(alpha, dust)
    rgb = np.full((h, w, 3), 236.0)
    return to_rgba(rgb, alpha)


# ---------------------------------------------------------------- แสงจันทร์ผ่านเหล็กดัด
def moon_grille(rng, w=480, h=560):
    """แสงจันทร์ตกพื้น: ช่องหน้าต่าง 1.2 x 1.4 ม. มีเงาเหล็กดัด (ซี่ตั้งทุก 0.2 ม. + คาน + วงกลม)"""
    yy, xx = grid(h, w)
    u, v = xx / w, yy / h
    Z = u * 1.2
    Yy = (1.0 - v) * 1.4
    edge = np.clip(np.minimum.reduce([u, 1 - u, v, 1 - v]) * 14.0, 0, 1)
    bars = np.ones((h, w))
    for i in range(1, 6):
        bars *= np.clip(np.abs(Z - i * 0.2) / 0.012, 0, 1)
    for yb in (0.35, 0.70, 1.05):
        bars *= np.clip(np.abs(Yy - yb) / 0.012, 0, 1)
    for i in range(6):
        cz = 0.1 + i * 0.2
        r = np.sqrt((Z - cz) ** 2 + (Yy - 0.875) ** 2)
        bars *= np.clip(np.abs(r - 0.06) / 0.008, 0, 1)
    soft = _tile_noise(rng, h, w, (4, 4), 3)
    val = edge * (0.25 + 0.75 * bars) * (0.85 + 0.15 * soft)
    rgb = np.repeat((val * 255.0)[..., None], 3, axis=2)
    return to_rgba(rgb)


# ---------------------------------------------------------------- ภาพ ของใช้
def family_photo(rng, w=200, h=256):
    """รูปครอบครัวในกรอบ (ซีเปีย ไม่ใช่ภาพบุคคลจริง): พ่อแม่และลูก"""
    img = Image.new("RGB", (w, h), (190, 168, 132))
    d = ImageDraw.Draw(img)
    for i, (cx, top, s) in enumerate(((60, 70, 1.0), (140, 78, 0.95), (100, 130, 0.7))):
        d.ellipse([cx - 22 * s, top, cx + 22 * s, top + 50 * s], fill=(92, 70, 52))
        d.rounded_rectangle([cx - 40 * s, top + 52 * s, cx + 40 * s, h], 18, fill=(70 + 20 * i, 58, 46))
    arr = np.asarray(img, float)
    arr *= (0.85 + 0.25 * _tile_noise(rng, h, w, (4, 4), 3))[..., None]
    return to_rgba(arr)


def calendar_thai(rng, w=256, h=330):
    """ปฏิทินแขวนของห้างทอง: หัวแดงตัวทองภาษาไทย ตารางวันที่ ธันวาคม"""
    try:
        from textrender import get_font
        f_big, f_small = get_font(26, bold=True), get_font(15)
    except Exception:
        f_big = f_small = None
    img = Image.new("RGB", (w, h), (178, 34, 38))
    d = ImageDraw.Draw(img)
    d.rectangle([10, 112, w - 10, h - 10], fill=(246, 240, 224))
    if f_big is not None:
        d.text((w // 2, 40), "ห้างทองเยาวราช", font=f_big, fill=(242, 206, 106), anchor="mm")
        d.text((w // 2, 80), "ธันวาคม ๒๕๖๙", font=f_small, fill=(250, 230, 170), anchor="mm")
    for r in range(6):
        for c in range(7):
            x0 = 18 + c * 32
            y0 = 124 + r * 32
            col = (190, 40, 40) if c == 0 else (70, 64, 60)
            d.rectangle([x0 + 8, y0 + 8, x0 + 20, y0 + 18], fill=col)
    arr = np.asarray(img, float)
    arr *= (0.9 + 0.1 * _tile_noise(rng, h, w, (4, 4), 3))[..., None]
    return to_rgba(arr)


def jar_glaze(rng, size=512):
    """โอ่งมังกรเคลือบสีน้ำตาล มีแถบลายมังกรสีเหลืองรอบตัว (u รอบตัว, v จากล่างขึ้นบน)"""
    h = w = size
    yy, xx = grid(h, w)
    u, v = xx / w, yy / h
    base = colorize(_tile_noise(rng, h, w, (4, 4), 4), (74, 40, 22), (120, 66, 34))
    band = (v > 0.35) & (v < 0.75)
    wave = 0.55 + 0.12 * np.sin(u * 2 * np.pi * 3) + 0.04 * np.sin(u * 2 * np.pi * 17)
    body = np.abs(v - wave) < 0.035 + 0.01 * np.sin(u * 2 * np.pi * 40)
    scales = (np.sin(u * 2 * np.pi * 60) * np.sin(v * 2 * np.pi * 40) > 0.3) & body
    cloud = (np.abs(np.sin(u * 2 * np.pi * 7 + v * 9)) < 0.12) & band & ~body
    base[body] = (206, 162, 70)
    base[scales] = (168, 120, 44)
    base[cloud] = (150, 110, 60)
    base *= (0.9 + 0.2 * _tile_noise(rng, h, w, (32, 32), 2))[..., None]
    return to_rgba(base)


def straw(rng, size=256):
    """ดอกหญ้าไม้กวาด"""
    yy, xx = grid(size, size)
    f = _tile_noise(rng, size, size, (2, 128), 2)
    return to_rgba(colorize(f, (128, 96, 54), (206, 174, 112)))


def plastic(rng, color, size=64):
    n = _tile_noise(rng, size, size, (4, 4), 2)
    return to_rgba(np.array(color, float)[None, None, :] * (0.95 + 0.05 * n)[..., None])


# ---------------------------------------------------------------- ภาพถ่ายจริง (ถ้ามี)
# ชื่อไฟล์ใน assets/textures/ -> ชื่อ texture ในเกม (ขนาดจริงที่ภาพ 1 แผ่นครอบคลุม)
PHOTO_NAMES = {
    "teak": "ไม้สัก (0.5 ม.)", "teak_dark": "ไม้สักสีเข้ม (0.5 ม.)", "parquet": "พื้นปาร์เก้ (0.6 ม.)",
    "wall_thai": "ผนังปูนทาสี (2 ม.)", "ceiling_board": "ฝ้าเพดาน (1.2 ม.)", "floral": "ผ้าห่มลายดอก (0.5 ม.)",
    "sheet": "ผ้าปูที่นอน (0.25 ม.)", "plaid": "ผ้าขาวม้า (0.25 ม.)", "tiles": "กระเบื้องผนังห้องน้ำ (1 ม.)",
    "floor_tile": "กระเบื้องพื้นห้องน้ำ (1 ม.)", "jar": "ลายโอ่งมังกร (รอบโอ่ง)",
}


def load_photo_overrides(arrays):
    """ถ้ามีภาพ assets/textures/<ชื่อ>.jpg หรือ .png ให้ใช้ภาพจริงแทน texture ที่สร้างเอง"""
    if not os.path.isdir(PHOTO_DIR):
        return []
    used = []
    for name in list(arrays.keys()):
        for ext in (".jpg", ".jpeg", ".png"):
            path = os.path.join(PHOTO_DIR, name + ext)
            if os.path.exists(path):
                try:
                    img = Image.open(path).convert("RGBA")
                    side = 1024 if max(img.size) >= 1024 else 512
                    img = img.resize((side, side), Image.LANCZOS)
                    arrays[name] = np.asarray(img, dtype=np.uint8)[::-1].copy()
                    used.append(name)
                except Exception as e:
                    print("โหลดภาพ texture ไม่ได้:", path, e)
                break
    return used


def generate_thai(rng):
    t = {}
    t["teak"] = teak(rng)
    t["teak_dark"] = teak(rng, dark=(44, 24, 12), light=(104, 62, 32))
    t["parquet"] = parquet(rng)
    t["wall_thai"] = wall_thai(rng)
    t["ceiling_board"] = ceiling_board(rng)
    t["floral"] = floral(rng)
    t["sheet"] = cotton(rng, (232, 228, 214))
    t["pillowcase"] = cotton(rng, (226, 206, 196))
    t["plaid"] = plaid(rng)
    t["towel"] = cotton(rng, (236, 232, 222), threads=40)
    t["uniform"] = cotton(rng, (40, 44, 60))
    t["blouse"] = cotton(rng, (226, 214, 184))
    t["shirt_blue"] = cotton(rng, (118, 140, 166))
    t["shade"] = cotton(rng, (236, 222, 186), threads=60)
    t["net"] = net(rng)
    t["chalk_body"] = chalk_body(rng)
    t["moon_grille"] = moon_grille(rng)
    t["family"] = family_photo(rng)
    t["calendar_thai"] = calendar_thai(rng)
    t["jar"] = jar_glaze(rng)
    t["straw"] = straw(rng)
    t["thermos"] = floral(rng, 256, base=(196, 52, 48), flower=(246, 236, 220), leaf=(70, 120, 80), center=(240, 200, 80))
    for name, col in (("plastic_white", (232, 234, 236)), ("plastic_blue", (150, 192, 222)),
                      ("plastic_pink", (238, 186, 196)), ("plastic_green", (186, 220, 180)),
                      ("plastic_bin", (82, 134, 160)), ("fridge", (236, 236, 230)),
                      ("aluminium", (190, 194, 198)), ("gold", (206, 160, 62)), ("candle", (244, 238, 220)),
                      ("radio", (92, 96, 100)), ("fan_blue", (120, 176, 196)), ("fan_white", (226, 224, 214))):
        t[name] = plastic(rng, col)
    return t

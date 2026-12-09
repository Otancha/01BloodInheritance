# textures_final.py — texture ของห้องพักพิมพ์ใจ (ฉบับไฟนอล)
# ภาพถ่ายวัสดุจริงอยู่ใน assets/textures/ (floor_tile, wall, wood, fabric_green) ถ้าไม่มีไฟล์จะใช้ลายสำรองที่สร้างด้วยโค้ด
import os
import math
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from textures import fbm, colorize, to_rgba, grid, seg_dist
import textures_thai as TT

HERE = os.path.dirname(os.path.abspath(__file__))


# ═════ [หมวด 7] ลายของห้องฉบับไฟนอล ปฏิทิน นาฬิกา เส้นชอล์ก ═════
def _font(size, bold=False):
    from PIL import ImageFont
    for name in (("Loma-Bold.otf" if bold else "Loma.otf"), "Loma.otf"):
        p = os.path.join(HERE, "fonts", name)
        if os.path.exists(p):
            try:
                return ImageFont.truetype(p, size, layout_engine=ImageFont.Layout.RAQM)
            except Exception:
                return ImageFont.truetype(p, size)
    try:
        from textrender import get_font
        return get_font(size, bold=bold)
    except Exception:
        return ImageFont.load_default()


def pil_rgba(img):
    return np.asarray(img.convert("RGBA"), dtype=np.uint8).copy()


def noise(rng, h, w, cells, octaves=3):
    cells = (max(1, min(cells[0], h)), max(1, min(cells[1], w)))
    return fbm(rng, h, w, cells=cells, octaves=octaves)


# ---------------------------------------------------------------- นาฬิกาแขวนหยุดที่ 18.35 (6:35) กระจกร้าว
def clock_635(rng, size=512):
    img = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    c = size / 2
    d.ellipse([4, 4, size - 4, size - 4], fill=(96, 62, 34, 255))
    d.ellipse([28, 28, size - 28, size - 28], fill=(240, 234, 216, 255))
    f = _font(44, True)
    for h in range(1, 13):
        a = math.radians(h * 30 - 90)
        r = c - 78
        d.text((c + r * math.cos(a), c + r * math.sin(a)), str(h), font=f, fill=(40, 34, 30, 255), anchor="mm")
    for m in range(60):
        a = math.radians(m * 6 - 90)
        r0 = c - 40 if m % 5 else c - 52
        d.line([(c + r0 * math.cos(a), c + r0 * math.sin(a)), (c + (c - 34) * math.cos(a), c + (c - 34) * math.sin(a))],
               fill=(60, 50, 44, 255), width=3 if m % 5 == 0 else 1)
    # 6:35 -> เข็มชั่วโมงอยู่ระหว่าง 6 กับ 7, เข็มนาทีที่ 35
    for ang, ln, wd in ((6 * 30 + 35 * 0.5, 0.45, 12), (35 * 6, 0.68, 7)):
        a = math.radians(ang - 90)
        d.line([(c, c), (c + c * ln * math.cos(a), c + c * ln * math.sin(a))], fill=(20, 18, 16, 255), width=wd)
    d.ellipse([c - 12, c - 12, c + 12, c + 12], fill=(160, 120, 50, 255))
    # รอยร้าวกระจก
    pts = [(c + 40, c - 120)]
    for i in range(7):
        x, y = pts[-1]
        pts.append((x + rng.uniform(-40, 50), y + rng.uniform(25, 55)))
    d.line(pts, fill=(255, 255, 255, 200), width=2)
    d.line([(pts[2][0], pts[2][1]), (pts[2][0] + 90, pts[2][1] - 30), (pts[2][0] + 150, pts[2][1] + 10)], fill=(255, 255, 255, 170), width=2)
    return pil_rgba(img)


# ---------------------------------------------------------------- ปฏิทินห้างทอง พฤศจิกายน 2548 (1 พ.ย. 2548 = วันอังคาร)
def calendar_nov2548(rng, w=420, h=560):
    img = Image.new("RGB", (w, h), (176, 30, 34))
    d = ImageDraw.Draw(img)
    d.rectangle([14, 150, w - 14, h - 14], fill=(248, 243, 228))
    d.text((w // 2, 52), "ห้างทองเยาวราช", font=_font(42, True), fill=(244, 206, 104), anchor="mm")
    d.text((w // 2, 104), "พฤศจิกายน ๒๕๔๘", font=_font(30, True), fill=(252, 236, 186), anchor="mm")
    days = ["อา", "จ", "อ", "พ", "พฤ", "ศ", "ส"]
    cw = (w - 40) / 7
    for i, t in enumerate(days):
        d.text((20 + cw * (i + 0.5), 175), t, font=_font(22, True), fill=(176, 30, 34) if i == 0 else (60, 50, 44), anchor="mm")
    start = 2
    for day in range(1, 31):
        idx = start + day - 1
        r, col = divmod(idx, 7)
        x = 20 + cw * (col + 0.5)
        y = 222 + r * 62
        d.text((x, y), str(day), font=_font(30, True), fill=(176, 30, 34) if col == 0 else (40, 34, 30), anchor="mm")
        if day == 18:
            for k in range(3):
                d.ellipse([x - 26 - k, y - 24 - k, x + 26 + k, y + 24 + k], outline=(200, 20, 20))
            d.text((x, y + 34), "นัดทนาย 9.00", font=_font(15), fill=(200, 20, 20), anchor="mm")
    arr = np.asarray(img, float) * (0.92 + 0.08 * noise(rng, h, w, (6, 6)))[..., None]
    return to_rgba(arr)


# ---------------------------------------------------------------- วิวนอกหน้าต่าง 4 ชั้น
def sky(rng, w=1024, h=512):
    yy, xx = grid(h, w)
    t = yy / h
    top, bot = np.array([6, 10, 26.0]), np.array([34, 48, 82.0])
    rgb = top[None, None] * (1 - t[..., None]) + bot[None, None] * t[..., None]
    stars = rng.random((h, w)) > 0.9985
    rgb[stars & (t < 0.7)] = (220, 226, 240)
    mx, my = w * 0.66, h * 0.30
    r = np.hypot(xx - mx, yy - my)
    glow = np.exp(-(r / 90.0) ** 2) * 120
    rgb += glow[..., None] * np.array([0.8, 0.85, 1.0])
    moon = r < 30
    rgb[moon] = (238, 240, 226)
    shade = moon & (np.hypot(xx - mx - 10, yy - my + 4) < 28)
    rgb[shade] -= 0
    rgb[moon] *= (0.92 + 0.08 * noise(rng, h, w, (40, 40)))[moon][..., None]
    return to_rgba(np.clip(rgb, 0, 255))


def silhouette(rng, w, h, kind):
    yy, xx = grid(h, w)
    u, v = xx / w, yy / h
    a = np.zeros((h, w))
    if kind == "bush":
        top = 0.45 + 0.12 * np.sin(u * 23) + 0.08 * np.sin(u * 51 + 1) + 0.15 * noise(rng, h, w, (2, 24))
        a = (v > top).astype(float)
        col = (14, 22, 16)
    elif kind == "tree":
        trunk = (np.abs(u - 0.42) < 0.03 + 0.02 * v) & (v > 0.55)
        crown = (np.hypot((u - 0.45) / 0.42, (v - 0.32) / 0.30) < 1.0 - 0.25 * noise(rng, h, w, (10, 10), 4))
        branch = (np.abs(v - 0.58 + 0.4 * (u - 0.42)) < 0.012) & (u > 0.42) & (u < 0.7)
        a = (trunk | crown | branch).astype(float)
        lamp_pole = (np.abs(u - 0.86) < 0.006) & (v > 0.35)
        a = np.maximum(a, lamp_pole)
        col = (10, 16, 12)
    else:  # far: กำแพงคฤหาสน์และหลังคาบ้านไกล ๆ
        roof = 0.62 - 0.10 * (np.abs(((u * 3) % 1.0) - 0.5) < 0.25) * (1 - np.abs(((u * 3) % 1.0) - 0.5) * 4)
        a = ((v > roof) | (v > 0.78)).astype(float)
        col = (18, 22, 34)
    rgb = np.zeros((h, w, 3)) + np.array(col, float)
    out = to_rgba(rgb, a * 255)
    if kind == "tree":   # ดวงไฟเสาไฟสวน
        lx, ly = int(w * 0.86), int(h * 0.35)
        yy2, xx2 = grid(h, w)
        g = np.exp(-((xx2 - lx) ** 2 + (yy2 - ly) ** 2) / (2 * 14.0 ** 2))
        out[..., 0] = np.clip(out[..., 0] + g * 250, 0, 255)
        out[..., 1] = np.clip(out[..., 1] + g * 170, 0, 255)
        out[..., 2] = np.clip(out[..., 2] + g * 80, 0, 255)
        out[..., 3] = np.clip(np.maximum(out[..., 3], g * 255), 0, 255)
    return out


# ---------------------------------------------------------------- พรมลายดอกสไตล์เปอร์เซีย (ทั้งผืน 2.0 x 1.4 ม.)
def rug(rng, w=1024, h=716):
    yy, xx = grid(h, w)
    u, v = xx / w, yy / h
    base = np.array([150, 82, 64.0])
    rgb = np.zeros((h, w, 3)) + base
    edge = np.minimum.reduce([u, 1 - u, v * h / w, (1 - v) * h / w])
    border = edge < 0.09
    rgb[border] = (196, 160, 112)
    inner = (edge > 0.03) & (edge < 0.075)
    rgb[inner] = (110, 52, 44)
    cu, cv = (u - 0.5) * w / h, v - 0.5
    med = (np.abs(cu) / 0.42 + np.abs(cv) / 0.30) < 1.0
    rgb[med & ~border] = (176, 120, 80)
    med2 = (np.abs(cu) / 0.30 + np.abs(cv) / 0.20) < 1.0
    rgb[med2] = (92, 110, 74)
    flowers = (np.sin(u * 2 * np.pi * 10) * np.sin(v * 2 * np.pi * 7) > 0.85) & ~border & ~med
    rgb[flowers] = (214, 188, 140)
    rgb *= (0.82 + 0.18 * noise(rng, h, w, (64, 64), 2))[..., None]
    rgb *= (0.9 + 0.1 * noise(rng, h, w, (6, 6)))[..., None]
    return to_rgba(rgb)


# ---------------------------------------------------------------- ภาพวิวในกรอบเหนือหัวเตียง
def painting(rng, w=512, h=360):
    yy, xx = grid(h, w)
    v = yy / h
    rgb = np.zeros((h, w, 3))
    rgb[:] = np.array([200, 186, 150.0]) * (1 - v[..., None]) + np.array([150, 160, 120.0]) * v[..., None]
    hill = v > 0.55 + 0.08 * np.sin(xx / w * 7)
    rgb[hill] = (96, 112, 70)
    river = (np.abs(v - (0.75 + 0.1 * np.sin(xx / w * 5))) < 0.03)
    rgb[river] = (150, 170, 176)
    rgb *= (0.85 + 0.25 * noise(rng, h, w, (24, 24), 3))[..., None]
    return to_rgba(rgb)


# ---------------------------------------------------------------- เทปตำรวจ / ป้ายแฟ้มคดี / จอทีวี
def police_tape(rng, w=1024, h=64):
    img = Image.new("RGB", (w, h), (238, 196, 30))
    d = ImageDraw.Draw(img)
    f = _font(36, True)
    for i in range(3):
        d.text((30 + i * 345, h // 2), "ห้ามเข้า · ตำรวจ", font=f, fill=(20, 20, 20), anchor="lm")
    return pil_rgba(img)


def case_file(rng, w=512, h=400):
    img = Image.new("RGB", (w, h), (206, 170, 112))
    d = ImageDraw.Draw(img)
    d.rectangle([60, 60, w - 60, 200], fill=(240, 232, 210))
    d.text((w // 2, 100), "แฟ้มคดี", font=_font(44, True), fill=(40, 30, 24), anchor="mm")
    d.text((w // 2, 160), "สถานีตำรวจ · 17 พฤศจิกายน 2548", font=_font(24), fill=(60, 50, 40), anchor="mm")
    d.rectangle([w - 160, 250, w - 60, 300], outline=(170, 30, 30), width=4)
    d.text((w - 110, 275), "ลับ", font=_font(30, True), fill=(170, 30, 30), anchor="mm")
    arr = np.asarray(img, float) * (0.9 + 0.1 * noise(rng, h, w, (8, 8)))[..., None]
    return to_rgba(arr)


def tv_screen(rng, w=256, h=192):
    yy, xx = grid(h, w)
    r = np.hypot((xx / w - 0.4) * 1.3, yy / h - 0.3)
    rgb = np.zeros((h, w, 3)) + np.array([22, 26, 28.0])
    rgb += np.exp(-(r / 0.25) ** 2)[..., None] * 40
    return to_rgba(rgb)


def tv_static(rng, w=256, h=192):
    v = rng.random((h, w)) * 200 + 30
    lines = (np.arange(h) % 3 == 0)[:, None]
    v = v * np.where(lines, 0.75, 1.0)
    return to_rgba(np.repeat(v[..., None], 3, 2) * np.array([0.9, 0.95, 1.0]))


# ---------------------------------------------------------------- เส้นชอล์กร่างนอนคว่ำ สูง 1.68 ม. + อักษรเลือด
def body_prone(X, Y):
    def ell(cx, cy, a, b):
        return (np.sqrt(((X - cx) / a) ** 2 + ((Y - cy) / b) ** 2) - 1.0) * min(a, b)

    def cap(a, b, r):
        return seg_dist(X, Y, a[0], a[1], b[0], b[1]) - r

    def smin(a, b, k=0.018):
        hh = np.clip(0.5 + 0.5 * (b - a) / k, 0.0, 1.0)
        return b * (1 - hh) + a * hh - k * hh * (1 - hh)
    parts = [
        ell(0.42, 0.60, 0.115, 0.085),                       # ศีรษะ (หันข้าง)
        cap((0.52, 0.60), (0.60, 0.60), 0.055),
        cap((0.64, 0.40), (0.64, 0.80), 0.052),              # ไหล่กว้างรวม 0.50
        cap((0.70, 0.60), (0.88, 0.60), 0.180),              # อก/ท้อง (ร่างท้วม)
        cap((0.88, 0.60), (1.04, 0.60), 0.170),
        cap((1.12, 0.50), (1.12, 0.70), 0.100),              # สะโพก
        cap((0.64, 0.40), (0.42, 0.30), 0.050),              # แขนขวาเหยียดไปข้างหน้า (เขียนอักษร)
        cap((0.42, 0.30), (0.18, 0.28), 0.040),
        cap((0.18, 0.28), (0.05, 0.28), 0.038),
        cap((0.64, 0.80), (0.86, 0.94), 0.050),              # แขนซ้ายงอ มือกำ (กำเศษกระดุม)
        cap((0.86, 0.94), (0.78, 0.98), 0.040),
        ell(0.74, 0.99, 0.045, 0.040),
        cap((1.15, 0.53), (1.58, 0.45), 0.078),              # ขาขวา
        cap((1.58, 0.45), (1.98, 0.42), 0.052),
        cap((1.98, 0.42), (2.06, 0.42), 0.040),
        cap((1.15, 0.67), (1.56, 0.74), 0.078),              # ขาซ้าย
        cap((1.56, 0.74), (1.96, 0.80), 0.052),
        cap((1.96, 0.80), (2.04, 0.81), 0.040),
    ]
    d = parts[0]
    for p in parts[1:]:
        d = smin(d, p)
    return d


def chalk_prone(rng, w=1024, h=560):
    yy, xx = grid(h, w)
    X, Y = xx / w * TT.BODY_LEN, yy / h * TT.BODY_WID
    d = body_prone(X, Y)
    line = np.abs(d - 0.018) < 0.010
    rough = noise(rng, h, w, (48, 96), 3)
    skip = noise(rng, h, w, (6, 12), 3)
    alpha = np.where(line, 235.0 * np.clip(0.35 + 0.9 * rough, 0, 1) * np.where(skip > 0.3, 1.0, 0.45), 0.0)
    dust = np.clip(0.03 - np.abs(d - 0.018), 0, 0.03) / 0.03 * 40.0 * rough
    return to_rgba(np.full((h, w, 3), 236.0), np.maximum(alpha, dust))


def body_texture(rng, w=1024, h=560):
    """ร่างผู้ตายนอนคว่ำ (ฉากย้อนเหตุการณ์): ใช้ฟังก์ชันระยะ (SDF) ชุดเดียวกับเส้นชอล์ก จึงทับเส้นชอล์กพอดี
    แรเงาให้ดูนูนตามความลึกจากขอบ: ความสว่าง = 0.55 + 0.45 * clip(-d / 0.06)"""
    yy, xx = grid(h, w)
    X, Y = xx / w * TT.BODY_LEN, yy / h * TT.BODY_WID
    d = body_prone(X, Y)
    skin = np.array([170, 124, 96.0]); shirt = np.array([196, 184, 160.0])
    pants = np.array([92, 64, 44.0]); shoe = np.array([30, 24, 20.0])
    rgb = np.zeros((h, w, 3)) + shirt
    rgb[X > 1.06] = pants
    rgb[X > 1.97] = shoe
    head = ((X - 0.42) / 0.12) ** 2 + ((Y - 0.60) / 0.09) ** 2 < 1.0
    hands = (X < 0.14) | (((X - 0.75) / 0.06) ** 2 + ((Y - 0.98) / 0.05) ** 2 < 1.0)
    rgb[head | hands] = skin
    shade = 0.55 + 0.45 * np.clip(-d / 0.06, 0, 1)
    rgb = rgb * 0.62 * (shade * (0.85 + 0.15 * noise(rng, h, w, (24, 48), 3)))[..., None]
    alpha = np.clip(-d / 0.004, 0, 1) * 255
    return to_rgba(rgb, alpha)


def blood_stain(rng, size=512):
    yy, xx = grid(size, size)
    r = np.hypot(xx / size - 0.5, (yy / size - 0.5) * 1.3)
    n = noise(rng, size, size, (6, 6), 4)
    a = np.clip((0.33 + 0.12 * n - r) * 18, 0, 1)
    drops = (rng.random((size, size)) > 0.9993)
    drops = np.asarray(Image.fromarray((drops * 255).astype(np.uint8)).filter(ImageFilter.MaxFilter(9))) > 0
    a = np.maximum(a, drops * (r < 0.48))
    rgb = np.zeros((size, size, 3)) + np.array([58, 10, 8.0])
    rgb *= (0.7 + 0.5 * n)[..., None]
    return to_rgba(rgb, a * 215)


def blood_letter(rng, size=256):
    img = Image.new("L", (size, size), 0)
    d = ImageDraw.Draw(img)
    d.text((size // 2, size // 2 + 10), "พ", font=_font(200, True), fill=255, anchor="mm")
    img = img.filter(ImageFilter.GaussianBlur(2))
    a = np.asarray(img, float)
    n = noise(rng, size, size, (24, 24), 2)
    a = np.clip(a * (0.6 + 0.6 * n), 0, 255)
    return to_rgba(np.zeros((size, size, 3)) + np.array([70, 10, 8.0]), a)


def faded_circle(rng, size=256):
    yy, xx = grid(size, size)
    r = np.hypot(xx / size - 0.5, yy / size - 0.5)
    a = np.clip((0.42 - r) * 12, 0, 1) * 70
    return to_rgba(np.zeros((size, size, 3)) + np.array([250, 244, 226.0]), a)


def moon_grille_north(rng, w=480, h=520):
    """แสงจันทร์ผ่านหน้าต่างเหนือ 1.2 x 1.3 ม.: ซี่ตั้งทุก 0.2 ม. คาน 2 เส้น วงกลม 6 วง"""
    yy, xx = grid(h, w)
    u, v = xx / w, yy / h
    Xm, Ym = u * 1.2, (1.0 - v) * 1.3
    edge = np.clip(np.minimum.reduce([u, 1 - u, v, 1 - v]) * 14.0, 0, 1)
    bars = np.ones((h, w))
    for i in range(1, 6):
        bars *= np.clip(np.abs(Xm - i * 0.2) / 0.012, 0, 1)
    for yb in (0.35, 0.95):
        bars *= np.clip(np.abs(Ym - yb) / 0.012, 0, 1)
    val = edge * (0.2 + 0.8 * bars) * (0.85 + 0.15 * noise(rng, h, w, (4, 4)))
    return to_rgba(np.repeat((val * 255)[..., None], 3, 2))


def generate_final(rng):
    t = {}
    # ลายสำรองเมื่อไม่มีภาพถ่ายจริง
    t["wall"] = TT.wall_thai(rng)
    t["wood"] = TT.teak(rng, dark=(60, 30, 16), light=(128, 72, 38))
    t["fabric_green"] = TT.cotton(rng, (104, 120, 60), threads=120)
    t["clock635"] = clock_635(rng)
    t["calendar2548"] = calendar_nov2548(rng)
    t["sky"] = sky(rng)
    t["bush"] = silhouette(rng, 1024, 256, "bush")
    t["tree"] = silhouette(rng, 1024, 512, "tree")
    t["far"] = silhouette(rng, 1024, 256, "far")
    t["rug2"] = rug(rng)
    t["painting"] = painting(rng)
    t["tape"] = police_tape(rng)
    t["casefile"] = case_file(rng)
    t["tv_screen"] = tv_screen(rng)
    t["tv_static"] = tv_static(rng)
    t["chalk_prone"] = chalk_prone(rng)
    t["body_prone"] = body_texture(rng)
    t["blood"] = blood_stain(rng)
    t["blood_letter"] = blood_letter(rng)
    t["faded"] = faded_circle(rng)
    # เงานุ่มใต้เท้าตัวละคร: ความทึบ = exp(-r^2 / s^2) แบบเกาส์เซียน
    yy, xx = grid(128, 128)
    rr = np.hypot(xx / 128 - 0.5, yy / 128 - 0.5)
    t["foot_shadow"] = to_rgba(np.zeros((128, 128, 3)), 150 * np.exp(-(rr / 0.2) ** 2) * (rr < 0.5))
    t["moon_north"] = moon_grille_north(rng)
    # ภาพตัวละคร (ตัดพื้นหลังแล้ว) สำหรับแผ่นภาพตั้งในห้อง
    for key, fname in (("piya", "piya_silhouette"), ("phum", "phum"), ("ratri", "ratri"), ("bua", "bua"), ("somsak", "somsak")):
        p = os.path.join(HERE, "assets", "portraits", fname + ".png")
        if os.path.exists(p):
            t[key] = np.asarray(Image.open(p).convert("RGBA"), dtype=np.uint8).copy()
        else:
            t[key] = to_rgba(np.zeros((64, 32, 3)) + 30, np.full((64, 32), 200.0))
    return t


CLAMP = {"clock635", "calendar2548", "sky", "bush", "tree", "far", "rug2", "painting", "casefile", "tv_screen",
         "chalk_prone", "body_prone", "blood", "blood_letter", "faded", "foot_shadow", "moon_north", "piya", "phum", "ratri", "bua", "somsak"}

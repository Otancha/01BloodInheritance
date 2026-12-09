# textures.py — สร้าง texture ทั้งหมดของห้องด้วย numpy (ไม่ต้องโหลดไฟล์ภาพ)
# ใช้: numpy array (python_general บทที่ 14), bilinear interpolation (เอกสาร Interpolation)
#      glTexImage2D / gluBuild2DMipmaps, GL_LINEAR (การกรองแบบ bilinear)
#      GL_LINEAR_MIPMAP_LINEAR (trilinear = bilinear 2 ระดับ mipmap แล้วแทรกค่าอีกครั้ง)

import numpy as np
from PIL import Image, ImageDraw, ImageFont
from vecmath import bilinear_upsample

SEED = 1402


# ---------------------------------------------------------------- เครื่องมือพื้นฐาน
# ═════ [หมวด 7] สร้าง texture ด้วย numpy และอัปโหลดเข้า OpenGL ═════
def fbm(rng, h, w, cells=(4, 4), octaves=5, gain=0.5):
    """noise หลายชั้น: สุ่มตารางเล็ก แล้วขยายด้วย bilinear ซ้อนกันหลายความละเอียด"""
    total = np.zeros((h, w))
    amp, norm = 1.0, 0.0
    ch, cw = cells
    for _ in range(octaves):
        if ch > h or cw > w:
            break
        total += amp * bilinear_upsample(rng.random((ch, cw)), h, w)
        norm += amp
        amp *= gain
        ch *= 2
        cw *= 2
    return total / norm


def colorize(v, c0, c1):
    """map ค่า 0..1 เป็นสีระหว่าง c0 กับ c1 (lerp ของสี)"""
    c0 = np.array(c0, dtype=np.float64)
    c1 = np.array(c1, dtype=np.float64)
    return c0 + (c1 - c0) * np.clip(v, 0.0, 1.0)[..., None]


def to_rgba(rgb, alpha=None):
    rgb = np.clip(rgb, 0, 255)
    h, w = rgb.shape[:2]
    out = np.empty((h, w, 4), dtype=np.uint8)
    out[..., :3] = rgb.astype(np.uint8)
    out[..., 3] = 255 if alpha is None else np.clip(alpha, 0, 255).astype(np.uint8)
    return out


def grid(h, w):
    yy, xx = np.mgrid[0:h, 0:w]
    return yy.astype(np.float64), xx.astype(np.float64)


def seg_dist(px, py, ax, ay, bx, by):
    """ระยะจากจุดถึงส่วนของเส้นตรง (ใช้ dot product หาจุดที่ใกล้ที่สุด)"""
    pax, pay = px - ax, py - ay
    bax, bay = bx - ax, by - ay
    t = np.clip((pax * bax + pay * bay) / (bax * bax + bay * bay), 0.0, 1.0)
    dx, dy = pax - bax * t, pay - bay * t
    return np.sqrt(dx * dx + dy * dy)


# ---------------------------------------------------------------- วัสดุไม้
def wood_floor(rng, size=512):
    """พื้นไม้แผ่นยาว 8 แผ่นต่อ texture (texture 1 ชุด = 1.2 ม.)"""
    h = w = size
    yy, xx = grid(h, w)
    pw = w // 8
    idx = (xx // pw).astype(int)
    offsets = rng.integers(0, h, size=8)
    seg = ((yy + offsets[idx]) // (h // 2)).astype(int) % 4
    tone = rng.random((8, 4)) * 0.35 + 0.78
    shade = tone[idx, seg]
    grain = fbm(rng, h, w, cells=(2, 32), octaves=4)
    rings = 0.5 + 0.5 * np.sin((xx / pw) * np.pi * 2.0 * 3.0 + grain * 10.0)
    fine = fbm(rng, h, w, cells=(4, 128), octaves=2)
    v = 0.45 * rings + 0.35 * grain + 0.2 * fine
    rgb = colorize(v, (36, 21, 12), (112, 72, 42)) * shade[..., None]
    gap = ((xx % pw) < 2) | (((yy + offsets[idx]) % (h // 2)) < 2)
    rgb[gap] *= 0.35
    return to_rgba(rgb)


def wood_grain(rng, size=256, dark=(40, 24, 14), light=(104, 66, 38), rings=5.0):
    """เนื้อไม้สำหรับเฟอร์นิเจอร์ (ลายวิ่งตามแนวตั้งของ texture)"""
    h = w = size
    yy, xx = grid(h, w)
    g = fbm(rng, h, w, cells=(2, 16), octaves=4)
    r = 0.5 + 0.5 * np.sin((xx / w) * np.pi * 2.0 * rings + g * 8.0)
    fine = fbm(rng, h, w, cells=(4, 64), octaves=2)
    v = 0.5 * r + 0.3 * g + 0.2 * fine
    return to_rgba(colorize(v, dark, light))


def wood_panel(rng, size=256):
    """บุผนังไม้ส่วนล่าง: 3 ช่องต่อ 1 เมตร มีร่องกรอบ"""
    base = wood_grain(rng, size, dark=(30, 18, 11), light=(86, 54, 31), rings=7.0).astype(np.float64)
    h = w = size
    yy, xx = grid(h, w)
    px = (xx % (w / 3.0)) / (w / 3.0)
    py = yy / h
    groove = (np.abs(px - 0.08) < 0.012) | (np.abs(px - 0.92) < 0.012) | \
             (((np.abs(py - 0.12) < 0.012) | (np.abs(py - 0.86) < 0.012)) & (px > 0.08) & (px < 0.92))
    edge = px < 0.01
    base[..., :3][groove] *= 0.45
    base[..., :3][edge] *= 0.3
    inner = (px > 0.08) & (px < 0.92) & (py > 0.12) & (py < 0.86)
    base[..., :3][inner] *= 1.08
    return to_rgba(base[..., :3])


# ---------------------------------------------------------------- ผนัง เพดาน
def wall_green(rng, size=512):
    h = w = size
    yy, xx = grid(h, w)
    n = fbm(rng, h, w, cells=(8, 8), octaves=5)
    fine = fbm(rng, h, w, cells=(64, 64), octaves=2)
    stripes = 0.5 + 0.5 * np.sin(xx / w * np.pi * 2.0 * 8.0)
    v = 0.55 * n + 0.2 * fine + 0.25 * stripes * 0.4
    return to_rgba(colorize(v, (52, 64, 54), (92, 106, 90)))


def wallpaper_damask(rng, size=512):
    """วอลเปเปอร์ลายดามัสก์เขียวหม่น (ลายซ้ำแบบเพชร + ใบไม้) ซีดตามอายุ"""
    h = w = size
    yy, xx = grid(h, w)
    u, v = (xx / w) * 4.0, (yy / h) * 4.0          # 4 ลายต่อ texture (1 ม.)
    fu, fv = u % 1.0 - 0.5, v % 1.0 - 0.5
    gu, gv = (u + 0.5) % 1.0 - 0.5, (v + 0.5) % 1.0 - 0.5
    def motif(a, b):
        r = np.sqrt(a * a + b * b)
        petal = 0.5 + 0.5 * np.cos(np.arctan2(b, a) * 4.0)
        return ((r < 0.12 + 0.16 * petal) & (r > 0.05)).astype(np.float64)
    m = np.maximum(motif(fu, fv * 0.8), motif(gu, gv * 0.8) * 0.7)
    stripe = (np.abs(fu) < 0.006).astype(np.float64) * 0.5
    n = fbm(rng, h, w, cells=(8, 8), octaves=5)
    base = colorize(n, (50, 62, 52), (78, 92, 78))
    rgb = base * (1.0 + 0.16 * m + 0.08 * stripe)[..., None]
    stain = fbm(rng, h, w, cells=(3, 3), octaves=3)
    rgb *= (0.86 + 0.14 * stain)[..., None]
    return to_rgba(rgb)


def tiles(rng, size=256, n=4, c0=(196, 204, 190), c1=(214, 220, 206), grout=(120, 120, 110)):
    """กระเบื้อง n x n แผ่นต่อ texture"""
    h = w = size
    yy, xx = grid(h, w)
    cell = w / n
    tx, ty = (xx // cell).astype(int), (yy // cell).astype(int)
    var = rng.random((n, n))[ty, tx]
    rgb = colorize(var, c0, c1)
    lu, lv = (xx % cell) / cell, (yy % cell) / cell
    shine = np.exp(-(((lu - 0.3) / 0.25) ** 2 + ((lv - 0.3) / 0.25) ** 2)) * 12.0
    rgb += shine[..., None]
    g = ((xx % cell) < 2) | ((yy % cell) < 2)
    rgb[g] = grout
    dirt = fbm(rng, h, w, cells=(4, 4), octaves=4)
    return to_rgba(rgb * (0.82 + 0.18 * dirt)[..., None])


def ao_blob(size=128):
    """เงาสัมผัสใต้เฟอร์นิเจอร์: ดำ โปร่งใสไล่จากกลางออกขอบ"""
    yy, xx = grid(size, size)
    u, v = xx / (size - 1) * 2 - 1, yy / (size - 1) * 2 - 1
    d = np.maximum(np.abs(u), np.abs(v)) * 0.6 + np.sqrt(u * u + v * v) * 0.4
    a = np.clip(1.0 - d, 0.0, 1.0) ** 1.6 * 200.0
    return to_rgba(np.zeros((size, size, 3)), a)


def moon_patch(size=256):
    """แสงจันทร์ที่ลอดหน้าต่าง: ช่องกระจก 4 ช่องแบ่งด้วยกรอบไม้ ขอบนุ่ม"""
    yy, xx = grid(size, size)
    u, v = xx / size, yy / size
    inside = (u > 0.04) & (u < 0.96) & (v > 0.04) & (v < 0.96)
    mull = (np.abs(u - 0.5) < 0.03) | (np.abs(v - 0.42) < 0.025)
    edge = np.minimum(np.minimum(u, 1 - u), np.minimum(v, 1 - v))
    soft = np.clip(edge / 0.08, 0, 1)
    a = np.where(inside & ~mull, 255.0 * soft, 0.0)
    return to_rgba(np.full((size, size, 3), 255.0), a)


def lace(rng, size=128):
    yy, xx = grid(size, size)
    u, v = xx / size * 6, yy / size * 6
    p = (np.sin(u * np.pi * 2) * np.sin(v * np.pi * 2) > 0.3) | \
        ((u % 1 - 0.5) ** 2 + (v % 1 - 0.5) ** 2 < 0.04)
    rgb = np.full((size, size, 3), 232.0)
    a = np.where(p, 255.0, 60.0)
    return to_rgba(rgb, a)


def plaster(rng, size=256):
    h = w = size
    n = fbm(rng, h, w, cells=(8, 8), octaves=5)
    return to_rgba(colorize(n, (170, 162, 148), (206, 198, 184)))


def grime(rng, size=256):
    """คราบเก่า: texture ชั้นที่สอง (multitexture, GLSL บทที่ 8)"""
    n = fbm(rng, size, size, cells=(3, 3), octaves=5)
    v = 0.45 + 0.55 * n
    g = np.stack([v * 255.0] * 3, axis=-1)
    return to_rgba(g)


# ---------------------------------------------------------------- ผ้า
def fabric(rng, base, size=256, weave=2.0, var=0.15):
    h = w = size
    yy, xx = grid(h, w)
    wv = np.sin(xx * np.pi / weave) * np.sin(yy * np.pi / weave) * 0.06
    n = fbm(rng, h, w, cells=(16, 16), octaves=3) * var
    k = 0.9 + wv + n - var * 0.5
    return to_rgba(np.array(base, dtype=np.float64) * k[..., None])


def curtain(rng, base=(86, 102, 84), size=256):
    h = w = size
    yy, xx = grid(h, w)
    folds = 0.55 + 0.45 * np.sin(xx / w * np.pi * 2.0 * 5.0) ** 2
    cloth = fabric(rng, base, size).astype(np.float64)[..., :3]
    return to_rgba(cloth * folds[..., None])


def rug(rng, size=512):
    """พรมแดงหม่น ขอบลายข้าวหลามตัด มีลวดลายกลาง"""
    h = w = size
    yy, xx = grid(h, w)
    u, v = xx / w, yy / h
    e = np.minimum(np.minimum(u, v), np.minimum(1.0 - u, 1.0 - v))
    red = np.array((104, 28, 26), dtype=np.float64)
    dark = np.array((34, 22, 20), dtype=np.float64)
    cream = np.array((196, 170, 128), dtype=np.float64)
    navy = np.array((30, 34, 52), dtype=np.float64)
    rgb = np.empty((h, w, 3))
    rgb[:] = red
    lattice = np.abs((u * 10.0) % 1.0 - 0.5) + np.abs((v * 10.0) % 1.0 - 0.5) < 0.12
    rgb[lattice] = red * 0.72
    border = e < 0.1
    rgb[border] = dark
    t = np.where(np.minimum(u, 1.0 - u) < np.minimum(v, 1.0 - v), v, u)
    diamond = border & ((np.abs((t * 16.0) % 1.0 - 0.5) * 2.0 + np.abs(e - 0.05) / 0.05) < 0.75)
    rgb[diamond] = cream
    line = (e > 0.1) & (e < 0.113)
    rgb[line] = cream
    m = np.abs(u - 0.5) + np.abs(v - 0.5)
    rgb[m < 0.2] = navy
    rgb[m < 0.1] = cream
    rgb[m < 0.06] = red
    wear = 0.75 + 0.35 * fbm(rng, h, w, cells=(6, 6), octaves=4)
    return to_rgba(rgb * wear[..., None])


# ---------------------------------------------------------------- กระดาษ และของชิ้นเล็ก
def paper(rng, size=256, base=(226, 216, 192)):
    n = fbm(rng, size, size, cells=(16, 16), octaves=3)
    return to_rgba(np.array(base, dtype=np.float64) * (0.9 + 0.12 * n)[..., None])


def solid(rng, color, size=64, var=0.08):
    n = fbm(rng, size, size, cells=(8, 8), octaves=3)
    return to_rgba(np.array(color, dtype=np.float64) * (1.0 - var + 2.0 * var * n)[..., None])


def text_lines_paper(rng, w, h, lines, header_red=False, stamp=False):
    """เอกสารจำลอง: แถบสีเทาแทนบรรทัดตัวอักษร (อ่านเนื้อหาจริงในหน้าดูหลักฐาน)"""
    img = paper(rng, 256).astype(np.float64)[..., :3]
    pil = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8)).resize((w, h))
    d = ImageDraw.Draw(pil)
    y = int(h * 0.12)
    if header_red:
        d.rectangle([int(w * 0.25), y, int(w * 0.75), y + int(h * 0.035)], fill=(120, 40, 34))
        y += int(h * 0.08)
    for i in range(lines):
        lw = rng.uniform(0.55, 0.82)
        d.rectangle([int(w * 0.1), y, int(w * (0.1 + lw)), y + max(2, int(h * 0.012))], fill=(70, 64, 58))
        y += int(h * 0.045)
        if y > h * 0.9:
            break
    if stamp:
        r = int(w * 0.11)
        cx, cy = int(w * 0.72), int(h * 0.82)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], outline=(150, 40, 40), width=4)
    return to_rgba(np.array(pil, dtype=np.float64))


def receipt(rng):
    img = text_lines_paper(rng, 128, 288, 16)
    return img


def photo(rng):
    """ภาพถ่ายคู่: เงาคนสองคนบนพื้นซีเปีย (ไม่ใช่ภาพบุคคลจริง)"""
    h, w = 192, 256
    yy, xx = grid(h, w)
    u, v = xx / w, yy / h
    bg = colorize(0.4 + 0.6 * (1.0 - v), (96, 72, 50), (196, 166, 124))
    sil = np.zeros((h, w), dtype=bool)
    for cx, s in ((0.38, 1.0), (0.62, 0.92)):
        head = (u - cx) ** 2 / 0.0045 + (v - 0.38 / s) ** 2 / 0.012 < 1.0
        body = (u - cx) ** 2 / 0.022 + (v - 0.95) ** 2 / 0.16 < 1.0
        sil |= head | body
    bg[sil] = bg[sil] * 0.35
    frame = (u < 0.05) | (u > 0.95) | (v < 0.06) | (v > 0.94)
    bg[frame] = (236, 230, 214)
    return to_rgba(bg)


def night_window(rng, size=256):
    h = w = size
    yy, xx = grid(h, w)
    u, v = xx / w, yy / h            # v = 0 คือแถวบนของภาพ
    sky = colorize(v, (10, 14, 28), (30, 38, 58))
    hills = 0.55 + 0.25 * bilinear_upsample(rng.random((1, 8)), 1, w)[0] + \
        0.08 * bilinear_upsample(rng.random((1, 32)), 1, w)[0]
    trees = v > hills[None, :]
    sky[trees] = (6, 8, 12)
    stars = (rng.random((h, w)) > 0.9985) & (~trees) & (v < 0.5)
    sky[stars] = (180, 186, 200)
    return to_rgba(sky)


def chalk(rng, size=512):
    """เส้นชอล์กรูปคนนอนบนพื้น (RGBA: โปร่งใสยกเว้นเส้น)"""
    h = w = size
    yy, xx = grid(h, w)
    u, v = xx / w, yy / h
    d = np.sqrt((u - 0.5) ** 2 + (v - 0.13) ** 2) - 0.07
    caps = [((0.5, 0.25), (0.5, 0.55), 0.11),
            ((0.42, 0.28), (0.2, 0.52), 0.04), ((0.58, 0.28), (0.82, 0.18), 0.04),
            ((0.46, 0.58), (0.38, 0.92), 0.05), ((0.54, 0.58), (0.68, 0.9), 0.05)]
    for (ax, ay), (bx, by), r in caps:
        d = np.minimum(d, seg_dist(u, v, ax, ay, bx, by) - r)
    line = np.abs(d) < 0.0055
    rough = fbm(rng, h, w, cells=(32, 32), octaves=2)
    alpha = np.where(line, 200.0 * (0.55 + 0.45 * rough), 0.0)
    rgb = np.full((h, w, 3), 232.0)
    return to_rgba(rgb, alpha)


def marker(num):
    """ป้ายหมายเลขหลักฐานสีเหลือง"""
    img = Image.new("RGB", (128, 96), (222, 178, 36))
    d = ImageDraw.Draw(img)
    text = f"{num:02d}"
    font = None
    try:
        font = ImageFont.load_default(size=64)
    except Exception:
        font = ImageFont.load_default()
    l, t, r, b = d.textbbox((0, 0), text, font=font)
    d.text(((128 - (r - l)) / 2 - l, (96 - (b - t)) / 2 - t), text, font=font, fill=(20, 18, 14))
    d.rectangle([0, 0, 127, 95], outline=(40, 34, 20), width=3)
    return to_rgba(np.array(img, dtype=np.float64))


def print_art(rng):
    h, w = 192, 256
    yy, xx = grid(h, w)
    u, v = xx / w, yy / h
    rgb = colorize(v, (150, 150, 130), (190, 176, 140))
    hill = 0.55 + 0.2 * bilinear_upsample(rng.random((1, 6)), 1, w)[0]
    rgb[v > hill[None, :]] = (76, 88, 64)
    hill2 = 0.72 + 0.12 * bilinear_upsample(rng.random((1, 10)), 1, w)[0]
    rgb[v > hill2[None, :]] = (58, 66, 48)
    n = fbm(rng, h, w, cells=(8, 8), octaves=3)
    return to_rgba(rgb * (0.85 + 0.2 * n)[..., None])


def clock_face(rng, hour=8, minute=0):
    """หน้าปัดนาฬิกา หยุดอยู่ที่ 8:00 (20:00 เวลาเสียชีวิต) — ภาพกลับหัวเพื่อใช้กับ gluDisk"""
    s = 256
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([4, 4, s - 4, s - 4], fill=(226, 216, 190, 255), outline=(60, 44, 30, 255), width=6)
    c = s / 2
    for i in range(12):
        a = np.radians(i * 30)
        r0, r1 = 0.36 * s, 0.44 * s
        d.line([c + r0 * np.sin(a), c - r0 * np.cos(a), c + r1 * np.sin(a), c - r1 * np.cos(a)],
               fill=(40, 30, 22, 255), width=5 if i % 3 == 0 else 3)
    ah = np.radians((hour % 12) * 30 + minute * 0.5)
    am = np.radians(minute * 6)
    d.line([c, c, c + 0.24 * s * np.sin(ah), c - 0.24 * s * np.cos(ah)], fill=(20, 16, 12, 255), width=8)
    d.line([c, c, c + 0.36 * s * np.sin(am), c - 0.36 * s * np.cos(am)], fill=(20, 16, 12, 255), width=5)
    arr = np.array(img)
    return np.ascontiguousarray(np.flipud(arr))


def mirror_reflection(rng):
    """เงาสะท้อนปลอมในกระจก: ผนังเขียว บุไม้ และแสงโคมเป็นดวงเบลอ (ไม่ต้องเรนเดอร์ซ้ำ)"""
    h, w = 256, 192
    yy, xx = grid(h, w)
    u, v = xx / w, yy / h
    rgb = colorize(v, (34, 42, 36), (22, 26, 22))
    rgb[v > 0.62] = (40, 26, 16)
    blob = np.exp(-(((u - 0.18) / 0.12) ** 2 + ((v - 0.58) / 0.1) ** 2))
    rgb += blob[..., None] * np.array((150, 110, 60))
    stripe = 0.5 + 0.5 * np.sin(u * np.pi * 2.0 * 3.0)
    rgb *= (0.92 + 0.08 * stripe)[..., None]
    spots = fbm(rng, h, w, cells=(8, 8), octaves=4)
    edge = np.minimum(np.minimum(u, 1 - u), np.minimum(v, 1 - v))
    rgb *= (0.75 + 0.25 * np.clip(edge * 10, 0, 1) * (0.8 + 0.2 * spots))[..., None]
    return to_rgba(rgb)


def calendar(rng):
    w, h = 160, 220
    img = Image.fromarray(paper(rng, 256)[..., :3]).resize((w, h))
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w, 36], fill=(120, 40, 34))
    for i in range(8):
        x = 10 + i * (w - 20) / 7
        d.line([x, 60, x, h - 14], fill=(110, 100, 88), width=1)
    for j in range(6):
        y = 60 + j * (h - 74) / 5
        d.line([10, y, w - 10, y], fill=(110, 100, 88), width=1)
    cx, cy = 10 + 3.5 * (w - 20) / 7, 60 + 2.5 * (h - 74) / 5
    d.ellipse([cx - 13, cy - 13, cx + 13, cy + 13], outline=(170, 30, 30), width=3)
    return to_rgba(np.array(img, dtype=np.float64))


# ---------------------------------------------------------------- รวมทุก texture
def generate_all():
    """สร้าง texture ทั้งหมดเป็น numpy array (ยังไม่ส่งเข้า OpenGL)"""
    rng = np.random.default_rng(SEED)
    t = {}
    t["white"] = to_rgba(np.full((4, 4, 3), 255.0))
    t["wood_floor"] = wood_floor(rng)
    t["wood_panel"] = wood_panel(rng)
    t["wood_dark"] = wood_grain(rng, dark=(26, 15, 9), light=(70, 42, 24))
    t["wood_mid"] = wood_grain(rng, dark=(44, 26, 15), light=(112, 72, 42))
    t["wood_red"] = wood_grain(rng, dark=(60, 26, 16), light=(128, 64, 40))
    t["wall_green"] = wallpaper_damask(rng)
    t["tiles"] = tiles(rng)
    t["floor_tile"] = tiles(rng, n=8, c0=(150, 140, 120), c1=(176, 164, 140), grout=(70, 64, 56))
    t["ao"] = ao_blob()
    t["moon"] = moon_patch()
    t["lace"] = lace(rng)
    t["plaster"] = plaster(rng)
    t["grime"] = grime(rng)
    t["fabric_bed"] = fabric(rng, (150, 138, 108))
    t["fabric_white"] = fabric(rng, (214, 206, 190), var=0.08)
    t["fabric_green"] = fabric(rng, (84, 100, 82))
    t["fabric_dark"] = fabric(rng, (34, 33, 38))
    t["wicker"] = fabric(rng, (124, 92, 56), weave=4.0, var=0.3)
    t["lampshade"] = fabric(rng, (226, 202, 156), var=0.06)
    t["curtain"] = curtain(rng)
    t["rug"] = rug(rng)
    t["paper"] = paper(rng)
    t["brass"] = solid(rng, (178, 140, 70))
    t["metal_dark"] = solid(rng, (52, 52, 56))
    t["night"] = night_window(rng)
    t["chalk"] = chalk(rng)
    t["print"] = print_art(rng)
    t["clock"] = clock_face(rng)
    t["calendar"] = calendar(rng)
    t["mirror"] = mirror_reflection(rng)
    t["photo"] = photo(rng)
    t["will"] = text_lines_paper(rng, 256, 340, 18, header_red=True, stamp=False)
    t["receipt"] = receipt(rng)
    for n in range(1, 9):
        t[f"marker_{n}"] = marker(n)
    import textures_thai
    t.update(textures_thai.generate_thai(rng))
    import textures_final
    t.update(textures_final.generate_final(rng))
    CLAMPED.update(textures_final.CLAMP)
    import evidence_tex                                  # ภาพหลักฐานสำหรับมุมมองหยิบดูใกล้ ๆ
    t.update(evidence_tex.generate())
    CLAMPED.update(evidence_tex.CLAMP)
    used = textures_thai.load_photo_overrides(t)
    if used:
        print("ใช้ภาพถ่ายจริง:", ", ".join(used))
    return t


# ═════ [หมวด 7] อัปโหลด texture เข้า OpenGL + mipmap ═════
def upload(arr, mipmap=True, clamp=False):
    """ส่ง numpy array เข้า OpenGL เป็น texture"""
    from OpenGL.GL import (glGenTextures, glBindTexture, glTexParameteri, glTexImage2D,
                           GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_TEXTURE_WRAP_T, GL_REPEAT,
                           GL_CLAMP_TO_EDGE, GL_TEXTURE_MAG_FILTER, GL_TEXTURE_MIN_FILTER,
                           GL_LINEAR, GL_LINEAR_MIPMAP_LINEAR, GL_RGBA, GL_UNSIGNED_BYTE,
                           glPixelStorei, GL_UNPACK_ALIGNMENT)
    from OpenGL.GLU import gluBuild2DMipmaps
    arr = np.ascontiguousarray(arr, dtype=np.uint8)
    h, w = arr.shape[:2]
    tex = glGenTextures(1)
    glBindTexture(GL_TEXTURE_2D, tex)
    glPixelStorei(GL_UNPACK_ALIGNMENT, 1)
    wrap = GL_CLAMP_TO_EDGE if clamp else GL_REPEAT
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, wrap)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, wrap)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)          # bilinear
    if mipmap:
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR)  # trilinear
        gluBuild2DMipmaps(GL_TEXTURE_2D, GL_RGBA, w, h, GL_RGBA, GL_UNSIGNED_BYTE, arr)
    else:
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, w, h, 0, GL_RGBA, GL_UNSIGNED_BYTE, arr)
    return tex


CLAMPED = {"chalk", "clock", "photo", "will", "receipt", "calendar", "print", "night", "mirror",
           "ao", "moon", "chalk_body", "moon_grille", "family", "calendar_thai"}


LAST_ARRAYS = {}


def build_all():
    arrays = generate_all()
    LAST_ARRAYS.clear()
    LAST_ARRAYS.update({k: (v.shape[1], v.shape[0]) for k, v in arrays.items() if hasattr(v, "shape")})
    ids = {}
    for name, arr in arrays.items():
        clamp = name in CLAMPED or name.startswith("marker_")
        ids[name] = upload(arr, mipmap=True, clamp=clamp)
    return ids

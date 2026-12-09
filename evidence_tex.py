# evidence_tex.py — ภาพของหลักฐานที่ผู้เล่นหยิบขึ้นมาดูใกล้ ๆ (สร้างด้วย Pillow ทุกภาพ ข้อความเขียนเต็มไม่ใช้คำย่อ)
import os
import numpy as np
from PIL import Image, ImageDraw, ImageFilter
from textures_final import _font, pil_rgba, HERE


# ═════ [หมวด 7] ภาพหลักฐาน: จอโทรศัพท์ ใบเสร็จ จดหมาย ภาพครอบครัว ═════
def phone_lcd(w=256, h=224):
    """จอโทรศัพท์ขาวดำสีเขียวแบบปี 2548: บันทึกการโทร"""
    img = Image.new("RGB", (w, h), (150, 178, 120))
    d = ImageDraw.Draw(img)
    ink = (28, 40, 22)
    d.rectangle([0, 0, w, 30], fill=(40, 58, 30))
    d.text((10, 2), "บันทึกการโทร", font=_font(20, True), fill=(170, 198, 140))
    rows = [("โทรออก", "พีร์", "19.18 นาฬิกา", "2 นาที"), ("สายเข้า", "ทนายสุรชัย", "19.30 นาฬิกา", "3 นาที")]
    y = 40
    for kind, who, t, dur in rows:
        d.text((10, y), f"{kind}  ·  {who}", font=_font(19, True), fill=ink)
        d.text((24, y + 28), f"17/11/2548  {t}  {dur}", font=_font(17), fill=ink)
        y += 70
        d.line([8, y - 10, w - 8, y - 10], fill=(90, 110, 70), width=1)
    d.text((10, h - 34), "เลือก        ออก", font=_font(17), fill=ink)
    arr = np.asarray(img, float)
    yy = np.arange(h)[:, None]
    arr *= (0.94 + 0.06 * (yy % 3 == 0))[..., None]            # เส้นพิกเซลจอ LCD
    return pil_rgba(Image.fromarray(arr.clip(0, 255).astype(np.uint8)))


def cufflink_face(s=256):
    """เศษกระดุมข้อมือทองสลักอักษร ว หักไปครึ่งหนึ่ง (ส่วนที่หักโปร่งใส)"""
    img = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.ellipse([10, 10, s - 10, s - 10], fill=(196, 150, 60, 255))
    d.ellipse([26, 26, s - 26, s - 26], fill=(222, 182, 88, 255), outline=(150, 108, 40, 255), width=4)
    d.text((s // 2 - 6, s // 2 + 6), "ว", font=_font(150, True), fill=(140, 98, 34, 255), anchor="mm")
    arr = np.asarray(img).copy()
    yy, xx = np.mgrid[0:s, 0:s]
    edge = s * 0.62 + 14 * np.sin(yy / 9.0) + 8 * np.sin(yy / 3.7 + 1.0)      # รอยหักขรุขระ
    arr[xx > edge, 3] = 0
    hl = np.clip(1.0 - np.hypot(xx - s * 0.35, yy - s * 0.3) / (s * 0.5), 0, 1)  # แสงสะท้อนโลหะ
    arr[..., :3] = np.clip(arr[..., :3] * (0.8 + 0.45 * hl[..., None]), 0, 255)
    return arr


def paper(w, h, tone=(244, 238, 222)):
    img = Image.new("RGB", (w, h), tone)
    rng = np.random.default_rng(7)
    arr = np.asarray(img, float) * (0.96 + 0.04 * rng.random((h, w, 1)))
    return Image.fromarray(arr.clip(0, 255).astype(np.uint8))


def receipt_doc(w=440, h=760):
    img = paper(w, h, (246, 243, 232))
    d = ImageDraw.Draw(img)
    ink = (40, 34, 30)
    y = 26
    d.text((w // 2, y), "ร้านข้าวต้มปากซอย", font=_font(32, True), fill=ink, anchor="mt"); y += 52
    d.text((w // 2, y), "เปิดทุกวัน 17.00 - 02.00 นาฬิกา", font=_font(18), fill=ink, anchor="mt"); y += 40
    d.line([24, y, w - 24, y], fill=ink, width=2); y += 16
    for a, b in (("วันที่", "17 พฤศจิกายน 2548"), ("โต๊ะ", "3"), ("เวลาสั่งอาหาร", "19.22 นาฬิกา")):
        d.text((30, y), a, font=_font(21), fill=ink)
        d.text((w - 30, y), b, font=_font(21, True), fill=ink, anchor="ra"); y += 36
    d.line([24, y, w - 24, y], fill=ink, width=1); y += 18
    for a, b in (("ข้าวต้มปลา 1 ที่", "45"), ("ผัดผักบุ้งไฟแดง", "40"), ("ไข่เจียวหมูสับ", "35"), ("น้ำเปล่า 1 ขวด", "10")):
        d.text((30, y), a, font=_font(21), fill=ink)
        d.text((w - 30, y), b + " บาท", font=_font(21), fill=ink, anchor="ra"); y += 36
    d.line([24, y, w - 24, y], fill=ink, width=2); y += 16
    d.text((30, y), "รวมทั้งสิ้น", font=_font(24, True), fill=ink)
    d.text((w - 30, y), "130 บาท", font=_font(24, True), fill=ink, anchor="ra"); y += 52
    d.rectangle([24, y - 6, w - 24, y + 44], outline=(150, 30, 25), width=3)
    d.text((w // 2, y + 4), "ชำระเงินแล้ว เวลา 20.02 นาฬิกา", font=_font(23, True), fill=(150, 30, 25), anchor="mt"); y += 80
    d.text((w // 2, y), "ขอบคุณที่อุดหนุน", font=_font(20), fill=ink, anchor="mt")
    # ขอบล่างฉีกแบบหยัก
    arr = pil_rgba(img)
    for x in range(w):
        cut = h - 10 - int(6 * abs(((x // 12) % 2) - (x % 12) / 12.0))
        arr[cut:, x, 3] = 0
    return arr


def resign_doc(w=620, h=820):
    img = paper(w, h, (248, 246, 238))
    d = ImageDraw.Draw(img)
    ink = (34, 40, 70)
    y = 40
    d.text((w - 50, y), "วันที่ 17 พฤศจิกายน 2548", font=_font(21), fill=ink, anchor="ra"); y += 60
    d.text((50, y), "เรื่อง  ขอลาออกจากงาน", font=_font(24, True), fill=ink); y += 44
    d.text((50, y), "เรียน  คุณสมบัติ วัฒนกุล", font=_font(24), fill=ink); y += 64
    body = ["ดิฉัน นางสาวพิมพ์ใจ ทำงานเป็นแม่บ้าน",
            "ของบ้านวัฒนกุลมาเป็นเวลา 5 ปี ขอลาออกจากงาน",
            "ตั้งแต่วันที่ 30 พฤศจิกายน 2548 เป็นต้นไป",
            "เนื่องจากไม่อาจทนอยู่ในสภาพเช่นนี้ได้อีก",
            "",
            "ดิฉันขอบคุณสำหรับทุกอย่างที่ผ่านมา และขอให้ทุกคน",
            "ในบ้านนี้มีความสุข"]
    for line in body:
        d.text((70, y), line, font=_font(22), fill=ink); y += 40
    y += 40
    d.text((w - 70, y), "ขอแสดงความนับถือ", font=_font(22), fill=ink, anchor="ra"); y += 60
    d.text((w - 90, y), "พิมพ์ใจ", font=_font(40), fill=(20, 30, 90), anchor="ra"); y += 56
    d.text((w - 70, y), "(นางสาวพิมพ์ใจ)", font=_font(21), fill=ink, anchor="ra"); y += 70
    d.text((50, y), "* ยังไม่ได้ยื่น พับเก็บไว้ในกระเป๋าเดินทาง", font=_font(18), fill=(150, 30, 25))
    return pil_rgba(img)


def family_portrait(w=600, h=800):
    """ภาพครอบครัวครบรอบ 30 ปีบริษัท ถ่ายเวลา 15.30 นาฬิกา ใช้ภาพตัวละครจริงของเกม + วงขยายกระดุมข้อมือ"""
    img = Image.new("RGB", (w, h), (0, 0, 0))
    yy = np.linspace(0, 1, h)[:, None, None]
    bg = (np.array([120, 92, 62.0]) * (1 - yy) + np.array([60, 42, 28.0]) * yy) * np.ones((h, w, 3))
    img = Image.fromarray(bg.astype(np.uint8))
    d = ImageDraw.Draw(img)
    d.rectangle([40, 40, w - 40, 110], fill=(150, 30, 25))
    d.text((w // 2, 75), "ครบรอบ 30 ปี วัฒนกุลค้าข้าว", font=_font(30, True), fill=(250, 230, 170), anchor="mm")
    pdir = os.path.join(HERE, "assets", "portraits")
    people = (("ratri", 1.60, 130), ("somsak", 1.68, 300), ("phum", 1.78, 470))
    scale = 560 / 1.80
    phum_box = None
    for key, height, cx in people:
        p = os.path.join(pdir, key + ".png")
        if not os.path.exists(p):
            continue
        im = Image.open(p).convert("RGBA")
        ph = int(height * scale)
        pw = int(im.width * ph / im.height)
        im = im.resize((pw, ph), Image.LANCZOS)
        x, y = cx - pw // 2, h - 40 - ph
        img.paste(im, (x, y), im)
        if key == "phum":
            phum_box = (x, y, pw, ph)
    # วงขยายข้อมือของพีรพล
    if phum_box:
        x, y, pw, ph = phum_box
        wx, wy = x + int(pw * 0.24), y + int(ph * 0.47)
        cx, cy, r = 536, 168, 50
        d.line([wx, wy, cx - 30, cy + r - 12], fill=(250, 230, 170), width=2)
        d.ellipse([wx - 14, wy - 14, wx + 14, wy + 14], outline=(250, 230, 170), width=3)
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=(30, 26, 30), outline=(250, 230, 170), width=4)
        d.rectangle([cx - r + 8, cy - 18, cx + r - 8, cy + 18], fill=(236, 232, 224))          # ข้อมือเสื้อเชิ้ต
        for ox in (-19, 19):
            d.ellipse([cx + ox - 13, cy - 13, cx + ox + 13, cy + 13], fill=(214, 170, 70), outline=(140, 98, 34), width=2)
            d.text((cx + ox, cy + 2), "ว", font=_font(20, True), fill=(120, 80, 26), anchor="mm")
        d.text((cx - r - 10, cy - 10), "กระดุมข้อมือทองครบคู่", font=_font(17, True), fill=(250, 230, 170), anchor="rm")
    d.text((w - 54, h - 70), "17 11 2548  15:30", font=_font(26, True), fill=(255, 140, 40), anchor="ra")  # วันที่จากกล้อง
    img = img.filter(ImageFilter.GaussianBlur(0.4))
    return pil_rgba(img)


def generate():
    return {"phone_lcd": phone_lcd(), "cufflink_face": cufflink_face(), "receipt_doc": receipt_doc(),
            "resign_doc": resign_doc(), "family": family_portrait()}


CLAMP = {"phone_lcd", "cufflink_face", "receipt_doc", "resign_doc", "family"}

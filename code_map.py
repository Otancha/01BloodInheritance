# code_map.py — แผนที่โค้ดสำหรับนำเสนอ: บอกว่าแต่ละหมวดของงานอยู่ไฟล์ไหน บรรทัดไหน
# ในโค้ดทุกไฟล์มีป้ายกำกับรูปแบบ   # ═════ [หมวด N] ชื่อหมวด ═════
# โค้ดของหมวดเริ่มที่ป้ายนั้น และจบที่ป้ายถัดไปในไฟล์เดียวกัน (หรือป้าย [จบหมวด])
#
# วิธีใช้ระหว่างนำเสนอ
#   python code_map.py          แสดงตารางทุกหมวด: ไฟล์ บรรทัด จำนวนบรรทัด
#   python code_map.py 9        แสดงโค้ดทั้งหมดของหมวด 9 พร้อมเลขบรรทัด (เปิดโชว์บนจอได้ทันที)
#   python code_map.py --md     เขียนไฟล์ CODE_MAP.md ใหม่

import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MARK = re.compile(r"#\s*═+\s*\[(หมวด (\d+)|จบหมวด)\]\s*(.*?)\s*═*\s*$")

# ชื่อหมวด + คณิตศาสตร์หลักที่ควรพูดตอนนำเสนอ
CATEGORIES = {
    1: ("โครงโปรแกรม OpenGL และ GLUT", "init → ลงทะเบียน callback → glutMainLoop, display list, double buffer"),
    2: ("รับปุ่มคีย์บอร์ดและเมาส์", "callback keyboard / special / mouse / motion, รองรับแป้นภาษาไทย"),
    3: ("กล้อง การเดิน และการชน", "ทิศขวา = forward × up (cross product), gluLookAt, ตรวจชนกล่องขยายด้วยรัศมีผู้เล่น"),
    4: ("เวกเตอร์และการแทรกค่า", "length, normalize, dot, cross, lerp, smoothstep 3t² − 2t³, bilinear"),
    5: ("สร้างรูปทรง 3 มิติ", "ผิวหมุน (lathe), loft, ท่อ, วงแหวน, กล่องลบมุม, ผิวผ้า f(u, v), ซูเปอร์เอลลิปซอยด์"),
    6: ("ห้องและเฟอร์นิเจอร์ขนาดจริง", "ทุกชิ้นหน่วยเมตร, ประกอบจากรูปทรงในหมวด 5, กล่องชนของเฟอร์นิเจอร์"),
    7: ("Texture และวัสดุ", "สร้างลายด้วย numpy (fbm noise, bilinear), ภาพถ่ายวัสดุจริง, mipmap trilinear"),
    8: ("Shader และแสง", "Phong: ambient + diffuse (N·L) + specular (N·H)^n, ลดทอน 1/(c + l·d + q·d²), spotlight, tone mapping, gamma"),
    9: ("เงาตกกระทบ", "planar shadow M = (P·L)I − L Pᵀ, stencil buffer กันเงาซ้อนและเงาออกนอกพื้น"),
    10: ("ลำดับการวาดภาพหนึ่งเฟรม", "พื้น+stencil → ของทึบ → เงา → ของโปร่งใส (alpha blending) → แสงจันทร์ (additive) → HUD"),
    11: ("ของที่ขยับได้และการเลือกวัตถุ", "บานพับ T(p)·R(θ)·T(−p), smoothstep, cos θ = d·v เลือกวัตถุ, ม่านปลิวด้วย shear matrix"),
    12: ("ตัวละครแบบแผ่นภาพหันหากล้อง", "billboard: มุม = atan2(Δx, Δz), alpha test, ความทึบค่อย ๆ เพิ่ม"),
    13: ("มุมมองหยิบหลักฐานและภาพในกล้อง", "Projection·T(0,0,−d)·Rx·Ry, d = r / tan(fov/2), glViewport, glCopyTexImage2D"),
    14: ("ส่วนติดต่อผู้เล่น 2 มิติ", "glOrtho พิกัดจอ, ข้อความไทยเป็น texture, กล่องบทสนทนา เมนู สมุดหลักฐาน"),
    15: ("ลำดับเกม: สรุปคดี ย้อนเหตุการณ์ ตอนจบ", "state ของเกม, กล้องเคลื่อนด้วย p0 + (p1 − p0)·smoothstep(t), โทนซีเปีย"),
    16: ("เนื้อเรื่องและข้อความในเกม", "บทพูด หลักฐาน ไทม์ไลน์ ข้อสรุป ตอนจบ"),
}


def scan():
    """อ่านทุกไฟล์ .py แล้วคืนรายการช่วงโค้ด [(หมวด, ไฟล์, บรรทัดเริ่ม, บรรทัดจบ, หัวข้อย่อย)]"""
    blocks = []
    for name in sorted(os.listdir(HERE)):
        if not name.endswith(".py") or name == "code_map.py":
            continue
        lines = open(os.path.join(HERE, name), encoding="utf-8").read().split("\n")
        marks = []
        for i, line in enumerate(lines):
            m = MARK.search(line)
            if m:
                marks.append((i + 1, int(m.group(2)) if m.group(2) else None, m.group(3)))
        for k, (start, cat, title) in enumerate(marks):
            end = marks[k + 1][0] - 1 if k + 1 < len(marks) else len(lines)
            while end > start and not lines[end - 1].strip():
                end -= 1
            if cat is not None:
                blocks.append((cat, name, start, end, title))
    return blocks


def table(blocks):
    for cat in sorted(CATEGORIES):
        name, math_note = CATEGORIES[cat]
        mine = [b for b in blocks if b[0] == cat]
        total = sum(b[3] - b[2] + 1 for b in mine)
        print(f"\n[หมวด {cat}] {name}  ({total} บรรทัด)")
        print(f"   คณิตศาสตร์: {math_note}")
        for _, f, s, e, title in mine:
            print(f"   {f:18s} บรรทัด {s:4d}-{e:<4d}  {title}")


def show(blocks, cat):
    name, math_note = CATEGORIES[cat]
    print(f"══════ [หมวด {cat}] {name} ══════\nคณิตศาสตร์: {math_note}\n")
    for _, f, s, e, title in [b for b in blocks if b[0] == cat]:
        lines = open(os.path.join(HERE, f), encoding="utf-8").read().split("\n")
        print(f"────── {f}  บรรทัด {s}-{e}  {title}")
        for i in range(s, e + 1):
            print(f"{i:5d} | {lines[i - 1]}")
        print()


def write_md(blocks):
    out = ["# แผนที่โค้ด มรดกเลือด (สำหรับนำเสนอ)", "",
           "ในไฟล์ .py ทุกไฟล์มีป้าย `# ═════ [หมวด N] ... ═════` บอกจุดเริ่มของแต่ละส่วน",
           "รัน `python code_map.py N` เพื่อแสดงโค้ดของหมวด N พร้อมเลขบรรทัดบนจอ", ""]
    for cat in sorted(CATEGORIES):
        name, math_note = CATEGORIES[cat]
        out += [f"## หมวด {cat}: {name}", "", f"คณิตศาสตร์และแนวคิด: {math_note}", "",
                "| ไฟล์ | บรรทัด | ส่วนที่ทำ |", "|---|---|---|"]
        for _, f, s, e, title in [b for b in blocks if b[0] == cat]:
            out.append(f"| {f} | {s}–{e} | {title} |")
        out.append("")
    open(os.path.join(HERE, "CODE_MAP.md"), "w", encoding="utf-8").write("\n".join(out))
    print("เขียน CODE_MAP.md แล้ว")


if __name__ == "__main__":
    b = scan()
    if len(sys.argv) > 1 and sys.argv[1] == "--md":
        write_md(b)
    elif len(sys.argv) > 1 and sys.argv[1].isdigit() and int(sys.argv[1]) in CATEGORIES:
        show(b, int(sys.argv[1]))
    else:
        table(b)
        print("\nพิมพ์ python code_map.py <เลขหมวด> เพื่อดูโค้ดของหมวดนั้น")

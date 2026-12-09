# shapes.py — เครื่องมือสร้างรูปทรงโค้งให้เหมือนของจริง (ทุกอย่างอยู่ในเนื้อหาที่เรียน)
#   lathe   : หมุนเส้นโปรไฟล์รอบแกน y  (Transformation: การหมุนรอบแกน)        -> แก้ว โคม ขวด เสากลึง โอ่ง
#   loft    : ต่อหน้าตัดวงรีหลายชั้นด้วยการประมาณค่าช่วงเชิงเส้น (Interpolation)   -> เสื้อผ้า หมอนข้าง พระพุทธรูป
#   tube    : ท่อกลมระหว่างจุดสองจุด (เวกเตอร์ + cross product สร้างแกนตั้งฉาก)  -> ขาราวตากผ้า เหล็กดัด สายไฟ
#   ring    : ห่วงวงกลม (torus)                                                 -> ตะแกรงพัดลม หูถ้วย พวงมาลัย
#   bbox    : กล่องลบมุม (bevel) ให้ขอบรับแสงเหมือนไม้จริง ไม่ใช่บล็อกเหลี่ยม
#   surface : ผิวโค้งจากตารางจุด P[i][j] (bilinear patch) normal จาก cross product ของอนุพันธ์
# normal ทุกจุด = normalize(cross(dP/du, dP/dv))  (Matrices and vector บทที่ 8)

import math


# ═════ [หมวด 5] เครื่องมือสร้างรูปทรง ═════
def sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def add(a, b):
    return (a[0] + b[0], a[1] + b[1], a[2] + b[2])


def mul(a, k):
    return (a[0] * k, a[1] * k, a[2] * k)


def dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def norm(a):
    l = math.sqrt(dot(a, a))
    return (0.0, 1.0, 0.0) if l < 1e-12 else (a[0] / l, a[1] / l, a[2] / l)


def quad_auto(mb, n, pts, uvs):
    """ใส่สี่เหลี่ยมหนึ่งแผ่น โดยเรียงจุดให้หมุนทวนเข็มเมื่อมองจากด้าน normal"""
    per_vertex = isinstance(n[0], (tuple, list))
    ref = n if not per_vertex else (sum(v[0] for v in n), sum(v[1] for v in n), sum(v[2] for v in n))
    c = cross(sub(pts[1], pts[0]), sub(pts[2], pts[0]))
    if dot(c, c) < 1e-18:
        c = cross(sub(pts[2], pts[0]), sub(pts[3], pts[0]))
    if dot(c, ref) < 0.0:
        pts = pts[::-1]
        uvs = uvs[::-1]
        if per_vertex:
            n = n[::-1]
    mb.quad(n, list(pts), list(uvs))


# ------------------------------------------------------------------ ผิวโค้งทั่วไป
def surface(mb, P, UV, closed_u=False, out=None, sign=1.0):
    """P[i][j]: i = ทิศ u (รอบวง), j = ทิศ v (ตามยาว)
    out(i, j) -> เวกเตอร์ชี้ออก ใช้กลับทิศ normal ให้ถูกด้าน (ถ้าไม่ให้ ใช้ sign)"""
    nI, nJ = len(P), len(P[0])
    N = [[None] * nJ for _ in range(nI)]
    for i in range(nI):
        for j in range(nJ):
            if closed_u:
                du = sub(P[(i + 1) % nI][j], P[(i - 1) % nI][j])
            else:
                du = sub(P[min(i + 1, nI - 1)][j], P[max(i - 1, 0)][j])
            dv = sub(P[i][min(j + 1, nJ - 1)], P[i][max(j - 1, 0)])
            n = cross(du, dv)
            if dot(n, n) < 1e-20:                       # จุดขั้ว: ยืมค่าจากเพื่อนบ้านตามแนว v
                jj = j + 1 if j + 1 < nJ else j - 1
                du = sub(P[(i + 1) % nI][jj], P[(i - 1) % nI][jj]) if closed_u else \
                    sub(P[min(i + 1, nI - 1)][jj], P[max(i - 1, 0)][jj])
                n = cross(du, dv)
            n = norm(mul(n, sign))
            if out is not None and dot(n, out(i, j)) < 0.0:
                n = mul(n, -1.0)
            N[i][j] = n
    last = nI if closed_u else nI - 1
    for i in range(last):
        i2 = (i + 1) % nI
        for j in range(nJ - 1):
            pts = [P[i][j], P[i2][j], P[i2][j + 1], P[i][j + 1]]
            ns = [N[i][j], N[i2][j], N[i2][j + 1], N[i][j + 1]]
            uvs = [UV[i][j], UV[i2][j] if i2 else (UV[i][j][0] + (UV[1][j][0] - UV[0][j][0]), UV[i][j][1]),
                   UV[i2][j + 1] if i2 else (UV[i][j + 1][0] + (UV[1][j + 1][0] - UV[0][j + 1][0]), UV[i][j + 1][1]),
                   UV[i][j + 1]]
            quad_auto(mb, ns, pts, uvs)


# ═════ [หมวด 5] ผิวหมุนรอบแกน (lathe) ═════
def lathe(mb, cx, cy, cz, prof, slices=24, s=1.0, u_rep=1.0, cap_top=False, cap_bot=False):
    """หมุนโปรไฟล์ [(r, y), ...] (จากล่างขึ้นบน) รอบแกนตั้งที่ (cx, cz) เริ่มสูง cy"""
    prof = [(max(r, 1e-4), y) for r, y in prof]
    vs = [0.0]
    for k in range(1, len(prof)):
        vs.append(vs[-1] + math.hypot(prof[k][0] - prof[k - 1][0], prof[k][1] - prof[k - 1][1]))
    P, UV = [], []
    for i in range(slices):
        a = 2.0 * math.pi * i / slices
        c, sn = math.cos(a), math.sin(a)
        P.append([(cx + r * c, cy + y, cz + r * sn) for r, y in prof])
        UV.append([(u_rep * i / slices, v * s) for v in vs])
    surface(mb, P, UV, closed_u=True, sign=-1.0)
    for flag, (r, y), ny in ((cap_bot, prof[0], -1.0), (cap_top, prof[-1], 1.0)):
        if flag and r > 1e-3:
            for i in range(slices):
                a0 = 2.0 * math.pi * i / slices
                a1 = 2.0 * math.pi * (i + 1) / slices
                p0 = (cx + r * math.cos(a0), cy + y, cz + r * math.sin(a0))
                p1 = (cx + r * math.cos(a1), cy + y, cz + r * math.sin(a1))
                pc = (cx, cy + y, cz)
                uv = lambda p: ((p[0] - cx) * s + 0.5, (p[2] - cz) * s + 0.5)
                quad_auto(mb, (0.0, ny, 0.0), [pc, p0, p1, pc], [uv(pc), uv(p0), uv(p1), uv(pc)])


# ═════ [หมวด 5] loft: ต่อหน้าตัดวงรีหลายชั้น ═════
def loft(mb, sections, axis="y", slices=20, s=1.0, folds=None, cap_ends=False):
    """sections = [(ตำแหน่งตามแกน, c1, c2, r1, r2)]  หน้าตัดวงรี
    axis 'y': c1 = x, c2 = z ; axis 'z': c1 = x, c2 = y ; axis 'x': c1 = z, c2 = y
    folds(theta, t) -> ตัวคูณรัศมี (ใช้ทำรอยยับของผ้า)"""
    def to3(a, p, q):
        if axis == "y":
            return (p, a, q)
        if axis == "z":
            return (p, q, a)
        return (a, q, p)
    P, UV, C = [], [], []
    nJ = len(sections)
    for i in range(slices):
        th = 2.0 * math.pi * i / slices
        col, ucol, ccol = [], [], []
        for j, (a, c1, c2, r1, r2) in enumerate(sections):
            k = folds(th, j / max(1, nJ - 1)) if folds else 1.0
            col.append(to3(a, c1 + r1 * k * math.cos(th), c2 + r2 * k * math.sin(th)))
            ccol.append(to3(a, c1, c2))
            ucol.append((i / slices * 2.0 * math.pi * 0.5 * (r1 + r2) * s, a * s))
        P.append(col)
        UV.append(ucol)
        C.append(ccol)
    surface(mb, P, UV, closed_u=True, out=lambda i, j: sub(P[i][j], C[i][j]))
    if cap_ends:
        for j, sg in ((0, -1.0), (nJ - 1, 1.0)):
            c = C[0][j]
            n = to3(sg, 0.0, 0.0)
            for i in range(slices):
                p0, p1 = P[i][j], P[(i + 1) % slices][j]
                quad_auto(mb, n, [c, p0, p1, c], [(0.5, 0.5), (0, 0), (1, 0), (0.5, 0.5)])


# ═════ [หมวด 5] ท่อ และวงแหวน (torus) ═════
def tube(mb, p0, p1, r, sides=10, s=1.0, cap=False):
    """ท่อกลมจาก p0 ถึง p1: แกน a = p1 - p0, แกนตั้งฉาก e1, e2 จาก cross product"""
    a = sub(p1, p0)
    L = math.sqrt(dot(a, a))
    if L < 1e-9:
        return
    d = mul(a, 1.0 / L)
    helper = (0.0, 1.0, 0.0) if abs(d[1]) < 0.9 else (1.0, 0.0, 0.0)
    e1 = norm(cross(d, helper))
    e2 = cross(d, e1)
    P, UV = [], []
    for i in range(sides):
        th = 2.0 * math.pi * i / sides
        off = add(mul(e1, r * math.cos(th)), mul(e2, r * math.sin(th)))
        P.append([add(p0, off), add(p1, off)])
        UV.append([(i / sides, 0.0), (i / sides, L * s)])
    surface(mb, P, UV, closed_u=True, out=lambda i, j: sub(P[i][j], p0 if j == 0 else p1))
    if cap:
        for c, sg in ((p0, -1.0), (p1, 1.0)):
            for i in range(sides):
                q0 = P[i][0 if sg < 0 else 1]
                q1 = P[(i + 1) % sides][0 if sg < 0 else 1]
                quad_auto(mb, mul(d, sg), [c, q0, q1, c], [(0.5, 0.5), (0, 0), (1, 0), (0.5, 0.5)])


def polyline_tube(mb, pts, r, sides=8, s=1.0):
    for a, b in zip(pts[:-1], pts[1:]):
        tube(mb, a, b, r, sides, s)


def ring(mb, center, axis, R, r, seg=36, sides=8, arc=(0.0, 2.0 * math.pi)):
    """ห่วง (torus) รัศมีใหญ่ R รัศมีท่อ r วางตั้งฉากกับแกน axis"""
    d = norm(axis)
    helper = (0.0, 1.0, 0.0) if abs(d[1]) < 0.9 else (1.0, 0.0, 0.0)
    e1 = norm(cross(d, helper))
    e2 = cross(d, e1)
    a0, a1 = arc
    full = abs(a1 - a0 - 2.0 * math.pi) < 1e-6
    n_major = seg if full else seg + 1
    P, UV, Cs = [], [], []
    for j in range(n_major):
        t = a0 + (a1 - a0) * j / seg
        radial = add(mul(e1, math.cos(t)), mul(e2, math.sin(t)))
        cpt = add(center, mul(radial, R))
        row = []
        for i in range(sides):
            ph = 2.0 * math.pi * i / sides
            row.append(add(cpt, add(mul(radial, r * math.cos(ph)), mul(d, r * math.sin(ph)))))
        P.append(row)
        Cs.append(cpt)
    # จัดตาราง: i = รอบท่อ (ปิด), j = ตามวง
    G = [[P[j][i] for j in range(n_major)] for i in range(sides)]
    U = [[(i / sides, j / seg) for j in range(n_major)] for i in range(sides)]
    if full:
        for i in range(sides):
            G[i].append(G[i][0])
            U[i].append((i / sides, 1.0))
        Cs.append(Cs[0])
    surface(mb, G, U, closed_u=True, out=lambda i, j: sub(G[i][j], Cs[j]))


# ------------------------------------------------------------------ กล่องลบมุม
# ═════ [หมวด 5] กล่องลบมุม และผิวผ้า f(u, v) ═════
def bbox(mb, x0, y0, z0, x1, y1, z1, b=0.006, s=1.0):
    """กล่องที่ขอบทุกด้านถูกลบมุมกว้าง b เมตร: 6 หน้า + 12 แถบขอบ + 8 มุม"""
    lo, hi = (x0, y0, z0), (x1, y1, z1)
    b = max(0.0, min(b, 0.45 * min(x1 - x0, y1 - y0, z1 - z0)))
    c = [(lo[i] + hi[i]) * 0.5 for i in range(3)]
    h = [(hi[i] - lo[i]) * 0.5 for i in range(3)]

    def pt(sg, full):
        return tuple(c[i] + sg[i] * (h[i] if i == full else h[i] - b) for i in range(3))

    def uv(p, n):
        ax = max(range(3), key=lambda i: abs(n[i]))
        if ax == 0:
            return (p[2] * s, p[1] * s)
        if ax == 1:
            return (p[0] * s, p[2] * s)
        return (p[0] * s, p[1] * s)

    for k in range(3):
        a, bb = [i for i in range(3) if i != k]
        for sk in (-1, 1):
            pts = []
            for sa, sb in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
                sg = [0, 0, 0]
                sg[k], sg[a], sg[bb] = sk, sa, sb
                pts.append(pt(sg, k))
            n = [0.0, 0.0, 0.0]
            n[k] = float(sk)
            quad_auto(mb, tuple(n), pts, [uv(p, n) for p in pts])
    if b <= 0.0:
        return
    for k1 in range(3):
        for k2 in range(k1 + 1, 3):
            a = 3 - k1 - k2
            for s1 in (-1, 1):
                for s2 in (-1, 1):
                    pts = []
                    for sa, full in ((-1, k1), (1, k1), (1, k2), (-1, k2)):
                        sg = [0, 0, 0]
                        sg[k1], sg[k2], sg[a] = s1, s2, sa
                        pts.append(pt(sg, full))
                    n = [0.0, 0.0, 0.0]
                    n[k1], n[k2] = s1 * 0.7071, s2 * 0.7071
                    quad_auto(mb, tuple(n), pts, [uv(p, n) for p in pts])
    for sx in (-1, 1):
        for sy in (-1, 1):
            for sz in (-1, 1):
                sg = (sx, sy, sz)
                p = [pt(sg, 0), pt(sg, 1), pt(sg, 2)]
                n = (sx * 0.577, sy * 0.577, sz * 0.577)
                quad_auto(mb, n, [p[0], p[1], p[2], p[2]], [uv(q, n) for q in (p[0], p[1], p[2], p[2])])


def patch(mb, f, nu, nv, out, s=1.0):
    """ผิวผ้า: f(u, v) -> จุด 3 มิติ (u, v ในช่วง 0..1)  out(p) -> ทิศที่ normal ควรชี้"""
    P = [[f(i / nu, j / nv) for j in range(nv + 1)] for i in range(nu + 1)]
    UV = [[(0.0, 0.0)] * (nv + 1) for _ in range(nu + 1)]
    for i in range(nu + 1):
        acc = 0.0
        row = []
        for j in range(nv + 1):
            if j:
                d = sub(P[i][j], P[i][j - 1])
                acc += math.sqrt(dot(d, d))
            row.append((0.0, acc * s))
        UV[i] = row
    for j in range(nv + 1):
        acc = 0.0
        for i in range(nu + 1):
            if i:
                d = sub(P[i][j], P[i - 1][j])
                acc += math.sqrt(dot(d, d))
            UV[i][j] = (acc * s, UV[i][j][1])
    surface(mb, P, UV, closed_u=False, out=lambda i, j: out(P[i][j]))


# ═════ [หมวด 5] ซูเปอร์เอลลิปซอยด์ (เบาะ ร่างกาย) ═════
# ------------------------------------------------------------------ ทรงซูเปอร์ควอดริก (เบาะ ร่างกาย)
def _spow(c, e):
    """sign(c) * |c|^e  ฟังก์ชันพื้นฐานของซูเปอร์เอลลิปซอยด์"""
    return math.copysign(abs(c) ** e, c)


def superquadric(mb, center, ax, ay, az, radii, e1=0.3, e2=0.3, nu=28, nv=16, s=1.0):
    """ซูเปอร์เอลลิปซอยด์: p = c + a*X(u,v)*ax + b*Y(v)*ay + c*Z(u,v)*az
    X = spow(cos v, e1) spow(cos u, e2),  Y = spow(sin v, e1),  Z = spow(cos v, e1) spow(sin u, e2)
    e = 1 คือทรงรี  e ใกล้ 0 คือกล่องขอบมน (เบาะโซฟา หมอน)  ax ay az คือแกนท้องถิ่น (เวกเตอร์หนึ่งหน่วย)"""
    a, b, c = radii
    P = []
    for i in range(nu):
        u = -math.pi + 2.0 * math.pi * i / nu
        col = []
        for j in range(nv + 1):
            v = -math.pi / 2 + math.pi * j / nv
            X = _spow(math.cos(v), e1) * _spow(math.cos(u), e2)
            Y = _spow(math.sin(v), e1)
            Z = _spow(math.cos(v), e1) * _spow(math.sin(u), e2)
            col.append(tuple(center[k] + a * X * ax[k] + b * Y * ay[k] + c * Z * az[k] for k in range(3)))
        P.append(col)
    UV = []
    for i in range(nu):
        UV.append([((P[i][j][0] + P[i][j][2]) * s, P[i][j][1] * s) for j in range(nv + 1)])
    surface(mb, P, UV, closed_u=True, out=lambda i, j: sub(P[i][j], center))


def soft_box(mb, x0, y0, z0, x1, y1, z1, e=0.3, s=1.0, nu=28, nv=14):
    """กล่องขอบมนนุ่มแบบเบาะผ้า (ซูเปอร์ควอดริกตามแกนโลก)"""
    superquadric(mb, ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2), (1, 0, 0), (0, 1, 0), (0, 0, 1),
                 ((x1 - x0) / 2, (y1 - y0) / 2, (z1 - z0) / 2), e, e, nu, nv, s)


# ------------------------------------------------------------------ ถาดเปลือกบางมุมมน (ตัวและฝากระเป๋าเดินทาง)
def rounded_rect(x0, z0, x1, z1, r, seg=6):
    """จุดรอบสี่เหลี่ยมมุมมน (ทวนเข็ม) รัศมีมุม r"""
    pts = []
    for cx, cz, a0 in ((x1 - r, z1 - r, 0.0), (x0 + r, z1 - r, 0.5 * math.pi), (x0 + r, z0 + r, math.pi), (x1 - r, z0 + r, 1.5 * math.pi)):
        for k in range(seg + 1):
            a = a0 + 0.5 * math.pi * k / seg
            pts.append((cx + r * math.cos(a), cz + r * math.sin(a)))
    return pts


def tray(outer, inner, x0, z0, x1, z1, y_closed, y_open, r=0.05, t=0.012, rb=0.02, s=1.0):
    """เปลือกบาง ๆ แบบกระเป๋าจริง: ผนังนอก (ขอบล่างมน rb) ขอบปาก ผนังใน และพื้นใน
    y_open คือด้านที่เปิด (ตัวกระเป๋าเปิดด้านบน ฝากระเป๋าเปิดด้านล่าง)"""
    sg = 1.0 if y_open > y_closed else -1.0
    cx, cz = (x0 + x1) / 2, (z0 + z1) / 2
    loop_o = rounded_rect(x0, z0, x1, z1, r)
    loop_rb = rounded_rect(x0 + rb, z0 + rb, x1 - rb, z1 - rb, max(r - rb, 0.005))
    loop_i = rounded_rect(x0 + t, z0 + t, x1 - t, z1 - t, max(r - t, 0.005))
    n = len(loop_o)
    # ผนังนอก: เริ่มจากขอบมนที่ด้านปิด ไล่ขึ้นถึงขอบปาก
    P = [[(loop_rb[i][0], y_closed, loop_rb[i][1]),
          (loop_o[i][0] - (loop_o[i][0] - loop_rb[i][0]) * 0.3, y_closed + sg * rb * 0.3, loop_o[i][1] - (loop_o[i][1] - loop_rb[i][1]) * 0.3),
          (loop_o[i][0], y_closed + sg * rb, loop_o[i][1]),
          (loop_o[i][0], y_open, loop_o[i][1])] for i in range(n)]
    UV = []
    for i in range(n):
        u = i / n * 2.0 * (x1 - x0 + z1 - z0) * s
        UV.append([(u, (p[1] - y_closed) * sg * s) for p in P[i]])
    surface(outer, P, UV, closed_u=True, out=lambda i, j: (P[i][j][0] - cx, (P[i][j][1] - y_closed) * sg * 0.0 - sg * (1.0 if j == 0 else 0.0), P[i][j][2] - cz))
    # หน้าปิด (ก้นกระเป๋า / หลังฝา)
    for i in range(n):
        a, b = loop_rb[i], loop_rb[(i + 1) % n]
        quad_auto(outer, (0.0, -sg, 0.0), [(cx, y_closed, cz), (a[0], y_closed, a[1]), (b[0], y_closed, b[1]), (cx, y_closed, cz)],
                  [(cx * s, cz * s), (a[0] * s, a[1] * s), (b[0] * s, b[1] * s), (cx * s, cz * s)])
    # ขอบปาก
    for i in range(n):
        o0, o1, i0, i1 = loop_o[i], loop_o[(i + 1) % n], loop_i[i], loop_i[(i + 1) % n]
        quad_auto(outer, (0.0, sg, 0.0), [(o0[0], y_open, o0[1]), (o1[0], y_open, o1[1]), (i1[0], y_open, i1[1]), (i0[0], y_open, i0[1])],
                  [(0, 0), (1, 0), (1, 0.1), (0, 0.1)])
    # ผนังในและพื้นใน (ผ้าบุ)
    yf = y_closed + sg * t
    Pi = [[(loop_i[i][0], y_open, loop_i[i][1]), (loop_i[i][0], yf, loop_i[i][1])] for i in range(n)]
    UVi = [[(i / n * 4.0, 0.0), (i / n * 4.0, abs(y_open - yf) * 4.0)] for i in range(n)]
    surface(inner, Pi, UVi, closed_u=True, out=lambda i, j: (cx - Pi[i][j][0], 0.0, cz - Pi[i][j][2]))
    for i in range(n):
        a, b = loop_i[i], loop_i[(i + 1) % n]
        quad_auto(inner, (0.0, sg, 0.0), [(cx, yf, cz), (a[0], yf, a[1]), (b[0], yf, b[1]), (cx, yf, cz)],
                  [(cx * 4, cz * 4), (a[0] * 4, a[1] * 4), (b[0] * 4, b[1] * 4), (cx * 4, cz * 4)])

# camera.py — กล้องมุมมองบุคคลที่หนึ่ง + การเดิน + การชน
# ใช้: เวกเตอร์หนึ่งหน่วย (normalize) ให้เดินเฉียงไม่เร็วกว่าเดินตรง
#      ผลคูณไขว้ (cross) หาทิศขวาของกล้องสำหรับปุ่ม A/D
#      gluLookAt สร้างเมตริกซ์มุมมอง

import math
from OpenGL.GLU import gluLookAt
from vecmath import vec3, normalize, cross, length

# ═════ [หมวด 3] กล้องบุคคลที่หนึ่ง การเดิน การชน ═════
UP = vec3(0.0, 1.0, 0.0)
from room import RW as ROOM_W, RD as ROOM_D     # ขนาดห้อง (เมตร) ตามแปลน


class Camera:
    EYE = 1.6        # ความสูงสายตา (ม.)
    SPEED = 1.6      # ความเร็วเดิน (ม./วินาที)
    RADIUS = 0.22    # รัศมีตัวผู้เล่นสำหรับการชน

    def __init__(self, x, z, yaw=0.0, pitch=0.0):
        self.pos = vec3(x, self.EYE, z)
        self.yaw = yaw          # องศา, 0 = มองไปทาง -z (ทิศเหนือของแปลน)
        self.pitch = pitch      # องศา, + = เงยขึ้น
        self.walk_time = 0.0

    def forward(self):
        """ทิศที่มอง (เวกเตอร์หนึ่งหน่วย)"""
        y = math.radians(self.yaw)
        p = math.radians(self.pitch)
        return vec3(math.sin(y) * math.cos(p), math.sin(p), -math.cos(y) * math.cos(p))

    def flat_forward(self):
        y = math.radians(self.yaw)
        return vec3(math.sin(y), 0.0, -math.cos(y))

    def right(self):
        """ทิศขวา = forward × up"""
        return normalize(cross(self.flat_forward(), UP))

    def look(self, dyaw, dpitch):
        self.yaw = (self.yaw + dyaw) % 360.0
        self.pitch = max(-80.0, min(80.0, self.pitch + dpitch))   # จำกัดก้มเงย ±80°

    def eye(self):
        bob = math.sin(self.walk_time * 7.0) * 0.012
        return vec3(self.pos[0], self.EYE + bob, self.pos[2])

    def apply(self):
        e = self.eye()
        c = e + self.forward()
        gluLookAt(e[0], e[1], e[2], c[0], c[1], c[2], 0.0, 1.0, 0.0)

    def blocked(self, x, z, colliders):
        r = self.RADIUS
        if x < r or x > ROOM_W - r or z < r or z > ROOM_D - r:
            return True
        for (x0, z0, x1, z1) in colliders:
            if x0 - r < x < x1 + r and z0 - r < z < z1 + r:
                return True
        return False

    def move(self, fwd, side, dt, colliders):
        d = self.flat_forward() * fwd + self.right() * side
        if length(d) < 1e-6:
            return False
        step = normalize(d) * (self.SPEED * dt)
        nx = self.pos[0] + step[0]
        if not self.blocked(nx, self.pos[2], colliders):
            self.pos[0] = nx
        nz = self.pos[2] + step[2]
        if not self.blocked(self.pos[0], nz, colliders):
            self.pos[2] = nz
        self.walk_time += dt
        return True

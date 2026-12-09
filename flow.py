# flow.py — ลำดับเกม: บทสนทนาพร้อมภาพตัวละคร สมุดหลักฐาน การชี้ตัวคนร้าย ฉากย้อนเหตุการณ์ และตอนจบ 3 แบบ
# การเคลื่อนกล้องในฉากย้อนเหตุการณ์: p(t) = p0 + (p1 - p0) * smoothstep(t)  (เอกสาร Interpolation)

import math
import os
import time
import story
import ui
from OpenGL.GL import *
from inspect_view import INSPECT, Inspector
from textrender import TextTexture
from ui import Menu, GOLD, CREAM, DIM
from vecmath import smoothstep

HERE = os.path.dirname(os.path.abspath(__file__))
PORTRAIT_FILES = {"somsak": "somsak", "phum": "phum", "ratri": "ratri", "bua": "bua", "piya": "piya_silhouette"}


# ═════ [หมวด 15] บทสนทนาและสถานะเกม ═════
def portrait_for(entry):
    """เลือกภาพตัวละครจากชื่อผู้พูด หรือจากช่องที่ 3 ของบท (ถ้าระบุ)"""
    if len(entry) > 2:
        return entry[2]
    spk = entry[0] or ""
    if spk == story.P:
        return "piya"
    for word, key in (("พีรพล", "phum"), ("ราตรี", "ratri"), ("พิมพ์ใจ", "bua"), ("สมบัติ", "somsak")):
        if word in spk:
            return key
    return None


def look_yaw(x, z, lx, lz):
    """มุมหันซ้ายขวา: yaw = atan2(dx, -dz)  (yaw 0 คือมองไปทิศ -z)"""
    return math.degrees(math.atan2(lx - x, -(lz - z)))


class FlowMixin:
    # ------------------------------------------------------------ สถานะเริ่มต้นของลำดับเกม
    def init_flow(self):
        self.portraits = {}
        for key, fname in PORTRAIT_FILES.items():
            p = os.path.join(HERE, "assets", "portraits", fname + ".png")
            if os.path.exists(p):
                self.portraits[key] = ui.load_image(p)
        self.dialog = []
        self.dialog_done = None
        self.menu = None
        self.notebook = False
        self.nb_page = 0
        self.nb_rects = []
        self.fb = None              # สถานะฉากย้อนเหตุการณ์
        self.inspect = None         # มุมมองหยิบของดูใกล้ ๆ
        self.inspector = Inspector(self.quadric)
        self.capturing = False
        self.accused = None
        self.wrong = 0              # จำนวนครั้งที่ชี้ตัวหรือยื่นหลักฐานผิด
        self.play_start = time.perf_counter()
        self.play_time = 0.0

    def past_view(self):
        """กำลังแสดงภาพในอดีต (ฉากย้อนเหตุการณ์ หรือถ่ายภาพจากกล้องของพิมพ์ใจ): ซ่อนของที่ตำรวจทำภายหลัง"""
        return self.fb is not None or getattr(self, "capturing", False)

    def busy(self):
        """ช่วงที่ผู้เล่นเดินไม่ได้: อ่านบท เปิดเมนู เปิดสมุด หรืออยู่ในฉากย้อนเหตุการณ์"""
        return (bool(self.dialog) or self.menu is not None or self.notebook or self.fb is not None
                or self.inspect is not None)

    # ------------------------------------------------------------ บทสนทนา
    def say(self, lines, then=None):
        self.dialog = list(lines)
        self.dialog_done = then
        if not self.dialog and then:
            self.dialog_done = None
            then()

    def advance(self):
        if self.dialog:
            self.dialog.pop(0)
        if not self.dialog and self.dialog_done:
            cb, self.dialog_done = self.dialog_done, None
            cb()

    # ═════ [หมวด 13] เปิดปิดและวาดมุมมองหยิบหลักฐาน + ถ่ายภาพห้อง ═════
    # ------------------------------------------------------------ หยิบหลักฐานขึ้นมาดู
    def open_inspect(self, key):
        items = INSPECT.get(key)
        if not items:
            return
        self.inspect = {"key": key, "items": items, "i": 0, "yaw": items[0][4] if items[0][0] == "3d" else 0.0,
                        "pitch": 12.0, "auto": True, "drag": None}

    def inspect_switch(self, d):
        ins = self.inspect
        ins["i"] = (ins["i"] + d) % len(ins["items"])
        it = ins["items"][ins["i"]]
        ins["yaw"], ins["pitch"], ins["auto"] = (it[4] if it[0] == "3d" else 0.0), 12.0, True

    def close_inspect(self):
        self.inspect = None

    def inspect_item(self):
        return self.inspect["items"][self.inspect["i"]] if self.inspect else None

    def update_inspect(self, dt):
        if self.inspect and self.inspect["auto"]:
            self.inspect["yaw"] += 14.0 * dt           # หมุนช้า ๆ เองจนกว่าผู้เล่นจะลากเมาส์

    def draw_inspect_3d(self, now):
        it = self.inspect_item()
        if not it or it[0] != "3d":
            return
        # พื้นหลังมืดลง แล้ววาดของชิ้นนั้นทับ
        glMatrixMode(GL_PROJECTION)
        glLoadIdentity()
        glOrtho(0, self.w, self.h, 0, -1, 1)
        glMatrixMode(GL_MODELVIEW)
        glLoadIdentity()
        glDisable(GL_DEPTH_TEST)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        ui.dim_screen(self.w, self.h, 0.78, (0.03, 0.025, 0.02))
        glDisable(GL_BLEND)
        glEnable(GL_DEPTH_TEST)
        self.inspector.draw(self.renderer, self.w, self.h, it, self.inspect["yaw"], self.inspect["pitch"], now)
        self.apply_light("bed")

    def draw_inspect_hud(self):
        it = self.inspect_item()
        W, H = self.w, self.h
        if it[0] == "2d":
            ui.dim_screen(W, H, 0.82, (0.03, 0.025, 0.02))
            names = it[1]
            box_w, box_h = W - 160, H - 300
            gap = 40
            sizes = []
            for n in names:
                tw, th = self.tex_size.get(n, (4, 3))
                sizes.append(tw / th)
            hh = min(box_h, (box_w - gap * (len(names) - 1)) / sum(sizes))
            x = (W - (sum(sizes) * hh + gap * (len(names) - 1))) / 2
            for n, asp in zip(names, sizes):
                tt = TextTexture(self.tex[n], 1, 1)
                v0, v1 = (1.0, 0.0) if n == "cam_photo" else (0.0, 1.0)     # ภาพที่คัดลอกจากจอ แถวล่างอยู่ก่อน
                ui.rect(x - 6, 86 - 6, asp * hh + 12, hh + 12, (0.0, 0.0, 0.0, 0.5))
                ui.image(tt, x, 86, asp * hh, hh, v0, v1)
                x += asp * hh + gap
        ui.text(it[3] if it[0] == "3d" else it[2], W / 2, 24, 24, GOLD, center=True)
        n = len(self.inspect["items"])
        hint = ("ลากเมาส์เพื่อหมุนดูรอบด้าน · " if it[0] == "3d" else "") + \
               (f"ชิ้นที่ {self.inspect['i'] + 1} จาก {n} · A / D เปลี่ยนชิ้น · " if n > 1 else "") + \
               ("อ่านบทให้จบก่อน แล้วกด E เพื่อวางคืน" if self.dialog else "กด E เพื่อวางคืน")
        ui.text(hint, W / 2, 58, 17, DIM, center=True)

    # ------------------------------------------------------------ ภาพในกล้องของพิมพ์ใจ: เรนเดอร์ห้องจริงในสภาพเวลา 18.50 นาฬิกา
    # ═════ [หมวด 13] ถ่ายภาพห้องจริงลงจอกล้อง (glCopyTexImage2D) ═════
    def capture_photo(self):
        cam, sc = self.camera, self.scene
        saved = (cam.pos[0], cam.pos[2], cam.yaw, cam.pitch, self.w, self.h, self.flash_on, sc.actors, dict(self.lights))
        self.capturing = True
        x, z, lx, lz = 2.35, 1.55, 1.55, 0.45
        cam.pos[0], cam.pos[2] = x, z
        cam.yaw = math.degrees(math.atan2(lx - x, -(lz - z)))
        cam.pitch = -28.0
        sc.actors = {}
        self.flash_on = True                         # แฟลชของกล้อง = สปอตไลต์จากตำแหน่งตา
        if not self.lights["ceil"]:
            self.toggle_light("ceil")
        PW, PH = 640, 480
        if saved[4] < PW or saved[5] < PH:              # หน้าต่างเล็กกว่าภาพ: ย่อภาพตามสัดส่วน 4:3
            k = min(saved[4] / PW, saved[5] / PH)
            PW, PH = max(int(PW * k), 64), max(int(PH * k), 48)
        self.w, self.h = PW, PH
        self.render()
        glMatrixMode(GL_PROJECTION)
        glLoadIdentity()
        glOrtho(0, PW, PH, 0, -1, 1)
        glMatrixMode(GL_MODELVIEW)
        glLoadIdentity()
        glDisable(GL_DEPTH_TEST)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        ui.text("17/11/2548  18:50", PW - 24, PH - 56, 30, (255, 150, 40, 255), right=True)
        glDisable(GL_BLEND)
        glEnable(GL_DEPTH_TEST)
        tex = glGenTextures(1)
        glBindTexture(GL_TEXTURE_2D, tex)
        glCopyTexImage2D(GL_TEXTURE_2D, 0, GL_RGB, 0, 0, PW, PH, 0)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)
        self.tex["cam_photo"] = tex
        self.tex_size["cam_photo"] = (PW, PH)
        (cam.pos[0], cam.pos[2], cam.yaw, cam.pitch, self.w, self.h, self.flash_on, sc.actors, lights) = saved
        for k, on in lights.items():
            if self.lights[k] != on:
                self.toggle_light(k)
        self.capturing = False

    # ═════ [หมวด 15] สรุปคดี ข้อสรุป ฉากย้อนเหตุการณ์ ตอนจบ ═════
    # ------------------------------------------------------------ คุยกับปิยะ / เปิดการสรุปคดี
    def talk_piya(self):
        n = len(self.found)
        missing = [line for key, line in story.MISSING_HINTS if key not in self.found]
        if n >= story.ACCUSE_MIN:
            extra = [missing[0]] if missing else []
            self.say(extra + [story.PIYA_NOTEBOOK] + story.PIYA_READY, then=self.ask_ready)
        else:
            self.say([(story.P, f"ตอนนี้เจอหลักฐานแล้ว {n} จาก {story.TOTAL_EVIDENCE} จุดครับ"),
                      missing[self.piya_talks % len(missing)] if missing else story.PIYA_HINTS[0],
                      story.PIYA_NOT_YET])
            self.piya_talks += 1

    def deductions(self):
        """ข้อสรุปที่ปลดล็อกแล้ว: ทุกหลักฐานที่ต้องใช้ถูกพบครบ (เซตย่อย)"""
        out = {}
        for who, rules in story.DEDUCTIONS.items():
            out[who] = [text for need, text in rules if set(need) <= self.found]
        return out

    def deduction_count(self):
        return sum(len(v) for v in self.deductions().values())

    def ask_ready(self):
        self.menu = Menu("พร้อมสรุปคดีหรือยัง", [
            {"label": "สรุปคดีเลย", "desc": "ชี้ตัวคนร้ายและยื่นหลักฐาน", "cb": self.open_suspects},
            {"label": "ขอสำรวจห้องต่ออีกหน่อย", "desc": "กลับมาคุยกับปิยะได้ทุกเมื่อ", "cb": self.close_menu},
        ], subtitle=f"หลักฐานที่พบ {len(self.found)} จาก {story.TOTAL_EVIDENCE} จุด", on_back=self.close_menu)

    def close_menu(self):
        self.menu = None

    def open_suspects(self):
        opts = []
        for s in story.SUSPECTS:
            opts.append({"label": s["name"], "desc": s["role"], "said": s["said"], "portrait": s["key"],
                         "cb": (lambda k=s["key"]: self.open_evidence(k))})
        self.menu = Menu("ใครคือคนร้าย", opts, layout="cards",
                         subtitle="เลือกผู้ต้องสงสัย 1 คน แล้วยื่นหลักฐานที่ขัดกับคำให้การของเขา", on_back=self.close_menu)

    def open_evidence(self, suspect):
        self.accused = suspect
        opts = []
        for key, ev in sorted(story.EVIDENCE.items(), key=lambda kv: kv[1]["num"]):
            if key in self.found:
                opts.append({"label": f"{ev['num']}. {ev['name']}", "desc": ev["note"], "cb": (lambda k=key: self.present(k))})
        opts.append({"label": "ย้อนกลับไปเลือกผู้ต้องสงสัย", "desc": "", "cb": self.open_suspects})
        name = story.SUSPECT_LABEL[suspect]
        said = next(s["said"] for s in story.SUSPECTS if s["key"] == suspect)
        self.menu = Menu(f"แย้ง! ยื่นหลักฐานที่ขัดกับคำให้การของ{name}", opts, layout="list",
                         subtitle=f"\"{said}\"", on_back=self.open_suspects)
        self.menu.portrait = suspect

    def present(self, ev_key):
        self.menu = None
        if self.accused == story.KILLER and ev_key in story.DECISIVE:
            self.say(story.OBJECTION[ev_key] + story.CONFESSION, then=self.start_flashback)
        elif self.accused == story.KILLER:
            self.wrong += 1
            self.say(story.DENIAL, then=lambda: self.show_ending("unproven"))
        else:
            self.wrong += 1
            self.say(story.SCAPEGOAT[self.accused] + story.SCAPEGOAT_EPILOGUE, then=lambda: self.show_ending("scapegoat"))

    # ------------------------------------------------------------ ฉากย้อนเหตุการณ์ (ซีเปีย + ตัวละครปรากฏในห้อง)
    # ═════ [หมวด 15] ฉากย้อนเหตุการณ์: กล้องเคลื่อนเอง ซีเปีย ═════
    def start_flashback(self):
        cam = self.camera
        self.saved_lights = dict(self.lights)
        for k, on in (("ceil", False), ("bed", True), ("floor", True)):
            if self.lights[k] != on:
                self.toggle_light(k)
        self.flash_on = False
        self.scene.actors = {"piya": [self.scene.piya_pos[0], self.scene.piya_pos[1], 1.0]}
        self.fb = {"i": -1, "t": 0.0, "dur": 1.8, "from": None, "to": None, "sepia": 0.0, "done": False}
        self.next_beat()

    def next_beat(self):
        fb = self.fb
        fb["i"] += 1
        if fb["i"] >= len(story.FLASHBACK):
            fb["done"] = True
            self.show_ending("good")
            return
        beat = story.FLASHBACK[fb["i"]]
        x, z, lx, lz, pitch = beat["cam"]
        cam = self.camera
        fb["from"] = (cam.pos[0], cam.pos[2], cam.yaw, cam.pitch)
        fb["to"] = (x, z, look_yaw(x, z, lx, lz), pitch)
        fb["t"] = 0.0
        # ตัวละครในช่วงนี้: ตัวที่ยังไม่อยู่ในฉากเริ่มที่ตำแหน่งใหม่ (ความทึบ 0) แล้วค่อย ๆ ปรากฏ
        fb["targets"] = {}
        for key, (ax, az) in beat["actors"].items():
            if key not in self.scene.actors or self.scene.actors[key][2] < 0.02:
                self.scene.actors[key] = [ax, az, 0.0]
            fb["targets"][key] = (ax, az, 1.0)
        for key, v in self.scene.actors.items():
            if key not in fb["targets"]:
                fb["targets"][key] = (v[0], v[1], 0.0)          # ตัวที่ไม่อยู่ในช่วงนี้ค่อย ๆ จางหาย
        self.say(beat["lines"], then=self.next_beat)

    def update_flashback(self, dt):
        fb = self.fb
        fb["sepia"] = min(0.8, fb["sepia"] + dt * 0.8)          # เหลือสีจริงไว้ 20 เปอร์เซ็นต์ ให้เลือดและผิวยังอ่านออก
        self.renderer.sepia = fb["sepia"]
        if fb["done"]:
            return
        fb["t"] = min(1.0, fb["t"] + dt / fb["dur"])
        e = smoothstep(0.0, 1.0, fb["t"])
        (x0, z0, y0, p0), (x1, z1, y1, p1) = fb["from"], fb["to"]
        dy = (y1 - y0 + 180.0) % 360.0 - 180.0             # หมุนทางที่สั้นที่สุด
        cam = self.camera
        cam.pos[0] = x0 + (x1 - x0) * e
        cam.pos[2] = z0 + (z1 - z0) * e
        cam.yaw = y0 + dy * e
        cam.pitch = p0 + (p1 - p0) * e
        for key, (tx, tz, ta) in fb["targets"].items():
            a = self.scene.actors[key]
            k = min(1.0, dt * 3.0)
            a[0] += (tx - a[0]) * k
            a[1] += (tz - a[1]) * k
            a[2] += max(-dt * 1.2, min(dt * 1.2, ta - a[2]))

    # ------------------------------------------------------------ ตอนจบ
    # ═════ [หมวด 15] ตอนจบ หยุดเกม เริ่มใหม่ ═════
    def show_ending(self, kind):
        self.play_time = time.perf_counter() - self.play_start
        title, sub = story.ENDINGS[kind]
        if kind == "good":
            opts = [{"label": "เล่นอีกครั้ง", "cb": self.reset_game}, {"label": "ออกจากเกม", "cb": self.quit}]
        elif kind == "unproven":
            opts = [{"label": "ยื่นหลักฐานใหม่", "cb": lambda: self.open_evidence(story.KILLER)},
                    {"label": "กลับไปสำรวจห้อง", "cb": self.close_menu},
                    {"label": "เริ่มใหม่ทั้งหมด", "cb": self.reset_game}]
        else:
            opts = [{"label": "ชี้ตัวใหม่", "cb": self.open_suspects},
                    {"label": "กลับไปสำรวจห้อง", "cb": self.close_menu},
                    {"label": "เริ่มใหม่ทั้งหมด", "cb": self.reset_game}]
        self.menu = Menu(title, opts, layout="ending", subtitle=sub, ending=kind)

    def quit(self):
        os._exit(0)

    def pause(self):
        if self.menu is not None or self.fb is not None:
            return
        self.menu = Menu("หยุดเกมชั่วคราว", [
            {"label": "เล่นต่อ", "cb": self.close_menu},
            {"label": "เริ่มใหม่ทั้งหมด", "cb": self.reset_game},
            {"label": "ออกจากเกม", "cb": self.quit}], on_back=self.close_menu)

    def reset_game(self):
        self.menu = None
        self.notebook = False
        self.fb = None
        self.renderer.sepia = 0.0
        self.found = set()
        self.inspect = None
        self.piya_talks = 0
        self.accused = None
        self.wrong = 0
        sc = self.scene
        for a in sc.anims:
            a.t = a.target = 0.0
        sc.fan_on, sc.fan_speed, sc.tv_on, sc.seen_window = False, 0.0, False, False
        sc.actors = {"piya": [sc.piya_pos[0], sc.piya_pos[1], 1.0]}
        for k, on in (("bed", True), ("floor", True), ("ceil", False)):
            self.lights[k] = on
            self.apply_light(k)
        self.flash_on = False
        self.camera.pos[0], self.camera.pos[2] = self.start_pose[0], self.start_pose[1]
        self.camera.yaw, self.camera.pitch = self.start_pose[2], self.start_pose[3]
        self.play_start = time.perf_counter()
        self.say(story.INTRO)

    # ------------------------------------------------------------ วาดบนจอ
    # ═════ [หมวด 14] วาดกล่องบทสนทนา เมนู ตอนจบ สมุดหลักฐาน ═════
    def draw_dialog(self):
        entry = self.dialog[0]
        spk, txt = entry[0], entry[1]
        pk = portrait_for(entry)
        if pk not in self.portraits:
            pk = None
        W, H = self.w, self.h
        bw = min(W - 80, 1140)
        bx = (W - bw) / 2.0
        tx = bx + 26
        if pk:
            tt = self.portraits[pk]
            tx = bx + 120 + (300 * tt.w / (tt.h * 0.52)) / 2 + 22
        # ตัดบรรทัดตามความกว้างจริงของกล่อง แล้วขยายความสูงกล่องให้พอทุกบรรทัด (หน้าต่างแคบก็ไม่ตกหล่น)
        lines = ui.wrap_thai(txt, max(12, int((bx + bw - tx - 30) / 15.5)))
        top = 48 if spk else 28
        bh = max(160, top + 34 * len(lines) + 40)
        by = H - bh - 24
        ui.panel(bx, by, bw, bh)
        if pk:
            # ภาพครึ่งตัวยืนทับขอบซ้ายของกล่อง (แบบนิยายภาพ) ผู้ตายในฉากปัจจุบันเป็นภาพโทนจาง
            tint = (0.75, 0.70, 0.64) if (pk == "somsak" and self.fb is None) else (1.0, 1.0, 1.0)
            if pk == "phum" and self.menu is None and self.fb is None and entry[0] is None:
                tint = (0.35, 0.32, 0.30)                    # บทส่งท้ายฉากแพะรับบาป: เห็นเพียงเงา
            ui.bust(self.portraits[pk], bx + 120, by + bh - 4, 300, tint=tint)
        if spk:
            ui.text(spk, tx, by + 12, 22, GOLD)
        for i, line in enumerate(lines):
            ui.text(line, tx, by + top + i * 34, 25, CREAM)
        ui.text("คลิก หรือกด E / Space เพื่ออ่านต่อ", bx + bw - 16, by + bh - 30, 16, DIM, right=True)

    def draw_menu(self):
        m = self.menu
        W, H = self.w, self.h
        m.rects = []
        if m.layout == "ending":
            self.draw_ending(m)
            return
        ui.dim_screen(W, H, 0.62)
        ui.text(m.title, W / 2, 40, 34, GOLD, center=True)
        if m.subtitle:
            for i, line in enumerate(ui.wrap_thai(m.subtitle, 70)[:2]):
                ui.text(line, W / 2, 92 + i * 30, 21, CREAM, center=True)
        if m.layout == "cards":
            n = len(m.options)
            cw, ch = 300, 500
            gap = 34
            x0 = (W - (n * cw + (n - 1) * gap)) / 2
            y0 = 150
            for i, o in enumerate(m.options):
                x = x0 + i * (cw + gap)
                sel = i == m.sel
                ui.panel(x, y0, cw, ch, 0.92 if sel else 0.75, border=False)
                ui.frame(x, y0, cw, ch, (0.95, 0.70, 0.30, 1.0) if sel else (0.45, 0.36, 0.25, 1.0), 3.0 if sel else 1.0)
                if o.get("portrait") in self.portraits:
                    ui.bust(self.portraits[o["portrait"]], x + cw / 2, y0 + 300, 280, tint=(1, 1, 1) if sel else (0.7, 0.7, 0.7))
                ui.text(f"{i + 1}. {o['label']}", x + cw / 2, y0 + 310, 24, GOLD if sel else CREAM, center=True)
                ui.text(o["desc"], x + cw / 2, y0 + 346, 16, DIM, center=True)
                for k, line in enumerate(ui.wrap_thai("\"" + o["said"] + "\"", 19)[:4]):
                    ui.text(line, x + cw / 2, y0 + 380 + k * 27, 18, CREAM, center=True)
                m.rects.append((x, y0, cw, ch))
            ui.text("เลือกด้วย A / D หรือเลข 1-3 · กด E หรือคลิกเพื่อยืนยัน · Esc ย้อนกลับ", W / 2, H - 46, 17, DIM, center=True)
        else:
            lw = 820 if getattr(m, "portrait", None) else 640
            x = (W - lw) / 2 + (90 if getattr(m, "portrait", None) else 0)
            y = 160 if m.subtitle else 120
            if getattr(m, "portrait", None) in self.portraits:
                ui.bust(self.portraits[m.portrait], x - 120, H - 60, 420)
            for i, o in enumerate(m.options):
                sel = i == m.sel
                desc = ui.wrap_thai(o.get("desc", ""), 62)[:2] if o.get("desc") else []
                h = 46 + 24 * len(desc)
                ui.panel(x, y, lw - 180 if getattr(m, "portrait", None) else lw, h, 0.92 if sel else 0.7, border=False)
                ui.frame(x, y, lw - 180 if getattr(m, "portrait", None) else lw, h,
                         (0.95, 0.70, 0.30, 1.0) if sel else (0.40, 0.32, 0.22, 1.0), 2.5 if sel else 1.0)
                ui.text(o["label"], x + 18, y + 8, 22, GOLD if sel else CREAM)
                for k, line in enumerate(desc):
                    ui.text(line, x + 22, y + 40 + k * 23, 16, DIM)
                m.rects.append((x, y, lw, h))
                y += h + 10
            ui.text("เลือกด้วย W / S หรือตัวเลข · กด E หรือคลิกเพื่อยืนยัน · Esc ย้อนกลับ", W / 2, H - 46, 17, DIM, center=True)

    def draw_ending(self, m):
        W, H = self.w, self.h
        good = m.ending == "good"
        ui.dim_screen(W, H, 0.78, (0.10, 0.07, 0.03) if good else (0.0, 0.0, 0.0))
        key = {"good": "phum", "unproven": "phum", "scapegoat": "ratri" if self.accused == "ratri" else "bua"}[m.ending]
        if key in self.portraits:
            ui.bust(self.portraits[key], 230, H - 40, 560, alpha=0.9,
                    tint=(1.0, 0.86, 0.62) if good else (0.55, 0.55, 0.6))
        cx = W / 2 + 160
        ui.text("ตอนจบ", cx, 110, 22, DIM, center=True)
        ui.text(m.title, cx, 145, 46, GOLD, center=True)
        for i, line in enumerate(ui.wrap_thai(m.subtitle, 48)[:3]):
            ui.text(line, cx, 222 + i * 32, 22, CREAM, center=True)
        mins, secs = divmod(int(self.play_time), 60)
        ui.text(f"เวลาที่ใช้ {mins} นาที {secs} วินาที  ·  หลักฐานที่พบ {len(self.found)} จาก {story.TOTAL_EVIDENCE} จุด  ·  ชี้ผิด {self.wrong} ครั้ง",
                cx, 318, 19, DIM, center=True)
        if good:
            rank = [name for limit, name in story.RANKS if self.wrong >= limit][-1]
            ui.text(f"ระดับนักสืบ: {rank}", cx, 348, 21, GOLD, center=True)
        y = 390
        for i, o in enumerate(m.options):
            sel = i == m.sel
            ow = 360
            ui.panel(cx - ow / 2, y, ow, 52, 0.92 if sel else 0.65, border=False)
            ui.frame(cx - ow / 2, y, ow, 52, (0.95, 0.70, 0.30, 1.0) if sel else (0.40, 0.32, 0.22, 1.0), 2.5 if sel else 1.0)
            ui.text(o["label"], cx, y + 10, 24, GOLD if sel else CREAM, center=True)
            m.rects.append((cx - ow / 2, y, ow, 52))
            y += 64

    # ═════ [หมวด 14] สมุดหลักฐาน 2 หน้า ═════
    def draw_notebook_analysis(self, px, py, pw, ph, ink, faint, red):
        """หน้า 2: ไทม์ไลน์เรียงตามเวลา (เติมเองเมื่อพบหลักฐาน) และข้อสรุปของผู้ต้องสงสัยแต่ละคน"""
        green = (40, 110, 60, 255)
        x, y = px + 28, py + 64
        ui.text("ไทม์ไลน์คืนวันที่ 17 พฤศจิกายน 2548", x, y, 20, ink)
        y += 36
        ui.rect(x + 116, y, 2, 11 * 33, (0.45, 0.30, 0.18, 0.8))      # เส้นเวลา
        for t, text, need in story.TIMELINE:
            known = need is None or need in self.found
            ui.rect(x + 112, y + 10, 10, 10, (0.6, 0.12, 0.10, 1.0) if known and need else (0.45, 0.30, 0.18, 1.0))
            ui.text(t, x, y, 16, red if known and need else faint)
            ui.text(text if known else "? ยังไม่พบหลักฐาน", x + 132, y, 16, ink if known else faint)
            y += 33
            if need == "bag" and t == "19.30 นาฬิกา" and story.DEATH_WINDOW[0] in self.found:
                ui.rect(x + 128, y + 2, 520, 30, (0.6, 0.12, 0.10, 0.15))
                ui.text(story.DEATH_WINDOW[1], x + 136, y + 2, 17, red)
                y += 36
        ded = self.deductions()
        y += 10
        for line in ded["general"]:
            for k, l in enumerate(ui.wrap_thai("• " + line, 62)):
                ui.text(l, x, y, 16, green)
                y += 22
        x2 = px + pw * 0.56
        y = py + 64
        ui.text("ข้อสรุปของผู้ต้องสงสัย", x2, y, 20, ink)
        y += 38
        for s in story.SUSPECTS:
            k = s["key"]
            if k in self.portraits:
                ui.bust(self.portraits[k], x2 + 32, y + 92, 92)
            ui.text(s["name"], x2 + 74, y, 18, red)
            yy = y + 28
            lines = ded[k]
            total = len(story.DEDUCTIONS[k])
            for line in lines:
                for j, l in enumerate(ui.wrap_thai(line, 46)):
                    ui.text(("• " if j == 0 else "   ") + l, x2 + 74, yy, 15, green)
                    yy += 21
            if len(lines) < total:
                ui.text(f"? ยังเชื่อมโยงไม่ได้อีก {total - len(lines)} ข้อ ต้องหาหลักฐานเพิ่ม", x2 + 74, yy, 15, faint)
                yy += 21
            y = max(y + 112, yy + 14)

    def draw_notebook(self):
        W, H = self.w, self.h
        ui.dim_screen(W, H, 0.55)
        px, py, pw, ph = 50, 36, W - 100, H - 72
        ui.rect(px, py, pw, ph, (0.93, 0.89, 0.80, 0.97))            # กระดาษสมุด
        ui.frame(px, py, pw, ph, (0.45, 0.30, 0.18, 1.0), 2.0)
        ink, faint, red = (40, 32, 26, 255), (130, 115, 95, 255), (150, 30, 25, 255)
        ui.text("สมุดหลักฐาน · คดีเสี่ยสมบัติ วัฒนกุล", px + 28, py + 14, 26, ink)
        ui.text(f"พบแล้ว {len(self.found)} จาก {story.TOTAL_EVIDENCE} จุด", px + pw - 28, py + 20, 18, faint, right=True)
        # แถบเลือกหน้า
        self.nb_rects = []
        for i, label in enumerate(("1  หลักฐานและคำให้การ", "2  ไทม์ไลน์และข้อสรุป")):
            tx = px + 460 + i * 245
            sel = self.nb_page == i
            ui.rect(tx, py + 12, 232, 36, (0.45, 0.30, 0.18, 0.95) if sel else (0.80, 0.74, 0.62, 0.9))
            ui.text(label, tx + 116, py + 16, 18, (250, 240, 220, 255) if sel else ink, center=True)
            self.nb_rects.append((tx, py + 12, 232, 36))
        ui.text("Tab ปิดสมุด · A / D หรือ 1 / 2 เปลี่ยนหน้า", px + pw / 2, py + ph - 34, 16, faint, center=True)
        if self.nb_page == 1:
            self.draw_notebook_analysis(px, py, pw, ph, ink, faint, red)
            return
        colw = pw * 0.60
        y = py + 64
        for key, ev in sorted(story.EVIDENCE.items(), key=lambda kv: kv[1]["num"]):
            if key in self.found:
                ui.text(f"{ev['num']}. {ev['name']}", px + 28, y, 19, red)
                lines = ui.wrap_thai(ev["note"], 66)[:3]
                for k, line in enumerate(lines):
                    ui.text(line, px + 48, y + 27 + k * 21, 15, ink)
                y += 34 + 21 * len(lines)
            else:
                ui.text(f"{ev['num']}. ยังไม่พบ", px + 28, y, 19, faint)
                y += 38
        x2 = px + colw + 20
        ui.text("คำให้การ", x2, py + 64, 20, ink)
        y = py + 100
        for s in story.SUSPECTS:
            if s["key"] in self.portraits:
                ui.bust(self.portraits[s["key"]], x2 + 50, y + 150, 150)
            ui.text(s["name"], x2 + 112, y + 8, 18, red)
            for k, line in enumerate(ui.wrap_thai("\"" + s["said"] + "\"", 26)[:4]):
                ui.text(line, x2 + 112, y + 36 + k * 22, 15, ink)
            y += 170


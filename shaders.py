# shaders.py — ตัวกำหนดระดับสี GLSL #version 120 (รูปแบบเดียวกับสไลด์ GLSL) + ระบบวัสดุ
# แสง 4 แหล่งอ่านจาก gl_LightSource[i] (ตั้งค่าด้วย glLightfv ใน main.py)
#   0 = โคมหัวเตียง  (point light + attenuation, GLSL บทที่ 5)
#   1 = ไฟเพดาน      (point light)
#   2 = แสงจันทร์จากหน้าต่าง (directional)
#   3 = ไฟฉาย        (spotlight: spotDirection, spotCosCutoff, spotExponent, GLSL บทที่ 6)
# ผิวสัมผัส 2 ชั้น (multitexture, GLSL บทที่ 8): tex = เนื้อวัสดุ, grime = คราบเก่า
# ไฮไลต์หลักฐานใช้ smoothstep ที่ขอบวัตถุ (rim) คล้ายตัวอย่าง glow ในสไลด์

from OpenGL.GL import *
from OpenGL.GL.shaders import compileProgram, compileShader

# ═════ [หมวด 8] GLSL vertex และ fragment shader ═════
VERTEX_SRC = """
#version 120
varying vec3 vN;
varying vec3 vP;
varying vec2 vUV;
void main() {
    vN = normalize(gl_NormalMatrix * gl_Normal);      // gl_NormalMatrix = (M^-1)^T
    vP = vec3(gl_ModelViewMatrix * gl_Vertex);         // ตำแหน่งในพิกัดตา
    vUV = gl_MultiTexCoord0.st;
    gl_Position = ftransform();
}
"""

FRAGMENT_SRC = """
#version 120
varying vec3 vN;
varying vec3 vP;
varying vec2 vUV;

uniform sampler2D tex;
uniform sampler2D grime;
uniform vec3 tint;
uniform float grimeAmt;
uniform float specAmt;
uniform float shininess;
uniform float emissive;
uniform float alpha;
uniform float highlight;
uniform float flashOn;
uniform float lampPower;
uniform float time;
uniform float sepia;
uniform float twoSided;
uniform vec2 viewport;

vec3 pointLight(vec3 lpos, vec3 lcol, float k0, float k1, float k2,
                vec3 N, vec3 V, vec3 albedo) {
    vec3 L = lpos - vP;
    float d = length(L);
    L = L / d;
    float att = 1.0 / (k0 + k1 * d + k2 * d * d);
    float diff = max(dot(N, L), 0.0);
    float spec = 0.0;
    if (diff > 0.0) {
        vec3 H = normalize(L + V);                       // half vector
        spec = pow(max(dot(N, H), 0.0), shininess) * specAmt;
    }
    return att * lcol * (albedo * diff + vec3(spec));
}

void main() {
    vec3 N = normalize(vN);
    if (twoSided > 0.5 && !gl_FrontFacing) N = -N;       // แสงสองหน้า: ผิวบาง (กลีบดอก ใบไม้) ด้านหลังได้แสงถูกต้อง
    vec3 V = normalize(-vP);
    vec4 texel = texture2D(tex, vUV);
    if (texel.a * alpha < 0.02) discard;                 // ส่วนโปร่งใสของภาพ (ต้นไม้นอกหน้าต่าง ฯลฯ)
    vec3 albedo = pow(texel.rgb, vec3(2.2)) * tint;      // sRGB -> linear
    float g = texture2D(grime, vUV * 0.37).r;
    albedo = albedo * mix(1.0, g, grimeAmt);

    vec3 col = albedo * 0.03;                            // ambient

    col += lampPower * pointLight(gl_LightSource[0].position.xyz, gl_LightSource[0].diffuse.rgb,
        gl_LightSource[0].constantAttenuation, gl_LightSource[0].linearAttenuation,
        gl_LightSource[0].quadraticAttenuation, N, V, albedo);

    col += pointLight(gl_LightSource[1].position.xyz, gl_LightSource[1].diffuse.rgb,
        gl_LightSource[1].constantAttenuation, gl_LightSource[1].linearAttenuation,
        gl_LightSource[1].quadraticAttenuation, N, V, albedo);

    col += pointLight(gl_LightSource[4].position.xyz, gl_LightSource[4].diffuse.rgb,
        gl_LightSource[4].constantAttenuation, gl_LightSource[4].linearAttenuation,
        gl_LightSource[4].quadraticAttenuation, N, V, albedo);

    vec3 Lm = normalize(gl_LightSource[2].position.xyz);
    col += gl_LightSource[2].diffuse.rgb * albedo * max(dot(N, Lm), 0.0);

    if (flashOn > 0.5) {
        vec3 Ls = gl_LightSource[3].position.xyz - vP;
        float ds = length(Ls);
        Ls = Ls / ds;
        float spotEffect = dot(normalize(gl_LightSource[3].spotDirection), -Ls);
        if (spotEffect > gl_LightSource[3].spotCosCutoff) {
            spotEffect = pow(spotEffect, gl_LightSource[3].spotExponent);
            float att = spotEffect / (gl_LightSource[3].constantAttenuation
                + gl_LightSource[3].linearAttenuation * ds
                + gl_LightSource[3].quadraticAttenuation * ds * ds);
            float diff = max(dot(N, Ls), 0.0);
            vec3 H = normalize(Ls + V);
            float spec = pow(max(dot(N, H), 0.0), shininess) * specAmt;
            col += att * gl_LightSource[3].diffuse.rgb * (albedo * diff + vec3(spec));
        }
    }

    col += pow(texel.rgb, vec3(2.2)) * tint * emissive;  // วัตถุที่เรืองแสงเอง (โป๊ะโคม หลอดไฟ)

    float rim = 1.0 - max(dot(N, V), 0.0);
    float pulse = 0.65 + 0.35 * sin(time * 3.0);
    col += highlight * pulse * albedo * 0.45;                              // วัตถุสว่างขึ้นแต่คงสีเดิม
    col += highlight * pulse * smoothstep(0.45, 1.0, rim) * vec3(1.0, 0.72, 0.32) * 0.35;

    col = vec3(1.0) - exp(-col * 1.8);                   // tone mapping
    col = pow(col, vec3(1.0 / 2.2));                     // linear -> sRGB

    // ฉากย้อนเหตุการณ์: ความสว่าง L = 0.299R + 0.587G + 0.114B แล้วคูณโทนสีน้ำตาลซีเปีย ผสมด้วย mix ตามค่า sepia
    float L = dot(col, vec3(0.299, 0.587, 0.114));
    col = mix(col, L * vec3(1.10, 0.88, 0.62), sepia);

    vec2 uv = gl_FragCoord.xy / viewport;
    float vig = 1.0 - smoothstep(0.35, 0.95, length(uv - vec2(0.5)));
    col = col * mix(0.55, 1.0, vig);                     // ขอบจอมืดลงแบบภาพยนตร์

    gl_FragColor = vec4(col, texel.a * alpha);
}
"""


class Shader:
    def __init__(self):
        try:
            self.program = compileProgram(
                compileShader(VERTEX_SRC, GL_VERTEX_SHADER),
                compileShader(FRAGMENT_SRC, GL_FRAGMENT_SHADER),
            )
        except Exception as e:
            print("\n===== SHADER ERROR (ส่งข้อความนี้กลับมาได้เลย) =====")
            print(e)
            raise
        self.locs = {}

    def use(self):
        glUseProgram(self.program)

    def loc(self, name):
        if name not in self.locs:
            self.locs[name] = glGetUniformLocation(self.program, name)
        return self.locs[name]

    def set1f(self, name, v):
        glUniform1f(self.loc(name), float(v))

    def set1i(self, name, v):
        glUniform1i(self.loc(name), int(v))

    def set2f(self, name, a, b):
        glUniform2f(self.loc(name), float(a), float(b))

    def set3f(self, name, a, b, c):
        glUniform3f(self.loc(name), float(a), float(b), float(c))


# ชื่อวัสดุ: (texture, tint, grime, spec, shininess, emissive, alpha)
# ═════ [หมวด 7] ตารางวัสดุ: texture สี ความมัน การเรืองแสง ═════
MATERIALS = {
    "floor":        ("wood_floor",   (1.0, 1.0, 1.0),    0.35, 0.25, 32, 0.0, 1.0),
    "ceiling":      ("plaster",      (0.62, 0.60, 0.57), 0.45, 0.00, 4, 0.0, 1.0),
    "wall":         ("wall_green",   (1.0, 1.0, 1.0),    0.50, 0.03, 8, 0.0, 1.0),
    "wainscot":     ("wood_panel",   (1.0, 1.0, 1.0),    0.30, 0.20, 24, 0.0, 1.0),
    "trim":         ("wood_dark",    (1.0, 1.0, 1.0),    0.20, 0.25, 32, 0.0, 1.0),
    "wood":         ("wood_mid",     (1.0, 1.0, 1.0),    0.15, 0.25, 32, 0.0, 1.0),
    "door":         ("wood_panel",   (0.9, 0.85, 0.8),   0.25, 0.20, 24, 0.0, 1.0),
    "box_wood":     ("wood_red",     (1.0, 1.0, 1.0),    0.05, 0.40, 48, 0.0, 1.0),
    "fabric_bed":   ("fabric_bed",   (1.0, 1.0, 1.0),    0.15, 0.02, 4, 0.0, 1.0),
    "fabric_white": ("fabric_white", (1.0, 1.0, 1.0),    0.10, 0.02, 4, 0.0, 1.0),
    "fabric_green": ("fabric_green", (1.0, 1.0, 1.0),    0.10, 0.02, 4, 0.0, 1.0),
    "fabric_dark":  ("fabric_dark",  (1.0, 1.0, 1.0),    0.00, 0.04, 8, 0.0, 1.0),
    "apron":        ("fabric_white", (0.95, 0.94, 0.9),  0.00, 0.02, 4, 0.0, 1.0),
    "curtain":      ("curtain",      (1.0, 1.0, 1.0),    0.10, 0.02, 4, 0.0, 1.0),
    "rug":          ("rug",          (1.0, 1.0, 1.0),    0.00, 0.02, 4, 0.0, 1.0),
    "wicker":       ("wicker",       (1.0, 1.0, 1.0),    0.00, 0.05, 8, 0.0, 1.0),
    "lampshade":    ("lampshade",    (1.0, 1.0, 1.0),    0.00, 0.02, 4, 0.55, 1.0),
    "bulb":         ("white",        (1.0, 0.85, 0.6),   0.00, 0.00, 4, 3.0, 1.0),
    "brass":        ("brass",        (1.0, 1.0, 1.0),    0.00, 0.90, 48, 0.0, 1.0),
    "metal_dark":   ("metal_dark",   (1.0, 1.0, 1.0),    0.00, 0.60, 64, 0.0, 1.0),
    "amber":        ("white",        (0.55, 0.3, 0.1),   0.00, 1.00, 96, 0.0, 1.0),
    "glass":        ("white",        (0.85, 0.9, 0.9),   0.00, 1.40, 96, 0.0, 0.28),
    "water":        ("white",        (0.7, 0.8, 0.85),   0.00, 1.00, 96, 0.0, 0.35),
    "mirror":       ("mirror",       (1.0, 1.0, 1.0),    0.00, 1.60, 128, 0.35, 1.0),
    "screen":       ("white",        (0.05, 0.06, 0.08), 0.00, 1.20, 96, 0.0, 1.0),
    "night":        ("night",        (1.0, 1.0, 1.0),    0.00, 0.30, 64, 1.0, 1.0),
    "paper":        ("paper",        (1.0, 1.0, 1.0),    0.00, 0.02, 4, 0.0, 1.0),
    "will":         ("will",         (1.0, 1.0, 1.0),    0.00, 0.02, 4, 0.0, 1.0),
    "receipt":      ("receipt",      (1.0, 1.0, 1.0),    0.00, 0.02, 4, 0.0, 1.0),
    "photo":        ("photo",        (1.0, 1.0, 1.0),    0.00, 0.30, 32, 0.0, 1.0),
    "print":        ("print",        (1.0, 1.0, 1.0),    0.00, 0.05, 8, 0.0, 1.0),
    "calendar":     ("calendar",     (1.0, 1.0, 1.0),    0.00, 0.02, 4, 0.0, 1.0),
    "clock":        ("clock",        (1.0, 1.0, 1.0),    0.00, 0.30, 32, 0.0, 1.0),
    "chalk":        ("chalk",        (1.0, 1.0, 1.0),    0.00, 0.00, 4, 0.12, 1.0),
}
MATERIALS.update({
    "ceramic":      ("white",        (0.86, 0.86, 0.82), 0.10, 1.10, 96, 0.0, 1.0),
    "tile":         ("tiles",        (1.0, 1.0, 1.0),    0.30, 0.60, 64, 0.0, 1.0),
    "floor_tile":   ("floor_tile",   (1.0, 1.0, 1.0),    0.40, 0.40, 48, 0.0, 1.0),
    "bath_paint":   ("plaster",      (0.62, 0.70, 0.64), 0.50, 0.02, 4, 0.0, 1.0),
    "jar":          ("wood_red",     (0.55, 0.42, 0.30), 0.10, 1.00, 80, 0.0, 1.0),
    "silver":       ("brass",        (0.80, 0.86, 0.95), 0.00, 1.00, 64, 0.0, 1.0),
    "iron":         ("metal_dark",   (0.70, 0.70, 0.70), 0.00, 0.70, 48, 0.0, 1.0),
    "book_red":     ("fabric_white", (0.50, 0.16, 0.12), 0.00, 0.10, 8, 0.0, 1.0),
    "book_green":   ("fabric_white", (0.20, 0.32, 0.22), 0.00, 0.10, 8, 0.0, 1.0),
    "book_blue":    ("fabric_white", (0.16, 0.20, 0.34), 0.00, 0.10, 8, 0.0, 1.0),
    "book_brown":   ("fabric_white", (0.42, 0.30, 0.18), 0.00, 0.10, 8, 0.0, 1.0),
    "cushion":      ("fabric_green", (0.95, 0.80, 0.70), 0.05, 0.03, 4, 0.0, 1.0),
    "lace":         ("lace",         (0.78, 0.74, 0.66),    0.00, 0.02, 4, 0.0, 1.0),
    "ao":           ("ao",           (0.0, 0.0, 0.0),    0.00, 0.00, 4, 0.0, 1.0),
    "moon":         ("moon",         (0.05, 0.075, 0.17), 0.00, 0.00, 4, 1.2, 1.0),
    "glass_opaque": ("white",        (0.42, 0.52, 0.46), 0.00, 1.20, 96, 0.0, 1.0),
    "wood_radio":   ("wood_red",     (0.9, 0.8, 0.75),   0.05, 0.50, 48, 0.0, 1.0),
    "radio_grille": ("fabric_bed",   (0.80, 0.70, 0.55), 0.00, 0.02, 4, 0.0, 1.0),
})
# ---- ห้องแบบไทย (ฉบับที่ 3)
MATERIALS.update({
    "floor":        ("parquet",      (1.0, 1.0, 1.0),    0.30, 0.30, 40, 0.0, 1.0),
    "wall":         ("wall_thai",    (1.0, 1.0, 1.0),    0.45, 0.02, 4, 0.0, 1.0),
    "ceiling":      ("ceiling_board", (0.80, 0.79, 0.76), 0.40, 0.00, 4, 0.0, 1.0),
    "panel":        ("teak",         (0.92, 0.90, 0.88), 0.25, 0.22, 28, 0.0, 1.0),
    "teak":         ("teak",         (1.0, 1.0, 1.0),    0.15, 0.30, 36, 0.0, 1.0),
    "teak_dark":    ("teak_dark",    (1.0, 1.0, 1.0),    0.15, 0.32, 40, 0.0, 1.0),
    "door":         ("teak",         (0.86, 0.84, 0.82), 0.25, 0.25, 30, 0.0, 1.0),
    "wood":         ("teak",         (0.95, 0.92, 0.90), 0.15, 0.25, 32, 0.0, 1.0),
    "sheet":        ("sheet",        (1.0, 1.0, 1.0),    0.20, 0.02, 4, 0.0, 1.0),
    "pillowcase":   ("pillowcase",   (1.0, 1.0, 1.0),    0.15, 0.02, 4, 0.0, 1.0),
    "floral":       ("floral",       (1.0, 1.0, 1.0),    0.15, 0.03, 4, 0.0, 1.0),
    "plaid":        ("plaid",        (1.0, 1.0, 1.0),    0.05, 0.02, 4, 0.0, 1.0),
    "towel":        ("towel",        (1.0, 1.0, 1.0),    0.15, 0.01, 4, 0.0, 1.0),
    "apron":        ("towel",        (0.98, 0.97, 0.95), 0.05, 0.02, 4, 0.0, 1.0),
    "uniform":      ("uniform",      (1.0, 1.0, 1.0),    0.00, 0.05, 8, 0.0, 1.0),
    "blouse":       ("blouse",       (1.0, 1.0, 1.0),    0.05, 0.03, 4, 0.0, 1.0),
    "shirt_blue":   ("shirt_blue",   (1.0, 1.0, 1.0),    0.05, 0.03, 4, 0.0, 1.0),
    "curtain":      ("sheet",        (0.93, 0.88, 0.76), 0.20, 0.02, 4, 0.0, 1.0),
    "lampshade":    ("shade",        (1.0, 1.0, 1.0),    0.00, 0.02, 4, 0.60, 1.0),
    "net":          ("net",          (1.0, 1.0, 1.0),    0.00, 0.00, 4, 0.05, 0.55),
    "chalk":        ("chalk_body",   (1.0, 1.0, 1.0),    0.00, 0.00, 4, 0.12, 1.0),
    "moon":         ("moon_grille",  (0.06, 0.085, 0.18), 0.00, 0.00, 4, 1.2, 1.0),
    "calendar":     ("calendar_thai", (1.0, 1.0, 1.0),   0.05, 0.02, 4, 0.0, 1.0),
    "family":       ("family",       (1.0, 1.0, 1.0),    0.00, 0.30, 32, 0.0, 1.0),
    "jar":          ("jar",          (1.0, 1.0, 1.0),    0.05, 1.00, 80, 0.0, 1.0),
    "straw":        ("straw",        (1.0, 1.0, 1.0),    0.10, 0.02, 4, 0.0, 1.0),
    "thermos":      ("thermos",      (1.0, 1.0, 1.0),    0.00, 0.80, 64, 0.0, 1.0),
    "gold":         ("gold",         (1.0, 1.0, 1.0),    0.00, 1.10, 72, 0.0, 1.0),
    "candle":       ("candle",       (1.0, 1.0, 1.0),    0.00, 0.10, 8, 0.0, 1.0),
    "garland":      ("candle",       (0.98, 0.97, 0.88), 0.00, 0.05, 8, 0.0, 1.0),
    "rose":         ("white",        (0.70, 0.10, 0.14), 0.00, 0.10, 8, 0.0, 1.0),
    "coffee":       ("white",        (0.22, 0.12, 0.06), 0.00, 1.00, 96, 0.0, 1.0),
    "radio":        ("radio",        (1.0, 1.0, 1.0),    0.05, 0.50, 40, 0.0, 1.0),
    "fan_white":    ("fan_white",    (1.0, 1.0, 1.0),    0.10, 0.60, 48, 0.0, 1.0),
    "fan_blue":     ("fan_blue",     (1.0, 1.0, 1.0),    0.00, 0.70, 48, 0.0, 1.0),
    "fan_blade":    ("fan_blue",     (0.85, 0.95, 1.0),  0.05, 0.90, 64, 0.0, 1.0),
    "fan_guard":    ("aluminium",    (0.85, 0.85, 0.85), 0.10, 0.90, 48, 0.0, 1.0),
    "aluminium":    ("aluminium",    (1.0, 1.0, 1.0),    0.05, 0.90, 48, 0.0, 1.0),
    "fridge":       ("fridge",       (1.0, 1.0, 1.0),    0.20, 0.60, 48, 0.0, 1.0),
    "tube_light":   ("white",        (0.85, 0.92, 0.95), 0.00, 0.30, 16, 0.25, 1.0),
    "plastic_white": ("plastic_white", (1.0, 1.0, 1.0),  0.15, 0.50, 40, 0.0, 1.0),
    "plastic_blue": ("plastic_blue", (1.0, 1.0, 1.0),    0.10, 0.50, 40, 0.0, 1.0),
    "plastic_pink": ("plastic_pink", (1.0, 1.0, 1.0),    0.10, 0.50, 40, 0.0, 1.0),
    "plastic_green": ("plastic_green", (1.0, 1.0, 1.0),  0.10, 0.50, 40, 0.0, 1.0),
    "plastic_bin":  ("plastic_bin",  (1.0, 1.0, 1.0),    0.20, 0.50, 40, 0.0, 1.0),
})
# ---- ห้องพักพิมพ์ใจ ฉบับไฟนอล (ภาพถ่ายวัสดุจริง)
MATERIALS.update({
    "wall":          ("wall",          (1.0, 1.0, 1.0),    0.35, 0.03, 8, 0.0, 1.0),
    "ceiling":       ("wall",          (1.10, 1.10, 1.08), 0.20, 0.00, 4, 0.0, 1.0),
    "floor":         ("floor_tile",    (1.0, 1.0, 1.0),    0.25, 0.45, 56, 0.0, 1.0),
    "wood":          ("wood",          (1.0, 1.0, 1.0),    0.10, 0.35, 40, 0.0, 1.0),
    "wood_dark":     ("wood",          (0.60, 0.52, 0.48), 0.10, 0.35, 40, 0.0, 1.0),
    "door":          ("wood",          (0.80, 0.70, 0.64), 0.20, 0.30, 32, 0.0, 1.0),
    "fabric_green":  ("fabric_green",  (1.0, 1.0, 1.0),    0.10, 0.02, 4, 0.0, 1.0),
    "cushion":       ("fabric_green",  (1.25, 1.05, 0.70), 0.05, 0.02, 4, 0.0, 1.0),
    "dome":          ("white",         (1.0, 0.97, 0.90),  0.00, 0.60, 32, 0.08, 1.0),
    "lampshade":     ("shade",         (1.0, 1.0, 1.0),    0.00, 0.02, 4, 0.55, 1.0),
    "lampshade_f":   ("shade",         (1.0, 1.0, 1.0),    0.00, 0.02, 4, 0.55, 1.0),
    "bulb_f":        ("white",         (1.0, 0.85, 0.6),   0.00, 0.00, 4, 2.5, 1.0),
    "iron":          ("white",         (0.07, 0.07, 0.07), 0.00, 0.40, 30, 0.0, 1.0),
    "ground":        ("white",         (0.03, 0.04, 0.03), 0.00, 0.00, 4, 0.04, 1.0),
    "sky":           ("sky",           (1.0, 1.0, 1.0),    0.00, 0.00, 1, 1.0, 1.0),
    "far":           ("far",           (1.0, 1.0, 1.0),    0.00, 0.00, 1, 1.0, 1.0),
    "tree":          ("tree",          (1.0, 1.0, 1.0),    0.00, 0.00, 1, 1.0, 1.0),
    "bush":          ("bush",          (1.0, 1.0, 1.0),    0.00, 0.00, 1, 1.0, 1.0),
    "mirror_glass":  MATERIALS["mirror"],
    "tv_glass":      ("tv_screen",     (1.0, 1.0, 1.0),    0.00, 1.40, 96, 0.0, 1.0),
    "black_plastic": ("white",         (0.06, 0.06, 0.065), 0.05, 0.50, 40, 0.0, 1.0),
    "dark":          ("white",         (0.03, 0.025, 0.02), 0.00, 0.00, 4, 0.0, 1.0),
    "bin_grey":      ("white",         (0.33, 0.35, 0.36), 0.10, 0.40, 30, 0.0, 1.0),
    "bronze":        ("gold",          (0.75, 0.55, 0.35), 0.10, 1.00, 60, 0.0, 1.0),
    "chrome":        ("aluminium",     (1.15, 1.15, 1.15), 0.00, 1.50, 90, 0.0, 1.0),
    "leather_red":   ("white",         (0.33, 0.07, 0.05), 0.15, 0.35, 24, 0.0, 1.0),
    "vase":          ("wood",          (0.55, 0.36, 0.32), 0.00, 0.90, 64, 0.0, 1.0),
    "stem":          ("white",         (0.14, 0.32, 0.10), 0.00, 0.10, 8, 0.0, 1.0),
    "flower":        ("white",         (0.95, 0.90, 0.78), 0.00, 0.10, 8, 0.0, 1.0),
    "rug2":          ("rug2",          (1.0, 1.0, 1.0),    0.10, 0.02, 4, 0.0, 1.0),
    "rug_edge":      ("white",         (0.50, 0.30, 0.22), 0.10, 0.02, 4, 0.0, 1.0),
    "lace":          ("white",         (0.95, 0.93, 0.86), 0.00, 0.05, 4, 0.0, 1.0),
    "casefile_cover": ("white",        (0.74, 0.58, 0.36), 0.10, 0.05, 4, 0.0, 1.0),
    "casefile":      ("casefile",      (1.0, 1.0, 1.0),    0.00, 0.05, 4, 0.0, 1.0),
    "calendar2548":  ("calendar2548",  (1.0, 1.0, 1.0),    0.05, 0.02, 4, 0.0, 1.0),
    "clock635":      ("clock635",      (1.0, 1.0, 1.0),    0.00, 0.80, 64, 0.0, 1.0),
    "painting":      ("painting",      (1.0, 1.0, 1.0),    0.05, 0.10, 8, 0.0, 1.0),
    "tape":          ("tape",          (1.0, 1.0, 1.0),    0.00, 0.30, 16, 0.0, 1.0),
    "body":          ("body_prone",    (1.0, 1.0, 1.0),    0.00, 0.05, 8, 0.0, 1.0),
    "skin":          ("white",         (0.44, 0.30, 0.22), 0.00, 0.35, 24, 0.0, 1.0),
    "shirt_body":    ("sheet",         (0.62, 0.57, 0.48), 0.35, 0.05, 8, 0.0, 1.0),
    "pants":         ("fabric_green",  (0.55, 0.36, 0.30), 0.30, 0.05, 8, 0.0, 1.0),
    "blood_wet":     ("white",         (0.22, 0.01, 0.01), 0.00, 1.40, 96, 0.0, 1.0),
    "case_shell":    ("white",         (0.22, 0.06, 0.045), 0.35, 0.55, 32, 0.0, 1.0),
    "case_lining":   ("blouse",        (0.95, 0.85, 0.78), 0.30, 0.02, 4, 0.0, 1.0),
    "case_trim":     ("white",         (0.12, 0.05, 0.04), 0.10, 0.70, 40, 0.0, 1.0),
    "petal":         ("white",         (0.93, 0.92, 0.86), 0.00, 0.10, 8, 0.05, 1.0),
    "rose_petal":    ("white",         (0.46, 0.02, 0.05), 0.05, 0.15, 16, 0.02, 1.0),
    "rose_petal_in": ("white",         (0.30, 0.01, 0.03), 0.05, 0.45, 32, 0.0, 1.0),
    "flower_heart":  ("white",         (0.85, 0.62, 0.10), 0.00, 0.20, 16, 0.0, 1.0),
    "leaf":          ("white",         (0.16, 0.34, 0.12), 0.00, 0.40, 24, 0.0, 1.0),
    "water_dark":    ("white",         (0.05, 0.06, 0.05), 0.00, 1.60, 96, 0.0, 1.0),
    "vcd_case_0":    ("white",         (0.55, 0.12, 0.10), 0.00, 0.80, 48, 0.0, 1.0),
    "vcd_case_1":    ("white",         (0.12, 0.22, 0.45), 0.00, 0.80, 48, 0.0, 1.0),
    "vcd_case_2":    ("white",         (0.80, 0.78, 0.70), 0.00, 0.80, 48, 0.0, 1.0),
    "album":         ("white",         (0.30, 0.18, 0.10), 0.20, 0.30, 16, 0.0, 1.0),
    "hair":          ("white",         (0.10, 0.09, 0.08), 0.00, 0.20, 16, 0.0, 1.0),
    "shoe":          ("white",         (0.07, 0.06, 0.05), 0.00, 0.90, 48, 0.0, 1.0),
    "foot_shadow":   ("foot_shadow",   (1.0, 1.0, 1.0),    0.00, 0.00, 4, 0.0, 1.0),
    "somsak":        ("somsak",        (1.0, 1.0, 1.0),    0.00, 0.00, 4, 0.0, 1.0),
    "phum":          ("phum",          (1.0, 1.0, 1.0),    0.00, 0.00, 4, 0.0, 1.0),
    "ratri":         ("ratri",         (1.0, 1.0, 1.0),    0.00, 0.00, 4, 0.0, 1.0),
    "bua":           ("bua",           (1.0, 1.0, 1.0),    0.00, 0.00, 4, 0.0, 1.0),
    "faded":         ("faded",         (1.0, 1.0, 1.0),    0.00, 0.00, 4, 0.0, 1.0),
    "family_photo":  ("family",        (1.0, 1.0, 1.0),    0.00, 0.30, 32, 0.0, 1.0),
    "fan_blue":      ("white",         (0.10, 0.32, 0.60), 0.05, 0.80, 64, 0.0, 1.0),
    "chalk":         ("chalk_prone",   (1.0, 1.0, 1.0),    0.00, 0.00, 4, 0.12, 1.0),
    "blood":         ("blood",         (1.0, 1.0, 1.0),    0.00, 0.60, 40, 0.0, 1.0),
    "blood_letter":  ("blood_letter",  (1.0, 1.0, 1.0),    0.00, 0.50, 40, 0.0, 1.0),
    "moon":          ("moon_north",    (0.05, 0.075, 0.16), 0.00, 0.00, 4, 1.1, 1.0),
    "bag":           ("white",         (0.92, 0.95, 1.0),  0.00, 1.20, 80, 0.0, 0.30),
})
for _n in range(1, 9):
    MATERIALS[f"marker_{_n}"] = (f"marker_{_n}", (1.0, 1.0, 1.0), 0.0, 0.1, 8, 0.15, 1.0)


# ═════ [หมวด 8] ส่งค่าวัสดุและแสงเข้า shader ═════
TWO_SIDED = {"rose_petal", "rose_petal_in", "leaf"}   # วัสดุผิวบางที่ให้แสงสองหน้า


class Renderer:
    """ผูก shader + texture + วัสดุ"""

    def __init__(self, shader, tex_ids):
        self.shader = shader
        self.tex = tex_ids
        self.sepia = 0.0

    def begin(self, time_s, width, height, flash_on, lamp_power):
        s = self.shader
        s.use()
        s.set1i("tex", 0)
        s.set1i("grime", 1)
        s.set1f("time", time_s)
        s.set2f("viewport", width, height)
        s.set1f("flashOn", 1.0 if flash_on else 0.0)
        s.set1f("lampPower", lamp_power)
        s.set1f("sepia", self.sepia)

    def apply_material(self, name, highlight=0.0):
        texname, tint, grime_amt, spec, shin, emissive, alpha = MATERIALS[name]
        glActiveTexture(GL_TEXTURE1)
        glBindTexture(GL_TEXTURE_2D, self.tex["grime"])
        glActiveTexture(GL_TEXTURE0)
        glBindTexture(GL_TEXTURE_2D, self.tex[texname])
        s = self.shader
        s.set3f("tint", *tint)
        s.set1f("grimeAmt", grime_amt)
        s.set1f("specAmt", spec)
        s.set1f("shininess", max(1.0, shin))
        s.set1f("emissive", emissive)
        s.set1f("alpha", alpha)
        s.set1f("highlight", highlight)
        s.set1f("twoSided", 1.0 if name in TWO_SIDED else 0.0)

    def end(self):
        glUseProgram(0)

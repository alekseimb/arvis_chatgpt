"""Renderizador 3D por software (OpenGL 4.5 de Mesa llvmpipe; no necesita GPU).

Todo el mundo está hecho de piezas (cajas) como en los juegos de bloques. Cada pieza es una instancia:
rotación 3×3, posición, tamaño, color, capa de textura, emisión y modo de UV (0 escenario, 1 cara, 2 personaje).
Luz: cielo/suelo + luz principal con sombras (mapa de 2048, PCF 3×3) + hasta 8 luces puntuales (lámparas, linternas)
+ brillo especular suave (plástico) + luz de relleno desde la cámara + luz de contorno en los personajes + niebla.
Las aristas de cada bloque se oscurecen un poco (bisel) para que las siluetas se lean como piezas de juguete.
Después, un pase de etalonaje: exposición, tonos ACES, nitidez fina, contraste, saturación, viñeta suave, destello,
fundido y tramado fijo contra el bandeado (sin grano: el ruido animado ensucia la compresión).
Funciona igual en Linux (EGL, GitHub Actions) y en macOS (CGL).
"""
import math
import sys

import numpy as np

from . import texturas
from .config import MSAA, RH, RW

INST = 22   # floats por pieza: rot 9 · pos 3 · tam 3 · color 3 · capa 1 · emisión 1 · modo uv 1 · redondeo 1
CARA_FRACCION = 0.78   # parte de la cabeza que ocupa la cara pintada (rasgos más pequeños = más estilo «juego»)

_VS = """
#version 330
uniform mat4 u_vp;
uniform float u_tile[128];
in vec3 in_pos; in vec3 in_nrm;
in mat3 i_rot; in vec3 i_pos; in vec3 i_size; in vec3 i_col; in float i_layer; in float i_emis; in float i_uvm; in float i_rad;
out vec3 v_wpos; out vec3 v_n; out vec2 v_uv; out vec3 v_col; out vec3 v_lp; out vec3 v_ln;
flat out float v_layer; flat out float v_emis; flat out float v_uvm; flat out vec3 v_half; flat out float v_rad;
void main(){
  vec3 lp = in_pos * i_size;
  vec3 nl = in_nrm;
  if (i_rad > 0.0) {            // caja con aristas redondeadas (plástico de juguete)
    vec3 inner = max(i_size * 0.5 - vec3(i_rad), vec3(0.0));
    vec3 c = clamp(lp, -inner, inner);
    vec3 d = lp - c;
    float L = length(d);
    if (L > 1e-5) { nl = d / L; lp = c + nl * i_rad; }
  }
  vec3 wp = i_rot * lp + i_pos;
  v_wpos = wp; v_n = i_rot * nl; v_lp = lp; v_ln = nl; v_half = i_size * 0.5; v_rad = i_rad;
  vec3 an = abs(in_nrm);
  vec2 uv;
  if (i_uvm > 0.5 && i_uvm < 1.5) uv = vec2(in_pos.x + 0.5, 0.5 - in_pos.y);
  else if (an.x > 0.5) uv = vec2(lp.z, lp.y);
  else if (an.y > 0.5) uv = vec2(lp.x, lp.z);
  else uv = vec2(lp.x, lp.y);
  int L = int(i_layer + 0.5);
  if (i_uvm < 0.5 || i_uvm > 1.5) uv = uv / u_tile[L];
  v_uv = uv; v_layer = i_layer; v_col = i_col; v_emis = i_emis; v_uvm = i_uvm;
  gl_Position = u_vp * vec4(wp, 1.0);
}
"""

# modos de pieza (i_uvm): 0 escenario · 1 calcomanía con transparencia · 2 personaje · 4 cabeza con la cara pintada
# (proyección frontal sobre la cabeza redondeada) · 5 cielo (cúpula sin luz ni niebla)
_FS = """
#version 330
uniform sampler2DArray u_tex;
uniform sampler2D u_shadow;
uniform mat4 u_lvp;
uniform vec3 u_cam, u_sun_dir, u_sun_col, u_sky, u_ground, u_fog_col, u_fill, u_rim;
uniform vec3 u_cielo_alto, u_cielo_hor;
uniform float u_fog_den, u_nubes, u_estrellas, u_cara;
uniform int u_nl;
uniform vec4 u_lpos[8];
uniform vec3 u_lcol[8];
in vec3 v_wpos; in vec3 v_n; in vec2 v_uv; in vec3 v_col; in vec3 v_lp; in vec3 v_ln;
flat in float v_layer; flat in float v_emis; flat in float v_uvm; flat in vec3 v_half; flat in float v_rad;
out vec4 f_col;
float hash(vec2 p){ return fract(sin(dot(p, vec2(127.1, 311.7))) * 43758.5453); }
float ruido(vec2 p){
  vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y);
}
float fbm(vec2 p){ float a = 0.5, s = 0.0; for (int i = 0; i < 5; i++){ s += a * ruido(p); p *= 2.03; a *= 0.5; } return s; }
vec3 cielo(vec3 d){
  float h = clamp(d.y, 0.0, 1.0);
  vec3 col = mix(u_cielo_hor, u_cielo_alto, pow(h, 0.5));
  if (d.y < 0.0) col = mix(u_cielo_hor, u_fog_col, clamp(-d.y * 4.0, 0.0, 1.0));
  float sd = max(dot(d, -u_sun_dir), 0.0);
  col += u_sun_col * (pow(sd, 900.0) * 6.0 + pow(sd, 16.0) * 0.12) * (1.0 - u_estrellas);
  if (d.y > 0.0 && u_nubes > 0.0) {
    vec2 q = d.xz / (d.y + 0.08) * 1.6;
    float n = fbm(q + vec2(3.1, 7.7));
    float cub = smoothstep(0.46, 0.62, n) * smoothstep(0.0, 0.12, d.y);
    float lado = clamp(dot(normalize(vec3(d.x, 0.0, d.z) + 1e-4), -u_sun_dir) * 0.5 + 0.5, 0.0, 1.0);
    vec3 nube = mix(u_cielo_hor * 0.95 + vec3(0.12), vec3(1.35), smoothstep(0.5, 0.75, n) * (0.6 + 0.4 * lado));
    nube = mix(nube, u_cielo_hor * 0.9 + vec3(0.05), u_estrellas);
    col = mix(col, nube, cub * u_nubes);
  }
  if (u_estrellas > 0.0 && d.y > 0.05) {
    vec2 g = d.xz / (d.y + 0.3) * 260.0;
    vec2 cel = floor(g);
    float e = step(0.992, hash(cel)) * smoothstep(0.05, 0.3, d.y);
    e *= smoothstep(0.22, 0.05, length(fract(g) - 0.5)) * (0.6 + 0.4 * hash(cel + 7.0));
    col += vec3(e) * 1.6 * u_estrellas;
  }
  return col;
}
float sombra(vec3 wp, vec3 n){
  vec4 lp = u_lvp * vec4(wp + n * 0.025, 1.0);
  vec3 p = lp.xyz / lp.w * 0.5 + 0.5;
  if (p.x < 0.0 || p.x > 1.0 || p.y < 0.0 || p.y > 1.0 || p.z > 1.0) return 1.0;
  vec2 ts = 1.0 / vec2(textureSize(u_shadow, 0));
  float s = 0.0;
  for (int x = -1; x <= 1; x++) for (int y = -1; y <= 1; y++)
    s += (p.z - 0.0008 > texture(u_shadow, p.xy + vec2(x, y) * ts * 1.5).r) ? 0.0 : 1.0;
  return s / 9.0;
}
void main(){
  if (v_uvm > 4.5) { f_col = vec4(cielo(normalize(v_wpos - u_cam)), 1.0); return; }
  bool cara = v_uvm > 0.5 && v_uvm < 1.5;
  bool cabeza = v_uvm > 3.5 && v_uvm < 4.5;
  bool pj = v_uvm > 1.5 && v_uvm < 4.5;
  vec3 alb;
  float emis = v_emis;
  if (cabeza) {
    // la cara se pinta sobre la cabeza con una proyección frontal: sigue la curva de la cabeza redondeada
    alb = pow(v_col, vec3(2.2));
    float fa = 0.0;
    vec3 fc = vec3(0.0);
    if (v_ln.z > 0.15) {
      vec2 uvf = vec2(v_lp.x / (v_half.x * 2.0 * u_cara) + 0.5, 0.5 - (v_lp.y + v_half.y * 0.06) / (v_half.y * 2.0 * u_cara));
      if (uvf.x > 0.0 && uvf.x < 1.0 && uvf.y > 0.0 && uvf.y < 1.0) {
        vec4 t = texture(u_tex, vec3(uvf, v_layer));
        fa = t.a * smoothstep(0.15, 0.45, v_ln.z);
        fc = pow(t.rgb, vec3(2.2));
      }
    }
    alb = mix(alb, fc, fa);
    emis = v_emis * fa;
  } else {
    vec4 tx = texture(u_tex, vec3(v_uv, v_layer));
    if (cara && tx.a < 0.5) discard;
    alb = pow(cara ? tx.rgb : v_col * tx.rgb, vec3(2.2));
  }
  // bisel: las aristas de cada bloque recto se oscurecen un poco (las piezas redondeadas ya tienen su sombreado)
  if (!cara && !cabeza && v_rad <= 0.0 && v_emis < 0.5) {
    vec3 an = abs(v_ln);
    vec2 q = an.x > 0.5 ? v_lp.zy : (an.y > 0.5 ? v_lp.xz : v_lp.xy);
    vec2 h = an.x > 0.5 ? v_half.zy : (an.y > 0.5 ? v_half.xz : v_half.xy);
    vec2 d = h - abs(q);
    float e = min(d.x, d.y);
    float w = clamp(min(h.x, h.y) * (pj ? 0.16 : 0.10), 0.004, pj ? 0.028 : 0.04);
    float b = smoothstep(0.0, w, e);
    alb *= mix(pj ? 0.62 : 0.72, 1.0, b);
  }
  vec3 n = normalize(v_n);
  vec3 V = normalize(u_cam - v_wpos);
  float ks = cara ? 0.06 : (cabeza ? 0.22 : (pj ? 0.30 : 0.12));
  float sh = sombra(v_wpos, n);
  vec3 L = -u_sun_dir;
  vec3 lit = mix(u_ground, u_sky, n.y * 0.5 + 0.5);
  vec3 spec = u_sun_col * pow(max(dot(n, normalize(L + V)), 0.0), 56.0) * ks * sh;
  lit += u_sun_col * max(dot(n, L), 0.0) * sh;
  for (int i = 0; i < u_nl; i++) {
    vec3 dl = u_lpos[i].xyz - v_wpos;
    float dist = length(dl);
    vec3 l = dl / max(dist, 1e-4);
    float att = clamp(1.0 - dist / u_lpos[i].w, 0.0, 1.0);
    att *= att;
    lit += u_lcol[i] * att * (max(dot(n, l), 0.0) * 0.85 + 0.15);
    spec += u_lcol[i] * att * pow(max(dot(n, normalize(l + V)), 0.0), 40.0) * ks;
  }
  // luz de relleno desde la cámara (como en un plató): las caras se leen aunque sea de noche
  float dc = length(u_cam - v_wpos);
  lit += u_fill * (max(dot(n, V), 0.0) * 0.75 + 0.25) * clamp(1.0 - dc / 8.0, 0.0, 1.0);
  vec3 c = alb * lit * (1.0 - emis) + alb * emis * 1.6 + spec;
  // luz de contorno en los personajes: los separa del fondo
  if (pj || cara) c += u_rim * pow(1.0 - max(dot(n, V), 0.0), 4.0) * 0.35;
  float f = 1.0 - exp(-u_fog_den * dc);
  f_col = vec4(mix(c, u_fog_col, clamp(f, 0.0, 1.0)), 1.0);
}
"""

_VS_SOMBRA = """
#version 330
uniform mat4 u_vp;
in vec3 in_pos;
in mat3 i_rot; in vec3 i_pos; in vec3 i_size;
void main(){ gl_Position = u_vp * vec4(i_rot * (in_pos * i_size) + i_pos, 1.0); }
"""
_FS_SOMBRA = "#version 330\nvoid main(){}\n"

_VS_POST = """
#version 330
in vec2 in_xy; out vec2 v_uv;
void main(){ v_uv = in_xy * 0.5 + 0.5; gl_Position = vec4(in_xy, 0.0, 1.0); }
"""
_FS_POST = """
#version 330
uniform sampler2D u_img;
uniform float u_time, u_vig, u_sat, u_flash, u_fade, u_grain, u_exp, u_sharp, u_contrast;
uniform vec3 u_lift, u_gain;
in vec2 v_uv; out vec4 f_col;
vec3 tono(vec3 x){
  x *= u_exp;
  x = (x * (2.51 * x + 0.03)) / (x * (2.43 * x + 0.59) + 0.14);       // ACES (aprox.)
  return pow(clamp(x, 0.0, 1.0), vec3(1.0 / 2.2));
}
void main(){
  vec2 px = 1.0 / vec2(textureSize(u_img, 0));
  vec3 c = tono(texture(u_img, v_uv).rgb);
  if (u_sharp > 0.0) {   // nitidez fina (máscara de enfoque de 5 puntos)
    vec3 nb = tono(texture(u_img, v_uv + vec2(px.x, 0.0)).rgb) + tono(texture(u_img, v_uv - vec2(px.x, 0.0)).rgb)
             + tono(texture(u_img, v_uv + vec2(0.0, px.y)).rgb) + tono(texture(u_img, v_uv - vec2(0.0, px.y)).rgb);
    c = clamp(c + (c - nb * 0.25) * u_sharp, 0.0, 1.0);
  }
  c = (c - 0.5) * u_contrast + 0.5;
  float l = dot(c, vec3(0.2126, 0.7152, 0.0722));
  c = mix(vec3(l), c, u_sat) * u_gain + u_lift;
  vec2 q = v_uv - 0.5;
  c *= 1.0 - u_vig * dot(q * vec2(1.0, 0.7), q * vec2(1.0, 0.7)) * 2.6;
  if (u_grain > 0.0) {
    float g = fract(sin(dot(v_uv * 913.7 + floor(u_time * 8.0) * 7.31, vec2(12.9898, 78.233))) * 43758.5453);
    c += (g - 0.5) * u_grain;
  }
  c = mix(c, vec3(1.0), u_flash) * (1.0 - u_fade);
  // tramado ordenado fijo de 1/255: evita el bandeado de los degradados oscuros sin añadir ruido que se mueva
  ivec2 p = ivec2(gl_FragCoord.xy) % 4;
  int b[16] = int[16](0, 8, 2, 10, 12, 4, 14, 6, 3, 11, 1, 9, 15, 7, 13, 5);
  c += (float(b[p.y * 4 + p.x]) / 16.0 - 0.47) / 255.0;
  f_col = vec4(clamp(c, 0.0, 1.0), 1.0);
}
"""


def _cubo(div=1):
    """Cubo unidad. Con div > 1 cada cara se subdivide (más fino cerca de las aristas) para poder redondearlas."""
    caras = [((1, 0, 0), (0, 1, 0), (0, 0, 1)), ((-1, 0, 0), (0, 1, 0), (0, 0, -1)),
             ((0, 1, 0), (0, 0, 1), (1, 0, 0)), ((0, -1, 0), (0, 0, -1), (1, 0, 0)),
             ((0, 0, 1), (0, 1, 0), (-1, 0, 0)), ((0, 0, -1), (0, 1, 0), (1, 0, 0))]
    t = [-0.5 * math.cos(math.pi * k / div) for k in range(div + 1)]
    v = []
    for n, u, w in caras:
        n, u, w = map(np.array, (n, u, w))
        c = n * 0.5
        for i in range(div):
            for j in range(div):
                p = [c + u * t[i] + w * t[j], c + u * t[i] + w * t[j + 1], c + u * t[i + 1] + w * t[j + 1], c + u * t[i + 1] + w * t[j]]
                if np.dot(np.cross(p[1] - p[0], p[2] - p[0]), n) < 0:
                    p = p[::-1]
                for k in (0, 1, 2, 0, 2, 3):
                    v.extend(list(p[k]) + list(n))
    return np.array(v, dtype="f4")


def mira(eye, target, up=(0, 1, 0), roll=0.0):
    eye, target = np.asarray(eye, float), np.asarray(target, float)
    f = target - eye
    f /= np.linalg.norm(f) or 1
    up = np.asarray(up, float)
    if roll:
        r = np.cross(f, up)
        r /= np.linalg.norm(r)
        up = up * math.cos(roll) + r * math.sin(roll)
    s = np.cross(f, up)
    s /= np.linalg.norm(s) or 1
    u = np.cross(s, f)
    m = np.identity(4)
    m[0, :3], m[1, :3], m[2, :3] = s, u, -f
    m[:3, 3] = -m[:3, :3] @ eye
    return m


def perspectiva(fov_y_grados, aspecto, cerca=0.05, lejos=220.0):
    f = 1.0 / math.tan(math.radians(fov_y_grados) / 2)
    m = np.zeros((4, 4))
    m[0, 0], m[1, 1] = f / aspecto, f
    m[2, 2], m[2, 3] = (lejos + cerca) / (cerca - lejos), 2 * lejos * cerca / (cerca - lejos)
    m[3, 2] = -1
    return m


def ortho(l, r, b, t, n, f):
    m = np.identity(4)
    m[0, 0], m[1, 1], m[2, 2] = 2 / (r - l), 2 / (t - b), -2 / (f - n)
    m[0, 3], m[1, 3], m[2, 3] = -(r + l) / (r - l), -(t + b) / (t - b), -(f + n) / (f - n)
    return m


def _gl(m):
    return np.ascontiguousarray(m.T, dtype="f4").tobytes()


class Renderizador:
    def __init__(self, ancho=RW, alto=RH, muestras=MSAA, sombra=2048):
        import moderngl
        backend = "egl" if sys.platform.startswith("linux") else None
        self.ctx = moderngl.create_standalone_context(backend=backend) if backend else moderngl.create_standalone_context()
        self.W, self.H = ancho, alto
        ctx = self.ctx
        self.prog = ctx.program(vertex_shader=_VS, fragment_shader=_FS)
        self.prog_s = ctx.program(vertex_shader=_VS_SOMBRA, fragment_shader=_FS_SOMBRA)
        self.prog_p = ctx.program(vertex_shader=_VS_POST, fragment_shader=_FS_POST)
        capas, tiles = texturas.construir()
        n = capas.shape[0]
        self.tex = ctx.texture_array((texturas.T, texturas.T, n), 4, capas.tobytes())
        self.tex.build_mipmaps()
        self.tex.filter = (moderngl.LINEAR_MIPMAP_LINEAR, moderngl.LINEAR)
        self.tex.anisotropy = 4.0
        t = np.ones(128, "f4")
        t[:len(tiles)] = tiles
        self.prog["u_tile"].write(t.tobytes())
        self.vbo = ctx.buffer(_cubo().tobytes())
        self.vbo_r = ctx.buffer(_cubo(8).tobytes())             # para las piezas redondeadas
        self.ibo = ctx.buffer(reserve=INST * 4 * 4096, dynamic=True)
        self.ibo_r = ctx.buffer(reserve=INST * 4 * 512, dynamic=True)
        fmt_i = "9f 3f 3f 3f 1f 1f 1f 1f/i"
        nombres = ("i_rot", "i_pos", "i_size", "i_col", "i_layer", "i_emis", "i_uvm", "i_rad")
        self.vao = ctx.vertex_array(self.prog, [(self.vbo, "3f 3f", "in_pos", "in_nrm"), (self.ibo, fmt_i) + nombres])
        self.vao_r = ctx.vertex_array(self.prog, [(self.vbo_r, "3f 3f", "in_pos", "in_nrm"), (self.ibo_r, fmt_i) + nombres])
        self.vao_s = ctx.vertex_array(self.prog_s, [(self.vbo, "3f 12x", "in_pos"),
                                                    (self.ibo, "9f 3f 3f 28x/i", "i_rot", "i_pos", "i_size")])
        self.vao_sr = ctx.vertex_array(self.prog_s, [(self.vbo, "3f 12x", "in_pos"),
                                                     (self.ibo_r, "9f 3f 3f 28x/i", "i_rot", "i_pos", "i_size")])
        quad = ctx.buffer(np.array([-1, -1, 1, -1, -1, 1, 1, 1], "f4").tobytes())
        self.vao_p = ctx.vertex_array(self.prog_p, [(quad, "2f", "in_xy")])
        self.sombra_tex = ctx.depth_texture((sombra, sombra))
        self.sombra_tex.compare_func = ""
        self.sombra_tex.repeat_x = self.sombra_tex.repeat_y = False
        self.fbo_s = ctx.framebuffer(depth_attachment=self.sombra_tex)
        m = self.muestras = min(muestras, ctx.max_samples)
        self.fbo_ms = ctx.framebuffer(color_attachments=[ctx.renderbuffer((ancho, alto), 4, samples=m, dtype="f2")],
                                      depth_attachment=ctx.depth_renderbuffer((ancho, alto), samples=m))
        self.img = ctx.texture((ancho, alto), 4, dtype="f2")
        self.fbo_r = ctx.framebuffer(color_attachments=[self.img])
        self.fbo_out = ctx.framebuffer(color_attachments=[ctx.renderbuffer((ancho, alto), 3)])

    def dibujar(self, inst, cam, amb, post, n_sombra=None):
        """inst: array float32 [n, INST]; cam: dict eye/target/fov/roll; amb: luces y niebla; post: etalonaje.
        Devuelve los bytes RGB del fotograma (de abajo arriba: FFmpeg lo voltea con vflip)."""
        import moderngl
        ctx = self.ctx
        inst = np.asarray(inst, "f4")
        ns = len(inst) if n_sombra is None else n_sombra
        proy = np.arange(len(inst)) < ns
        red = inst[:, 21] > 0
        rectas = np.concatenate([inst[proy & ~red], inst[~proy & ~red]])
        redondas = np.concatenate([inst[proy & red], inst[~proy & red]])
        n, nr = len(rectas), len(redondas)
        ns_rect, ns_red = int((proy & ~red).sum()), int((proy & red).sum())
        for buf, arr in ((self.ibo, rectas), (self.ibo_r, redondas)):
            if len(arr) * INST * 4 > buf.size:
                buf.orphan(len(arr) * INST * 4 * 2)
            if len(arr):
                buf.write(np.ascontiguousarray(arr, "f4").tobytes())
        # 1) sombras desde la luz principal
        sd = np.asarray(amb["sol_dir"], float)
        sd = sd / np.linalg.norm(sd)
        c = np.asarray(amb.get("centro", (0, 0, 0)), float)
        r = amb.get("radio", 14.0)
        lv = mira(c - sd * 30, c, up=(0, 0, 1) if abs(sd[1]) > 0.95 else (0, 1, 0))
        lvp = ortho(-r, r, -r, r, 1, 60) @ lv
        self.fbo_s.use()
        self.fbo_s.clear(depth=1.0)
        ctx.enable(moderngl.DEPTH_TEST)
        ctx.disable(moderngl.CULL_FACE)
        self.prog_s["u_vp"].write(_gl(lvp))
        if ns_rect:
            self.vao_s.render(moderngl.TRIANGLES, instances=ns_rect)
        if ns_red:
            self.vao_sr.render(moderngl.TRIANGLES, instances=ns_red)
        # 2) escena
        self.fbo_ms.use()
        fc = amb["niebla_col"]
        self.fbo_ms.clear(*fc, 1.0)
        ctx.enable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)
        vp = perspectiva(cam.get("fov", 50), self.W / self.H) @ mira(cam["eye"], cam["target"], roll=cam.get("roll", 0.0))
        p = self.prog
        p["u_vp"].write(_gl(vp))
        p["u_lvp"].write(_gl(lvp))
        p["u_cam"].value = tuple(map(float, cam["eye"]))
        p["u_sun_dir"].value = tuple(map(float, sd))
        p["u_sun_col"].value = tuple(amb["sol_col"])
        p["u_sky"].value = tuple(amb["cielo"])
        p["u_ground"].value = tuple(amb["suelo"])
        p["u_fog_col"].value = tuple(fc)
        p["u_fog_den"].value = float(amb.get("niebla", 0.0))
        p["u_fill"].value = tuple(amb.get("relleno", (0.10, 0.10, 0.11)))
        p["u_rim"].value = tuple(amb.get("contorno", (0.30, 0.34, 0.42)))
        p["u_cielo_alto"].value = tuple(amb.get("cielo_alto", (0.12, 0.30, 0.80)))
        p["u_cielo_hor"].value = tuple(amb.get("cielo_horizonte", (0.60, 0.75, 0.95)))
        p["u_nubes"].value = float(amb.get("nubes", 0.0))
        p["u_estrellas"].value = float(amb.get("estrellas", 0.0))
        p["u_cara"].value = CARA_FRACCION
        luces = amb.get("luces", [])[:8]
        p["u_nl"].value = len(luces)
        lp = np.zeros((8, 4), "f4")
        lc = np.zeros((8, 3), "f4")
        for i, (pos, col, radio) in enumerate(luces):
            lp[i, :3], lp[i, 3], lc[i] = pos, radio, col
        p["u_lpos"].write(lp.tobytes())
        p["u_lcol"].write(lc.tobytes())
        self.tex.use(0)
        self.sombra_tex.use(1)
        p["u_tex"].value, p["u_shadow"].value = 0, 1
        if n:
            self.vao.render(moderngl.TRIANGLES, instances=n)
        if nr:
            self.vao_r.render(moderngl.TRIANGLES, instances=nr)
        ctx.copy_framebuffer(self.fbo_r, self.fbo_ms)
        # 3) etalonaje
        self.fbo_out.use()
        ctx.disable(moderngl.DEPTH_TEST | moderngl.CULL_FACE)
        self.img.use(0)
        q = self.prog_p
        q["u_img"].value = 0
        for k, d in (("u_time", 0.0), ("u_vig", 0.35), ("u_sat", 1.12), ("u_flash", 0.0), ("u_fade", 0.0),
                     ("u_grain", 0.0), ("u_exp", 1.1), ("u_sharp", 0.35), ("u_contrast", 1.04)):
            q[k].value = float(post.get(k[2:], d))
        q["u_lift"].value = tuple(post.get("lift", (0, 0, 0)))
        q["u_gain"].value = tuple(post.get("gain", (1, 1, 1)))
        self.vao_p.render(moderngl.TRIANGLE_STRIP)
        return self.fbo_out.read(components=3)


def proyectar(cam, punto, aspecto=RW / RH):
    """Coordenadas de pantalla (-1..1) de un punto del mundo con la cámara dada; z > 0 si está delante."""
    m = perspectiva(cam.get("fov", 50), aspecto) @ mira(cam["eye"], cam["target"], roll=cam.get("roll", 0.0))
    v = m @ np.array([punto[0], punto[1], punto[2], 1.0])
    if v[3] <= 1e-6:
        return (9.0, 9.0, -1.0)
    return (float(v[0] / v[3]), float(v[1] / v[3]), float(v[3]))


# ---------------------------------------------------------------- piezas
def rot_ypr(yaw=0.0, pitch=0.0, roll=0.0):
    """Rotación: yaw alrededor de Y, pitch alrededor de X, roll alrededor de Z (radianes)."""
    cy, sy, cp, sp, cr, sr = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch), math.cos(roll), math.sin(roll)
    ry = np.array([[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]])
    rx = np.array([[1, 0, 0], [0, cp, -sp], [0, sp, cp]])
    rz = np.array([[cr, -sr, 0], [sr, cr, 0], [0, 0, 1]])
    return ry @ rx @ rz


def pieza(pos, tam, color, mat="liso", rot=None, emision=0.0, uv=0.0, redondeo=0.0):
    """Una fila de instancia. color en 0–255 (sRGB) o 0–1. uv: 0 escenario, 1 calcomanía, 2 personaje,
    4 cabeza con cara pintada (mat = capa de la cara), 5 cielo. redondeo: radio de las aristas en metros."""
    col = np.asarray(color, float)
    if col.max() > 1.0:
        col = col / 255.0
    r = np.identity(3) if rot is None else rot
    capa = texturas.capa(mat) if isinstance(mat, str) else int(mat)
    # el shader lee la mat3 por columnas
    return np.concatenate([r.T.reshape(-1), pos, tam, col, [capa, emision, uv, redondeo]]).astype("f4")


def apilar(filas):
    filas = [f for f in filas if f is not None]
    return np.stack(filas).astype("f4") if filas else np.zeros((0, INST), "f4")

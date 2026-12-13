"""VISUAL DESIGNER · personajes originales hechos de bloques, siempre iguales en todos los vídeos.

Proporciones propias (cabeza cúbica grande, torso corto): estética de juego de bloques sin copiar los avatares
R6/R15 de Roblox. El aspecto de cada personaje (colores, pelo, accesorios, cara y voz) sale de datos/personajes.json.
"""
import json
import math
import os

import numpy as np

from .config import DATOS
from .render import pieza, rot_ypr

# medidas en metros (pivotes locales: +z es el frente del personaje)
PIERNA = (0.38, 0.85, 0.40)
TORSO = (0.80, 0.85, 0.42)
BRAZO = (0.34, 0.82, 0.36)
CABEZA = 0.64
CADERA_Y, HOMBRO_Y, CUELLO_Y = 0.85, 1.62, 1.70
ESTILOS_PELO = ["corto", "largo", "coleta", "pinchos", "rizado", "calvo", "mono"]
ACCESORIOS = ["gorra", "gafas", "mochila", "capucha", "auriculares", "bigote", "bufanda", "linterna", "movil", "gorro", "saco"]

_REPARTO = None


def reparto():
    global _REPARTO
    if _REPARTO is None:
        with open(os.path.join(DATOS, "personajes.json"), encoding="utf-8") as f:
            _REPARTO = {k: v for k, v in json.load(f).items() if not k.startswith("_")}
    return _REPARTO


def validar(pj_id, pj):
    errores = []
    for k in ("nombre", "piel", "camiseta", "pantalon", "zapatos", "pelo", "cara", "voz", "color_texto"):
        if k not in pj:
            errores.append("%s: falta «%s»" % (pj_id, k))
    if pj.get("pelo", {}).get("estilo") not in ESTILOS_PELO:
        errores.append("%s: estilo de pelo desconocido" % pj_id)
    for a in pj.get("accesorios", []):
        if a not in ACCESORIOS:
            errores.append("%s: accesorio desconocido «%s»" % (pj_id, a))
    return errores


def _pelo(estilo, col, M, c, e=1.0):
    """Piezas de pelo en el marco de la cabeza: M = rotación, c = centro de la cabeza (mundo)."""
    h = CABEZA / 2
    trozos = {
        "corto": [((0, h + 0.05, -0.02), (0.70, 0.13, 0.70)), ((0, 0.12, -h - 0.04), (0.70, 0.46, 0.10)),
                  ((0, h - 0.05, h - 0.02), (0.70, 0.10, 0.08))],
        "largo": [((0, h + 0.05, -0.02), (0.72, 0.13, 0.72)), ((0, -0.12, -h - 0.05), (0.74, 0.92, 0.12)),
                  ((h + 0.03, -0.02, -0.08), (0.08, 0.72, 0.54)), ((-h - 0.03, -0.02, -0.08), (0.08, 0.72, 0.54)),
                  ((0, h - 0.04, h - 0.02), (0.70, 0.10, 0.08))],
        "coleta": [((0, h + 0.05, -0.02), (0.70, 0.13, 0.70)), ((0, 0.12, -h - 0.04), (0.70, 0.46, 0.10)),
                   ((0, 0.05, -h - 0.20), (0.20, 0.44, 0.20)), ((0, h - 0.05, h - 0.02), (0.70, 0.10, 0.08))],
        "pinchos": [((0, h + 0.04, 0), (0.70, 0.10, 0.70)), ((-0.18, h + 0.16, 0.08), (0.18, 0.20, 0.18)),
                    ((0.18, h + 0.18, -0.05), (0.18, 0.24, 0.18)), ((0.0, h + 0.2, 0.18), (0.18, 0.22, 0.18)),
                    ((0, 0.12, -h - 0.04), (0.70, 0.46, 0.10))],
        "rizado": [((0, h + 0.1, -0.03), (0.80, 0.26, 0.80)), ((0, 0.08, -h - 0.06), (0.80, 0.56, 0.14)),
                   ((h + 0.04, 0.12, -0.05), (0.1, 0.4, 0.62)), ((-h - 0.04, 0.12, -0.05), (0.1, 0.4, 0.62))],
        "mono": [((0, h + 0.05, -0.02), (0.70, 0.13, 0.70)), ((0, h + 0.22, -0.1), (0.3, 0.24, 0.3)),
                 ((0, 0.12, -h - 0.04), (0.70, 0.46, 0.10))],
        "calvo": [],
    }[estilo]
    return [pieza(c + M @ (np.array(p) * e), tuple(np.array(s) * e), col, "pelo", rot=M, uv=2.0) for p, s in trozos]


RADIO_CABEZA = 0.16     # cabeza de 0,64 m con aristas de 16 cm: casi un cilindro, como en los juegos de bloques


def piezas(pj, estado):
    """estado: pos (x, z), yaw (rad), pose (de animacion.pose), expresion, linterna (bool), escala opcional."""
    p = estado["pose"]
    e = pj.get("escala", 1.0) * estado.get("escala", 1.0)
    x, z = estado["pos"]
    yaw = estado.get("yaw", 0.0)
    y0 = p["bob"] - 0.45 * p["agacha"] - 0.40 * p["sienta"] + 0.2 * p["cae"]
    R = rot_ypr(yaw) @ rot_ypr(0, -1.45 * p["cae"] + p["inclina"] * (1 - p["cae"]) + 0.3 * p["agacha"])
    raiz = np.array([x, y0 + estado.get("altura", 0.0), z])

    def mundo(v):
        return raiz + R @ (np.asarray(v, float) * e)

    out = []
    sz = lambda s: tuple(np.asarray(s) * e)
    # piernas
    for lado, ang in ((-1, p["pi"]), (1, p["pd"])):
        adel = ang + 1.2 * p["agacha"] + 1.55 * p["sienta"]
        Rl = rot_ypr(0, -adel)
        cadera = np.array([lado * 0.2, CADERA_Y, 0])
        centro = cadera + Rl @ np.array([0, -PIERNA[1] / 2 + 0.06, 0])
        out.append(pieza(mundo(centro), sz(PIERNA), pj["pantalon"], "vaquero", rot=R @ Rl, uv=2.0))
        pie = cadera + Rl @ np.array([0, -PIERNA[1] + 0.07, 0.03])
        out.append(pieza(mundo(pie), sz((0.40, 0.14, 0.46)), pj["zapatos"], "plastico", rot=R @ Rl, uv=2.0))
    # torso
    out.append(pieza(mundo((0, (CADERA_Y + HOMBRO_Y + 0.08) / 2, 0)), sz(TORSO), pj["camiseta"], pj.get("estampado", "tela"), rot=R, uv=2.0))
    # brazos
    linterna = estado.get("linterna") or "linterna" in pj.get("accesorios", [])
    for lado, (adel, abre) in ((-1, p["bi"]), (1, p["bd"])):
        Ra = rot_ypr(0, -adel, lado * abre)
        hombro = np.array([lado * 0.58, HOMBRO_Y, 0])
        centro = hombro + Ra @ np.array([0, -BRAZO[1] / 2 + 0.05, 0])
        out.append(pieza(mundo(centro), sz((BRAZO[0], BRAZO[1] - 0.22, BRAZO[2])), pj["camiseta"], pj.get("estampado", "tela"), rot=R @ Ra, uv=2.0))
        mano = hombro + Ra @ np.array([0, -BRAZO[1] + 0.13, 0])
        out.append(pieza(mundo(mano), sz((0.32, 0.24, 0.34)), pj["piel"], "plastico", rot=R @ Ra, uv=2.0))
        if lado == 1 and linterna:
            out.append(pieza(mundo(hombro + Ra @ np.array([0, -BRAZO[1] - 0.02, 0.12])), sz((0.12, 0.12, 0.36)),
                             (40, 40, 44), "metal", rot=R @ Ra))
        if lado == 1 and "movil" in pj.get("accesorios", []):
            out.append(pieza(mundo(hombro + Ra @ np.array([0, -BRAZO[1] - 0.04, 0.08])), sz((0.2, 0.3, 0.04)),
                             (30, 30, 36), "liso", rot=R @ Ra, emision=0.3))
    # cabeza
    Rh = R @ rot_ypr(p["cab_yaw"], -p["cab_pitch"])
    cuello = mundo((0, CUELLO_Y, 0))
    cabeza = cuello + Rh @ np.array([0, CABEZA / 2 + 0.01, 0]) * e
    expr = estado.get("expresion", "neutral")
    capa = "cara:%s:%s" % (pj["cara"], expr)
    emis = 0.95 if pj["cara"] == "brillo" else 0.0
    # cabeza redondeada con la cara pintada encima (estilo de animación de juego de bloques)
    out.append(pieza(cabeza, (CABEZA * e,) * 3, pj["piel"], capa, rot=Rh, emision=emis, uv=4.0, redondeo=RADIO_CABEZA * e))
    pelo = pj.get("pelo", {})
    out += _pelo(pelo.get("estilo", "calvo"), pelo.get("color", (0, 0, 0)), Rh, cabeza, e)
    acc = pj.get("color_accesorio", (40, 40, 40))
    h = CABEZA / 2 * e
    for a in pj.get("accesorios", []):
        if a == "gorra":
            out.append(pieza(cabeza + Rh @ np.array([0, h + 0.06, -0.01]), (0.72 * e, 0.16 * e, 0.72 * e), acc, "tela", rot=Rh, uv=2.0))
            out.append(pieza(cabeza + Rh @ np.array([0, h - 0.01, h + 0.14]), (0.62 * e, 0.05, 0.30 * e), acc, "tela", rot=Rh, uv=2.0))
        elif a == "gafas":
            out.append(pieza(cabeza + Rh @ np.array([0, 0.11 * e, h + 0.03]), (0.12 * e, 0.022, 0.02), acc, "liso", rot=Rh, uv=2.0))
            for lado in (-1, 1):   # solo la montura: los ojos se siguen viendo
                cx = lado * 0.16 * e
                for c, s in (((cx, 0.11 * e), (0.22 * e, 0.022)), ((cx, -0.07 * e), (0.22 * e, 0.022)),
                             ((cx + lado * 0.1 * e, 0.02 * e), (0.022, 0.2 * e))):
                    out.append(pieza(cabeza + Rh @ np.array([c[0], c[1], h + 0.03]), (s[0], s[1], 0.02), acc, "liso", rot=Rh, uv=2.0))
        elif a == "capucha":
            for c, s in (((0, h + 0.06, -0.02), (0.78, 0.12, 0.80)), ((0, 0.02, -h - 0.07), (0.78, 0.74, 0.12)),
                         ((h + 0.06, 0.02, -0.02), (0.12, 0.74, 0.74)), ((-h - 0.06, 0.02, -0.02), (0.12, 0.74, 0.74))):
                out.append(pieza(cabeza + Rh @ (np.array(c) * e), tuple(np.array(s) * e), acc, "tela", rot=Rh, uv=2.0))
        elif a == "auriculares":
            out.append(pieza(cabeza + Rh @ np.array([0, h + 0.07, 0]), (0.74 * e, 0.06, 0.1), acc, "liso", rot=Rh, uv=2.0))
            for lado in (-1, 1):
                out.append(pieza(cabeza + Rh @ np.array([lado * (h + 0.05), 0.04, 0]), (0.1, 0.26 * e, 0.26 * e), acc, "liso", rot=Rh, uv=2.0))
        elif a == "bigote":
            out.append(pieza(cabeza + Rh @ np.array([0, -0.13 * e, h + 0.02]), (0.3 * e, 0.07 * e, 0.04), acc, "tela", rot=Rh, uv=2.0))
        elif a == "mochila":
            out.append(pieza(mundo((0, 1.28, -0.33)), sz((0.6, 0.62, 0.24)), acc, "tela", rot=R, uv=2.0))
        elif a == "gorro":       # gorro de lana ceñido
            out.append(pieza(cabeza + Rh @ np.array([0, h - 0.02, -0.01]), (0.72 * e, 0.34 * e, 0.72 * e), acc, "tela", rot=Rh, uv=2.0,
                             redondeo=0.14 * e))
            out.append(pieza(cabeza + Rh @ np.array([0, h - 0.14 * e, 0]), (0.74 * e, 0.09 * e, 0.74 * e), acc, "tela", rot=Rh, uv=2.0))
        elif a == "saco":        # saco del botín a la espalda
            out.append(pieza(mundo((0.05, 1.3, -0.42)), sz((0.62, 0.78, 0.46)), (214, 190, 140), "tela", rot=R, uv=2.0,
                             redondeo=0.2 * e))
            out.append(pieza(mundo((0.05, 1.74, -0.42)), sz((0.18, 0.14, 0.18)), (180, 150, 100), "tela", rot=R, uv=2.0))
        elif a == "bufanda":
            out.append(pieza(mundo((0, 1.66, 0)), sz((0.86, 0.14, 0.5)), acc, "tela", rot=R, uv=2.0))
    # aristas redondeadas en todo el cuerpo (plástico de juguete, como en las animaciones de juegos de bloques)
    for f in out:
        if 1.5 < f[20] < 2.5 and f[21] == 0:
            f[21] = min(0.06, 0.2 * float(min(f[12:15])))
    return out


def punto_cabeza(pj, estado):
    """Centro aproximado de la cabeza en el mundo (para encuadrar)."""
    e = pj.get("escala", 1.0)
    p = estado["pose"]
    x, z = estado["pos"]
    y = (CUELLO_Y + CABEZA / 2) * e + p["bob"] - 0.45 * p["agacha"] - 0.40 * p["sienta"]
    if p["cae"] > 0.5:
        y = 0.35
    return np.array([x, y + estado.get("altura", 0.0), z])


def frente(yaw):
    return np.array([math.sin(yaw), 0.0, math.cos(yaw)])

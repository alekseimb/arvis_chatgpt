"""VISUAL DESIGNER · escenarios originales y reutilizables, construidos por código con piezas.

Cada escenario admite una variante (dia, tarde, noche, apagon) y una semilla: la semilla cambia colores y la
posición de algunos muebles, así dos historias en el mismo sitio no se ven idénticas.
Devuelve un Escenario con: piezas fijas, luces, ambiente (sol, cielo, niebla), marcas con nombre para colocar a
los personajes, límites para la cámara, planos generales y el etalonaje del sitio.
"""
import math
import random

import numpy as np

from .render import apilar, pieza, rot_ypr

ESCENARIOS = ["dormitorio", "pasillo", "aula", "bosque", "hospital", "sotano", "salon", "calle", "parque"]
VARIANTES = ["dia", "tarde", "noche", "apagon"]


class Escenario:
    def __init__(self, nombre, variante):
        self.nombre, self.variante = nombre, variante
        self.filas, self.luces, self.marcas, self.planos = [], [], {}, []
        self.lim = (-5, 5, -5, 5, 3.0)            # xmin, xmax, zmin, zmax, techo
        self.amb = {}
        self.post = {}
        self.sonido = "interior"
        self.parpadean = []                        # índices de luces que pueden parpadear
        self.sin_sombra = []                       # piezas que no proyectan sombra (techos)
        self.exterior = False                      # con cielo (cúpula con degradado, nubes, sol o estrellas)

    def caja(self, pos, tam, color, mat="liso", yaw=0.0, emision=0.0, roll=0.0, redondeo=0.0):
        rot = rot_ypr(yaw, 0.0, roll) if (yaw or roll) else None
        self.filas.append(pieza(pos, tam, color, mat, rot=rot, emision=emision, redondeo=redondeo))

    def luz(self, pos, color, radio, parpadea=False):
        if parpadea:
            self.parpadean.append(len(self.luces))
        self.luces.append((tuple(pos), tuple(color), radio))

    def marca(self, nombre, x, z, yaw=0.0):
        self.marcas[nombre] = (x, z, yaw)

    def piezas(self):
        """(piezas que proyectan sombra, piezas que no): el render dibuja la sombra solo con las primeras."""
        extra = list(self.sin_sombra)
        if self.exterior:   # cúpula del cielo: caja de 220 m vista desde dentro (tamaño negativo = caras hacia dentro)
            extra.append(pieza((0, 0, 0), (-220.0, 220.0, 220.0), (1, 1, 1), "liso", uv=5.0))
        return apilar(self.filas), apilar(extra)


def _tono(rng, base, var=18):
    return tuple(int(max(0, min(255, c + rng.randint(-var, var)))) for c in base)


def _ambiente(e, variante, interior=True):
    """Luz y etalonaje por momento del día. Pensado para pantallas de móvil: de noche se mantiene el tono azul,
    pero las caras y los personajes se leen (luz de relleno desde la cámara y luz de contorno)."""
    noche = variante in ("noche", "apagon")
    if variante == "dia":
        e.amb = dict(sol_dir=(-0.45, -1, -0.35), sol_col=(1.5, 1.4, 1.25), cielo=(0.55, 0.6, 0.7), suelo=(0.25, 0.22, 0.2),
                     niebla_col=(0.62, 0.72, 0.86), niebla=0.010, relleno=(0.06, 0.06, 0.06), contorno=(0.32, 0.36, 0.42))
        e.post = dict(sat=1.15, vig=0.25, exp=1.05, contrast=1.05)
    elif variante == "tarde":
        e.amb = dict(sol_dir=(-0.8, -0.45, -0.3), sol_col=(1.6, 0.95, 0.55), cielo=(0.45, 0.38, 0.45), suelo=(0.22, 0.16, 0.14),
                     niebla_col=(0.78, 0.55, 0.45), niebla=0.013, relleno=(0.09, 0.08, 0.07), contorno=(0.55, 0.38, 0.26))
        e.post = dict(gain=(1.03, 0.99, 0.95), sat=1.15, vig=0.3, exp=1.05, contrast=1.05)
    else:
        if interior:
            e.amb = dict(sol_dir=(-0.35, -1, 0.45), sol_col=(0.30, 0.36, 0.58), cielo=(0.09, 0.10, 0.16),
                         suelo=(0.04, 0.04, 0.06), niebla_col=(0.025, 0.03, 0.06), niebla=0.025)
        else:
            e.amb = dict(sol_dir=(-0.35, -1, 0.45), sol_col=(0.42, 0.5, 0.85), cielo=(0.11, 0.13, 0.22),
                         suelo=(0.04, 0.04, 0.06), niebla_col=(0.035, 0.045, 0.09), niebla=0.04)
        e.amb.update(relleno=(0.12, 0.13, 0.17), contorno=(0.20, 0.30, 0.55))
        e.post = dict(gain=(0.95, 1.0, 1.1), sat=1.05, vig=0.45, exp=1.2 if interior else 1.4, contrast=1.08)
    if not interior:
        e.exterior = True
        if variante == "dia":
            e.amb.update(cielo_alto=(0.02, 0.12, 0.62), cielo_horizonte=(0.32, 0.56, 0.95), nubes=1.0, estrellas=0.0,
                         niebla_col=(0.45, 0.62, 0.9), niebla=0.0035)
            e.post.update(sat=1.22, exp=1.08, contrast=1.06)
        elif variante == "tarde":
            e.amb.update(cielo_alto=(0.16, 0.24, 0.62), cielo_horizonte=(1.0, 0.62, 0.42), nubes=0.75, estrellas=0.0,
                         niebla_col=(0.9, 0.6, 0.48), niebla=0.006)
        else:
            e.amb.update(cielo_alto=(0.012, 0.018, 0.06), cielo_horizonte=(0.06, 0.08, 0.2), nubes=0.35,
                         estrellas=1.0)
    if variante == "apagon":
        e.amb["sol_col"] = (0.14, 0.16, 0.28)
        e.amb["relleno"] = (0.11, 0.12, 0.17)
        e.post["exp"] = 1.35
    return noche


# ------------------------------------------------------------------ muebles reutilizables
def habitacion(e, an, fo, al, suelo, paredes, mat_suelo="madera", mat_pared="papel", techo=(225, 225, 225)):
    e.caja((0, -0.1, 0), (an + 0.4, 0.2, fo + 0.4), suelo, mat_suelo)
    e.sin_sombra.append(pieza((0, al + 0.1, 0), (an + 0.4, 0.2, fo + 0.4), techo, "liso"))
    e.caja((0, al / 2, -fo / 2 - 0.1), (an + 0.4, al, 0.2), paredes, mat_pared)
    e.caja((0, al / 2, fo / 2 + 0.1), (an + 0.4, al, 0.2), paredes, mat_pared)
    e.caja((-an / 2 - 0.1, al / 2, 0), (0.2, al, fo + 0.4), paredes, mat_pared)
    e.caja((an / 2 + 0.1, al / 2, 0), (0.2, al, fo + 0.4), paredes, mat_pared)
    e.caja((0, 0.06, -fo / 2 + 0.02), (an, 0.12, 0.06), (240, 240, 240), "liso")  # rodapié
    e.lim = (-an / 2 + 0.35, an / 2 - 0.35, -fo / 2 + 0.35, fo / 2 - 0.35, al - 0.15)


def ventana(e, x, y, z, an, al, noche, yaw=0.0):
    cielo = (40, 60, 110) if noche else (170, 210, 255)
    e.caja((x, y, z), (an, al, 0.06), cielo, "ventana", yaw=yaw, emision=0.85 if not noche else 0.55)
    e.caja((x, y - al / 2 - 0.05, z), (an + 0.2, 0.1, 0.2), (235, 235, 235), "liso", yaw=yaw)


def puerta(e, x, z, yaw, color=(120, 80, 50)):
    e.caja((x, 1.05, z), (1.0, 2.1, 0.1), color, "madera", yaw=yaw)
    d = np.array([math.cos(yaw), 0, -math.sin(yaw)]) * 0.35
    e.caja((x + d[0], 1.0, z + d[2]), (0.08, 0.08, 0.16), (220, 190, 60), "metal", yaw=yaw)


def lampara(e, x, y, z, color=(1.7, 1.25, 0.75), radio=6.0, parpadea=False, techo=False):
    if techo:
        e.caja((x, y, z), (0.5, 0.08, 0.5), (255, 245, 220), "liso", emision=1.0)
    else:
        e.caja((x, y - 0.25, z), (0.08, 0.5, 0.08), (60, 60, 60), "metal")
        e.caja((x, y + 0.08, z), (0.36, 0.26, 0.36), (255, 230, 170), "tela", emision=0.9)
    e.luz((x, y, z), color, radio, parpadea)


def arbol(e, rng, x, z, alto=None, noche=False):
    alto = alto or rng.uniform(3.2, 5.0)
    e.caja((x, alto * 0.35, z), (0.45, alto * 0.7, 0.45), (92, 64, 44), "corteza")
    verde = _tono(rng, (40, 96, 46) if not noche else (24, 52, 34), 14)
    for k in range(3):
        s = 2.0 - k * 0.5
        e.caja((x + rng.uniform(-0.2, 0.2), alto * 0.62 + k * 0.75, z + rng.uniform(-0.2, 0.2)), (s, 0.9, s), verde, "hojas",
               yaw=rng.uniform(0, 1.5))


def cama(e, x, z, yaw, color):
    e.caja((x, 0.25, z), (1.3, 0.5, 2.2), (140, 100, 70), "madera", yaw=yaw)
    e.caja((x, 0.55, z), (1.25, 0.12, 2.1), color, "tela", yaw=yaw)
    d = np.array([math.sin(yaw), 0, math.cos(yaw)])
    e.caja((x - d[0] * 0.8, 0.68, z - d[2] * 0.8), (0.9, 0.16, 0.4), (245, 245, 245), "tela", yaw=yaw)


def mesa(e, x, z, yaw, an=1.4, fo=0.7, al=0.78, color=(150, 110, 75)):
    e.caja((x, al, z), (an, 0.06, fo), color, "madera", yaw=yaw)
    for sx in (-1, 1):
        for sz in (-1, 1):
            off = rot_ypr(yaw) @ np.array([sx * (an / 2 - 0.06), 0, sz * (fo / 2 - 0.06)])
            e.caja((x + off[0], al / 2, z + off[2]), (0.06, al, 0.06), color, "madera")


def silla(e, x, z, yaw, color=(90, 90, 100)):
    e.caja((x, 0.45, z), (0.48, 0.06, 0.48), color, "liso", yaw=yaw)
    off = rot_ypr(yaw) @ np.array([0, 0, -0.22])
    e.caja((x + off[0], 0.75, z + off[2]), (0.48, 0.6, 0.05), color, "liso", yaw=yaw)
    for sx in (-1, 1):
        for sz in (-1, 1):
            o = rot_ypr(yaw) @ np.array([sx * 0.2, 0, sz * 0.2])
            e.caja((x + o[0], 0.22, z + o[2]), (0.05, 0.45, 0.05), (60, 60, 60), "metal")


def estanteria(e, x, z, yaw, rng, an=1.6, al=2.0):
    e.caja((x, al / 2, z), (an, al, 0.4), (110, 80, 55), "madera", yaw=yaw)
    for k in range(4):
        y = 0.3 + k * 0.45
        for j in range(5):
            if rng.random() < 0.7:
                off = rot_ypr(yaw) @ np.array([-an / 2 + 0.2 + j * 0.3, 0, 0.12])
                e.caja((x + off[0], y + 0.12, z + off[2]), (0.12, 0.3, 0.22), _tono(rng, (150, 80, 60), 70), "tela", yaw=yaw)


# ------------------------------------------------------------------ escenarios
def _dormitorio(e, rng, v):
    noche = _ambiente(e, v)
    habitacion(e, 6.4, 7.0, 3.0, _tono(rng, (170, 120, 80)), _tono(rng, (170, 190, 215), 30))
    cama(e, -1.9, -1.6, 0.0, _tono(rng, (60, 90, 170), 50))
    mesa(e, 2.2, -3.0, 0.0, 1.5, 0.7)
    silla(e, 2.2, -2.35, math.pi)
    e.caja((2.0, 1.0, -3.1), (0.6, 0.4, 0.05), (20, 20, 26), "liso", emision=0.6)       # monitor
    e.caja((2.9, 1.1, 0.8), (0.9, 2.2, 0.6), _tono(rng, (190, 160, 120)), "madera")      # armario
    e.caja((0.2, 0.012, 0.2), (2.6, 0.02, 1.8), _tono(rng, (190, 60, 70), 40), "moqueta")
    ventana(e, -0.6, 1.8, -3.48, 1.6, 1.1, noche)
    puerta(e, -3.15, 1.8, math.pi / 2)
    if v != "apagon":
        lampara(e, 2.6, 1.15, -3.0, radio=5.0, parpadea=True)
        lampara(e, 0, 2.95, 0, color=(1.1, 1.0, 0.9) if not noche else (0.25, 0.22, 0.18), radio=8.0, techo=True)
    e.luz((-0.6, 1.8, -2.8), (0.25, 0.32, 0.6) if noche else (1.0, 1.1, 1.2), 5.0)
    e.marca("cama", -1.9, -0.9, 0.0)
    e.marca("escritorio", 2.2, -1.9, math.pi)
    e.marca("puerta", -2.4, 1.8, math.pi / 2)
    e.marca("ventana", -0.6, -2.6, math.pi)
    e.marca("centro", 0.3, 0.2, 0.3)
    e.marca("armario", 2.1, 1.0, -math.pi / 2)
    e.planos = [((2.6, 2.5, 3.0), (-0.6, 1.0, -1.5)), ((-2.7, 2.3, 2.8), (0.8, 1.0, -1.2))]


def _pasillo(e, rng, v):
    noche = _ambiente(e, v)
    an, fo = 4.2, 16.0
    habitacion(e, an, fo, 3.2, _tono(rng, (200, 200, 190), 10), _tono(rng, (200, 214, 200), 20), "baldosa", "azulejo")
    col_t = _tono(rng, (60, 110, 170), 40)
    for z in np.arange(-7.0, 7.0, 0.75):
        if abs(z - 2.2) < 0.6:
            continue
        e.caja((-an / 2 + 0.3, 1.0, z), (0.5, 2.0, 0.7), col_t, "taquilla")
        if abs(z + 3.4) > 0.6:
            e.caja((an / 2 - 0.3, 1.0, z), (0.5, 2.0, 0.7), col_t, "taquilla")
    puerta(e, an / 2 - 0.06, -3.4, -math.pi / 2, (150, 120, 90))
    for k, z in enumerate((-6.0, -2.0, 2.0, 6.0)):
        on = v != "apagon" or k == 1
        e.caja((0, 3.15, z), (0.4, 0.06, 1.6), (240, 250, 255), "liso", emision=0.95 if on else 0.0)
        if on:
            e.luz((0, 2.9, z), (1.3, 1.4, 1.5) if not noche else (0.7, 0.8, 0.85), 6.5, parpadea=True)
    e.caja((0, 1.2, -fo / 2 + 0.06), (2.0, 1.2, 0.05), (90, 140, 190), "ventana", emision=0.4)
    e.lim = (-1.2, 1.2, -fo / 2 + 0.4, fo / 2 - 0.4, 3.0)
    # marcas en diagonal y a 1,5–2 m: las parejas que hablan quedan de lado a la cámara, no en fila
    for nombre, x, z in (("fondo", -0.45, -5.5), ("medio", -0.5, -0.7), ("taquilla", 0.55, 0.6), ("entrada", 0.4, 5.5),
                         ("esquina", -0.5, 3.0)):
        e.marca(nombre, x, z, math.pi)
    e.marca("puerta", 1.0, -3.4, -math.pi / 2)
    e.marca("centro", 0.5, -2.0, math.pi)
    e.planos = [((0.4, 1.9, 7.4), (0, 1.2, -4.0)), ((-1.3, 2.6, -6.8), (0.5, 1.0, 1.0))]
    e.sonido = "zumbido"


def _aula(e, rng, v):
    noche = _ambiente(e, v)
    habitacion(e, 8.0, 8.0, 3.2, _tono(rng, (180, 160, 130)), _tono(rng, (235, 220, 180), 20), "baldosa", "liso")
    e.caja((0, 1.6, -3.95), (4.0, 1.4, 0.06), (30, 60, 45), "pizarra")
    mesa(e, -2.4, -2.6, 0.0, 1.6, 0.8, color=(120, 90, 60))
    for i, x in enumerate((-2.4, 0.0, 2.4)):
        for j, z in enumerate((-0.6, 1.2, 3.0)):
            mesa(e, x, z, 0.0, 1.1, 0.6, 0.72, color=(200, 170, 120))
            silla(e, x, z + 0.55, math.pi, _tono(rng, (70, 110, 170), 40))
    for z in (-2.0, 0.6, 3.2):
        ventana(e, 3.98, 1.9, z, 1.6, 1.3, noche, yaw=math.pi / 2)
        e.luz((3.2, 1.9, z), (0.3, 0.35, 0.6) if noche else (1.0, 1.05, 1.1), 4.5)
    if v != "apagon":
        lampara(e, 0, 3.15, -1, color=(1.2, 1.2, 1.15), radio=9, techo=True, parpadea=True)
    e.marca("pizarra", 0.0, -3.0, 0.0)
    e.marca("profesor", -2.4, -1.9, 0.0)
    e.marca("pupitre", 0.0, 1.85, math.pi)
    e.marca("pupitre2", 2.4, 3.65, math.pi)
    e.marca("puerta", -3.4, 3.3, math.pi / 2)
    e.marca("centro", 1.2, 0.3, math.pi)
    e.planos = [((3.2, 2.6, 3.6), (-1.0, 1.0, -2.0)), ((-3.3, 2.4, -3.2), (1.0, 1.0, 2.0))]


def _bosque(e, rng, v):
    noche = _ambiente(e, v, interior=False)
    e.amb["niebla"] = 0.06 if noche else 0.035
    e.caja((0, -0.1, 0), (40, 0.2, 40), _tono(rng, (70, 100, 55) if not noche else (40, 60, 40), 10), "cesped")
    e.caja((0, 0.005, 0), (1.6, 0.02, 40), (110, 90, 65), "tierra")
    for _ in range(46):
        x, z = rng.uniform(-14, 14), rng.uniform(-16, 16)
        if abs(x) < 2.2:
            continue
        arbol(e, rng, x, z, noche=noche)
    e.caja((5.5, 1.4, -6.0), (4.0, 2.8, 3.2), (100, 70, 50), "madera")              # cabaña
    e.caja((5.5, 3.0, -6.0), (4.4, 0.4, 3.6), (70, 50, 40), "madera")
    e.caja((4.2, 1.5, -4.38), (0.7, 0.6, 0.05), (255, 200, 120), "ventana", emision=0.9 if noche else 0.2)
    e.luz((4.2, 1.5, -3.6), (1.4, 0.9, 0.4), 4.5, parpadea=True)
    e.luz((0, 9, 6), (0.2, 0.25, 0.45) if noche else (0.8, 0.8, 0.7), 22)
    e.lim = (-6, 6, -12, 12, 6)
    for nombre, z in (("camino_lejos", -8.0), ("camino", -2.0), ("claro", 2.5), ("entrada", 8.0)):
        e.marca(nombre, 0.0, z, math.pi)
    e.marca("cabana", 3.6, -3.9, math.pi / 2)
    e.marca("arboles", -2.6, 0.5, math.pi / 2)
    e.marca("centro", 0.0, 0.0, math.pi)
    e.planos = [((1.5, 2.2, 9.0), (0, 1.2, -2.0)), ((-3.5, 3.5, -1.0), (2.5, 1.0, -5.0))]
    e.amb["radio"] = 18.0
    e.sonido = "viento"


def _hospital(e, rng, v):
    _ambiente(e, "noche" if v == "dia" else v)
    an, fo = 4.0, 18.0
    habitacion(e, an, fo, 3.0, (150, 160, 150), _tono(rng, (150, 180, 165), 12), "baldosa", "azulejo", techo=(170, 170, 160))
    for z in (-6, -1, 4):
        e.caja((-1.1, 0.55, z), (0.8, 0.12, 2.0), (215, 215, 220), "tela", yaw=0.08)
        e.caja((-1.1, 0.3, z), (0.7, 0.5, 1.8), (140, 145, 150), "metal", yaw=0.08)
    for z in (-4.0, 1.5, 6.0):
        puerta(e, an / 2 - 0.06, z, -math.pi / 2, (90, 120, 110))
        e.caja((an / 2 - 0.12, 1.55, z), (0.04, 0.35, 0.4), (40, 70, 60), "ventana", emision=0.2)
    for k, z in enumerate((-7.0, -2.5, 2.0, 6.5)):
        on = (v != "apagon") or k == 2
        e.caja((0, 2.95, z), (0.4, 0.06, 1.4), (220, 255, 230), "liso", emision=0.9 if on else 0.05)
        if on:
            e.luz((0, 2.7, z), (0.55, 0.85, 0.6), 6.0, parpadea=True)
    e.caja((0, 2.0, -8.95), (1.0, 0.3, 0.05), (40, 200, 90), "liso", emision=1.0)        # salida
    e.luz((0, 2.0, -8.3), (0.2, 0.9, 0.35), 3.0)
    e.post.update(gain=(0.94, 1.04, 0.97), sat=0.9, vig=0.5)
    for nombre, x, z in (("fondo", 0.4, -6.5), ("camilla", 0.2, -2.5), ("medio", -0.3, 0.5), ("entrada", 0.4, 7.0),
                         ("pasillo", 0.6, 1.8)):
        e.marca(nombre, x, z, math.pi)
    e.marca("puerta", 1.2, 1.5, -math.pi / 2)
    e.marca("centro", 0.5, -1.0, math.pi)
    e.lim = (-1.4, 1.6, -8.6, 8.6, 2.85)
    e.planos = [((0.6, 1.8, 8.4), (0, 1.3, -4.0)), ((-1.2, 2.5, -8.0), (0.4, 1.0, 1.0))]
    e.sonido = "zumbido"


def _sotano(e, rng, v):
    _ambiente(e, "noche" if v == "dia" else v)
    habitacion(e, 7.0, 7.0, 2.6, (120, 118, 115), (130, 128, 124), "hormigon", "hormigon", techo=(90, 90, 90))
    for k in range(7):
        e.caja((-2.4, 0.15 + k * 0.32, 3.4 - k * 0.32), (1.2, 0.3, 0.32), (110, 85, 60), "madera")   # escalera
    estanteria(e, 3.0, -2.6, -math.pi / 2, rng, 2.4, 2.0)
    for _ in range(9):
        s = rng.uniform(0.35, 0.7)
        e.caja((rng.uniform(-3.0, 1.5), s / 2, rng.uniform(-3.2, -1.6)), (s, s, s), _tono(rng, (160, 120, 80), 25), "madera",
               yaw=rng.uniform(0, 1))
    e.caja((0.5, 0.9, -3.2), (1.2, 1.8, 0.8), (70, 70, 72), "metal")             # caldera
    e.caja((0.5, 0.6, -2.78), (0.3, 0.2, 0.02), (255, 120, 30), "liso", emision=1.0)
    e.luz((0.5, 0.7, -2.4), (1.2, 0.45, 0.1), 3.0, parpadea=True)
    if v != "apagon":
        e.caja((0, 2.35, 0), (0.12, 0.18, 0.12), (255, 240, 200), "liso", emision=1.0)
        e.luz((0, 2.2, 0), (1.5, 1.2, 0.8), 6.0, parpadea=True)
    e.post.update(gain=(1.04, 0.99, 0.93), sat=0.95)
    e.marca("escalera", -2.4, 1.6, math.pi)
    e.marca("caldera", 0.5, -2.0, math.pi)
    e.marca("cajas", -1.2, -1.0, math.pi)
    e.marca("estanteria", 2.2, -1.6, -math.pi / 2)
    e.marca("centro", 0.3, 0.5, math.pi)
    e.marca("fondo", 0.7, 2.7, math.pi)       # añadida el 13/12/2026: junto a la pared del fondo, detrás del centro
    e.planos = [((2.6, 2.1, 2.9), (-0.8, 0.8, -1.8)), ((-2.8, 1.9, -2.8), (1.0, 0.8, 1.5))]


def _salon(e, rng, v):
    noche = _ambiente(e, v)
    habitacion(e, 7.4, 7.0, 3.0, _tono(rng, (160, 115, 80)), _tono(rng, (220, 200, 170), 25))
    sofa = _tono(rng, (90, 110, 150), 45)
    e.caja((0, 0.3, 1.6), (2.6, 0.6, 1.0), sofa, "tela")
    e.caja((0, 0.75, 2.05), (2.6, 0.9, 0.25), sofa, "tela")
    for sx in (-1, 1):
        e.caja((sx * 1.25, 0.55, 1.6), (0.25, 0.5, 1.0), sofa, "tela")
    mesa(e, 0, 0.2, 0, 1.2, 0.7, 0.42)
    e.caja((0, 0.55, -3.3), (2.4, 1.1, 0.5), (60, 45, 35), "madera")             # mueble tele
    e.caja((0, 1.55, -3.3), (2.0, 1.1, 0.08), (15, 15, 20), "liso", emision=0.75 if v != "apagon" else 0.0)
    e.luz((0, 1.5, -2.6), (0.4, 0.5, 0.9), 4.5, parpadea=True)
    e.caja((3.1, 0.35, -2.8), (0.5, 0.7, 0.5), (180, 120, 90), "liso")           # maceta
    e.caja((3.1, 1.2, -2.8), (0.9, 1.1, 0.9), (60, 120, 60), "hojas")
    ventana(e, -3.68, 1.7, -0.5, 2.0, 1.4, noche, yaw=math.pi / 2)
    e.luz((-3.0, 1.7, -0.5), (0.3, 0.35, 0.6) if noche else (1.1, 1.1, 1.15), 5.0)
    puerta(e, 3.68, 2.2, -math.pi / 2)
    if v != "apagon":
        lampara(e, -2.6, 1.5, 2.5, radio=5.5)
    e.marca("sofa", 0.0, 1.45, math.pi)
    e.marca("tele", 0.0, -2.3, 0.0)
    e.marca("ventana", -2.8, -0.5, -math.pi / 2)
    e.marca("puerta", 2.9, 2.2, -math.pi / 2)
    e.marca("centro", 0.5, -0.9, math.pi)
    e.planos = [((2.8, 2.3, -2.6), (-0.8, 0.9, 1.2)), ((-2.9, 2.4, 2.9), (0.8, 1.0, -1.5))]


FACHADAS = [(236, 160, 120), (246, 214, 140), (150, 200, 220), (240, 150, 160), (170, 210, 150), (250, 240, 225),
            (200, 170, 230), (245, 190, 110)]
BANDERINES = [(235, 64, 52), (250, 196, 40), (70, 170, 90), (60, 140, 230), (240, 130, 190), (255, 255, 255)]


def _edificio(e, rng, sx, z, noche):
    """Casa de pueblo de colores: fachada enlucida, entramado de madera en el piso alto, ventanas con marco blanco y
    contraventanas, jardineras con flores, tejado a dos aguas de teja y algún toldo."""
    ancho, fondo = 6.4, 6.0
    pisos = rng.choice([2, 2, 3])
    alto = 1.4 + 2.0 * pisos
    col = FACHADAS[rng.randrange(len(FACHADAS))]
    x = sx * 9.0
    cara = sx * 5.97                     # plano de la fachada que da a la calle
    e.caja((x, alto / 2, z), (fondo, alto, ancho), col, "estuco")
    e.caja((sx * 6.0, 0.35, z), (0.1, 0.7, ancho), _tono(rng, (150, 130, 115), 15), "ladrillo")   # zócalo
    madera = (95, 62, 40)
    for k in range(pisos):
        yy = 1.6 + 2.0 * k
        if k == pisos - 1 and pisos >= 2:    # entramado en el piso alto
            for zz in (z - ancho / 2 + 0.1, z, z + ancho / 2 - 0.1):
                e.caja((cara - sx * 0.02, yy + 0.2, zz), (0.08, 2.0, 0.14), madera, "madera")
            e.caja((cara - sx * 0.02, yy - 0.75, z), (0.08, 0.14, ancho), madera, "madera")
        for j in range(3):
            zz = z - 2.0 + j * 2.0
            lit = noche and rng.random() < 0.45
            e.caja((cara + sx * 0.0, yy, zz), (0.06, 1.0, 0.9), (255, 210, 140) if lit else (60, 90, 130), "ventana",
                   emision=0.9 if lit else 0.12)
            e.caja((cara + sx * 0.02, yy, zz), (0.03, 1.16, 1.06), (245, 245, 240), "liso")         # marco
            if rng.random() < 0.6:
                cv = _tono(rng, (60, 120, 80) if rng.random() < 0.5 else (60, 90, 150), 20)
                for lado in (-1, 1):
                    e.caja((cara - sx * 0.03, yy, zz + lado * 0.72), (0.05, 1.0, 0.42), cv, "madera")
            if k >= 1 or rng.random() < 0.4:      # jardinera con flores
                e.caja((cara - sx * 0.12, yy - 0.62, zz), (0.24, 0.2, 1.0), (120, 80, 50), "madera")
                for f in range(4):
                    fc = BANDERINES[rng.randrange(5)]
                    e.caja((cara - sx * 0.12, yy - 0.46, zz - 0.36 + f * 0.24), (0.14, 0.14, 0.14), fc, "liso")
    # tejado a dos aguas (cumbrera a lo largo de la calle)
    teja = _tono(rng, (170, 70, 50), 20)
    for lado in (-1, 1):
        e.caja((x + lado * fondo / 4, alto + 0.85, z), (fondo / 2 + 0.6, 0.18, ancho + 0.5), teja, "teja", roll=-lado * 0.52)
    e.caja((x + sx * 1.2, alto + 1.4, z + 1.6), (0.6, 1.4, 0.6), (150, 110, 95), "ladrillo")       # chimenea
    if rng.random() < 0.5:   # toldo de tienda en la planta baja
        tc = BANDERINES[rng.randrange(4)]
        e.caja((cara - sx * 0.55, 2.45, z), (1.1, 0.08, 3.2), tc, "tela", roll=sx * 0.35)


def _banderines(e, rng, z, y=5.0):
    """Cuerda de banderines de colores de un lado a otro de la calle (rombos: medio rombo asoma por debajo)."""
    e.caja((0, y, z), (11.8, 0.03, 0.03), (240, 240, 240), "liso")
    n = 15
    for k in range(n):
        x = -5.6 + k * (11.2 / (n - 1))
        caida = 0.35 * (1 - (x / 5.8) ** 2)              # la cuerda cuelga un poco en el centro
        c = BANDERINES[(k + int(z)) % len(BANDERINES)]
        e.caja((x, y - caida - 0.05, z), (0.36, 0.36, 0.02), c, "tela", roll=math.pi / 4)


def _calle(e, rng, v):
    noche = _ambiente(e, v, interior=False)
    e.caja((0, -0.16, 0), (200, 0.2, 200), (92, 140, 70) if not noche else (34, 50, 40), "cesped")   # campo hasta los montes
    e.caja((0, -0.1, 0), (40, 0.2, 76), (160, 150, 138), "adoquin")
    for sx in (-1, 1):
        e.caja((sx * 4.0, 0.08, 0), (2.4, 0.16, 76), (190, 185, 175), "hormigon")
        e.caja((sx * 2.82, 0.09, 0), (0.12, 0.18, 76), (120, 118, 112), "hormigon")             # bordillo
    for sx in (-1, 1):
        for z in np.arange(-35, 36, 7.0):
            _edificio(e, rng, sx, z, noche)
    for z in (-9.0, -3.0, 3.5, 9.5):
        _banderines(e, rng, z, y=5.2 if z != 3.5 else 5.0)
    # montañas lejanas al fondo de la calle (cajas muy redondeadas que la bruma suaviza)
    for zz, xx, an, al, col in ((-72, -8, 50, 22, (80, 150, 60)), (-86, 18, 60, 48, (150, 130, 108)),
                                (72, 10, 54, 24, (80, 150, 60)), (88, -16, 64, 52, (150, 130, 108))):
        e.filas.append(pieza((xx, al / 2 - 6, zz), (an, al, 18), col if not noche else (34, 40, 58),
                             "cesped" if col[1] > 135 else "hormigon", redondeo=min(an, al) * 0.45))
    for z in (-10.0, -2.0, 6.0):
        e.caja((3.2, 2.0, z), (0.12, 4.0, 0.12), (60, 60, 66), "metal")
        e.caja((2.8, 4.0, z), (0.9, 0.12, 0.3), (60, 60, 66), "metal")
        e.caja((2.5, 3.92, z), (0.4, 0.06, 0.25), (255, 230, 170), "liso", emision=1.0 if noche and v != "apagon" else 0.1)
        if noche and v != "apagon":
            e.luz((2.5, 3.7, z), (1.7, 1.3, 0.7), 9.0, parpadea=(z == -2.0))
    e.caja((-1.8, 0.7, -4.0), (1.8, 1.0, 4.0), _tono(rng, (160, 40, 40), 60), "metal")      # coche
    e.caja((-1.8, 1.45, -4.2), (1.6, 0.6, 2.2), (40, 50, 70), "ventana", emision=0.1)
    e.lim = (-4.5, 4.5, -14, 14, 6)
    for nombre, x, z in (("acera", 3.6, 2.0), ("acera_lejos", 3.6, -8.0), ("coche", -0.5, -4.0), ("cruce", 0.0, 4.0)):
        e.marca(nombre, x, z, math.pi)
    e.marca("portal", 5.0, -6.0, -math.pi / 2)
    e.marca("centro", 1.5, 0.0, math.pi)
    # marcas añadidas el 13/12/2026 (no cambian las anteriores): entrada por el fondo de la acera, junto al portal,
    # una esquina para hablar en la acera y un sitio justo detrás de quien está junto al portal
    e.marca("entrada", 3.9, -10.6, 0.0)
    e.marca("acera_portal", 3.9, -8.0, math.pi / 2)
    e.marca("esquina", 2.1, 3.5, math.pi)
    e.marca("detras", 3.25, -9.4, 0.0)
    e.planos = [((-2.5, 2.2, 8.0), (2.0, 1.4, -3.0)), ((3.6, 5.5, -12.0), (0, 0.5, 0.0))]
    e.amb["radio"] = 18.0
    e.sonido = "viento" if noche else "ciudad"


def _parque(e, rng, v):
    noche = _ambiente(e, v, interior=False)
    e.caja((0, -0.1, 0), (40, 0.2, 40), _tono(rng, (80, 130, 65) if not noche else (40, 66, 40), 10), "cesped")
    e.caja((0, 0.005, 0), (2.0, 0.02, 40), (190, 170, 130), "tierra")
    for _ in range(18):
        x, z = rng.uniform(-14, 14), rng.uniform(-14, 14)
        if abs(x) > 3.5:
            arbol(e, rng, x, z, noche=noche)
    for z in (-4.0, 3.0):
        e.caja((2.2, 0.45, z), (0.6, 0.08, 1.8), (140, 100, 60), "madera")
        e.caja((2.45, 0.75, z), (0.08, 0.5, 1.8), (140, 100, 60), "madera")
    e.caja((-3.0, 1.2, -2.0), (0.12, 2.4, 0.12), (200, 60, 60), "metal")             # columpio
    e.caja((-3.0, 1.2, 0.2), (0.12, 2.4, 0.12), (200, 60, 60), "metal")
    e.caja((-3.0, 2.4, -0.9), (0.15, 0.15, 2.5), (200, 60, 60), "metal")
    e.caja((-3.0, 0.55, -0.9), (0.5, 0.06, 0.35), (60, 60, 60), "metal")
    for z in (-8.0, 1.0, 9.0):
        e.caja((1.6, 1.8, z), (0.1, 3.6, 0.1), (40, 40, 44), "metal")
        e.caja((1.6, 3.6, z), (0.35, 0.3, 0.35), (255, 235, 180), "liso", emision=1.0 if noche and v != "apagon" else 0.1)
        if noche and v != "apagon":
            e.luz((1.6, 3.3, z), (1.5, 1.2, 0.75), 8.0, parpadea=(z == 1.0))
    e.lim = (-6, 6, -12, 12, 6)
    for nombre, z in (("camino_lejos", -8.0), ("camino", -2.5), ("banco", 3.0), ("entrada", 8.0)):
        e.marca(nombre, 0.2, z, math.pi)
    e.marca("columpio", -2.2, -0.9, -math.pi / 2)
    e.marca("centro", 0.0, 0.0, math.pi)
    e.planos = [((2.0, 2.0, 9.0), (-1.0, 1.2, -2.0)), ((-4.5, 3.2, 5.0), (0.5, 0.8, -2.0))]
    e.amb["radio"] = 18.0
    e.sonido = "grillos" if noche else "pajaros"


_CONSTRUCTORES = {"dormitorio": _dormitorio, "pasillo": _pasillo, "aula": _aula, "bosque": _bosque,
                  "hospital": _hospital, "sotano": _sotano, "salon": _salon, "calle": _calle, "parque": _parque}


def crear(nombre, variante="noche", semilla=0):
    if nombre not in _CONSTRUCTORES:
        raise ValueError("Escenario desconocido: %s (hay: %s)" % (nombre, ", ".join(ESCENARIOS)))
    if variante not in VARIANTES:
        variante = "noche"
    e = Escenario(nombre, variante)
    _CONSTRUCTORES[nombre](e, random.Random("%s|%s|%s" % (nombre, variante, semilla)), variante)
    e.amb.setdefault("centro", ((e.lim[0] + e.lim[1]) / 2, 0.0, (e.lim[2] + e.lim[3]) / 2))
    e.amb.setdefault("radio", max(e.lim[1] - e.lim[0], e.lim[3] - e.lim[2]) / 2 + 2)
    return e

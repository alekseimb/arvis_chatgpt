"""ROBLOX CAMERA · cámaras virtuales: tipos de plano, movimiento y temblor.

Cada plano es una función del tiempo normalizado (0–1) que devuelve ojo, objetivo, campo de visión y giro.
La cámara nunca sale de los límites del escenario (no atraviesa paredes).
"""
import math

import numpy as np

from .config import RH, RW

TIPOS = ["general", "medio", "primer_plano", "dos", "hombro", "contrapicado", "picado", "revelacion", "seguimiento",
         "detalle", "pov", "orbita", "fija"]


def _suave(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)


def _ruido(t, semilla, f=1.0):
    s = semilla * 12.9898
    return (math.sin(t * f * 2.1 + s) * 0.5 + math.sin(t * f * 3.7 + s * 1.7) * 0.3 + math.sin(t * f * 7.3 + s * 0.3) * 0.2)


def _lateral(d, ang):
    c, s = math.cos(ang), math.sin(ang)
    return np.array([d[0] * c + d[2] * s, d[1], -d[0] * s + d[2] * c])


def _limitar(eye, lim, objetivo):
    x0, x1, z0, z1, techo = lim
    e = np.array(eye, float)
    e[0] = min(max(e[0], x0), x1)
    e[2] = min(max(e[2], z0), z1)
    e[1] = min(max(e[1], 0.35), techo)
    if np.linalg.norm(e - objetivo) < 0.6:
        d = e - objetivo
        d = d / (np.linalg.norm(d) or 1)
        e = objetivo + d * 0.6
    return e


def plano(tipo, u, dur, foco, otros, lim, semilla=0, temblor=0.0, punto=None, planos_set=None, ajuste=(0.0, 1.0), vivo=True):
    """u: progreso 0–1 del plano; foco: dict cabeza (np 3), frente (np 3); otros: lista de cabezas.
    punto: objetivo opcional (marca de detalle). Devuelve dict eye, target, fov, roll."""
    H = foco["cabeza"]
    F = foco["frente"] / (np.linalg.norm(foco["frente"]) or 1)
    lado = 1 if semilla % 2 == 0 else -1
    abajo = np.array([0, -1, 0.0])
    fov = 52.0
    roll = 0.0
    if tipo == "general" and planos_set:
        eye0, tg = planos_set[semilla % len(planos_set)]
        eye0, tg = np.array(eye0, float), np.array(tg, float)
        eye = eye0 + (tg - eye0) * 0.10 * _suave(u)
        target = tg + np.array([0.3 * lado * (u - 0.5), 0, 0])
        fov = 58
    elif tipo == "primer_plano":
        d = 2.25 - 0.3 * _suave(u)
        eye = H + _lateral(F, lado * 0.32) * d + np.array([0, 0.02, 0])
        target = H + np.array([0, -0.04, 0])
        fov = 46
    elif tipo == "dos" and otros:
        # en 9:16 los dos personajes se escalonan en profundidad: uno cerca (de tres cuartos) y el otro al fondo
        B = otros[0]
        d = H - B
        sep = max(0.8, np.linalg.norm(d))
        d = d / sep
        perp = np.cross(d, np.array([0, 1.0, 0]))
        eye = B - d * (1.5 + 0.12 * sep) + perp * 1.15 * lado + np.array([0, 0.25, 0]) + d * 0.2 * _suave(u)
        target = H * 0.62 + B * 0.38 + abajo * 0.35
        fov = 56
    elif tipo == "hombro" and otros:
        B = otros[0]
        d = H - B
        d = d / (np.linalg.norm(d) or 1)
        perp = np.cross(d, np.array([0, 1.0, 0]))
        eye = B - d * 1.3 + perp * 0.72 * lado + np.array([0, 0.18, 0]) + d * 0.15 * _suave(u)
        target = H + abajo * 0.05
        fov = 48
    elif tipo == "contrapicado":
        eye = H + _lateral(F, lado * 0.4) * 2.7 + np.array([0, -1.3, 0])
        target = H + np.array([0, 0.2, 0])
        fov = 56
    elif tipo == "picado":
        eye = H + _lateral(F, lado * 0.3) * 2.6 + np.array([0, 1.7, 0])
        target = H + abajo * 0.6
        fov = 54
    elif tipo == "revelacion":
        k = _suave(min(1.0, u / 0.55))
        d = 5.4 - 3.0 * k
        eye = H + _lateral(F, lado * 0.15) * d + np.array([0, 0.1 - 0.1 * k, 0])
        target = H + abajo * (0.25 * (1 - k))
        fov = 50
        temblor = max(temblor, 0.6 * (1 - abs(u - 0.55) * 2) if u > 0.35 else 0.0)
    elif tipo == "seguimiento":
        eye = H - F * 3.0 + _lateral(F, math.pi / 2) * 1.0 * lado + np.array([0, 0.4, 0])
        target = H + F * 1.5 + abajo * 0.3
        fov = 56
    elif tipo == "detalle" and punto is not None:
        P = np.array(punto, float)
        dirp = P - H
        dirp[1] = 0
        dirp = dirp / (np.linalg.norm(dirp) or 1)
        eye = P - dirp * (1.8 - 0.4 * _suave(u)) + np.array([0, 0.25, 0])
        target = P
        fov = 48
    elif tipo == "pov" and (otros or punto is not None):
        T = np.array(punto, float) if punto is not None else otros[0]
        eye = H + np.array([0, 0.02, 0]) + (T - H) * 0.08 * _suave(u)
        target = T
        fov = 60
        temblor = max(temblor, 0.25)
    elif tipo == "orbita":
        ang = lado * (0.6 * u - 0.3) + 0.25 * lado
        eye = H + _lateral(F, ang) * 3.0 + abajo * 0.2
        target = H + abajo * 0.3
        fov = 52
    else:   # medio (y respaldo de cualquier tipo sin datos)
        d = 3.4 - 0.35 * _suave(u)
        eye = H + _lateral(F, lado * 0.38) * d + abajo * 0.25
        target = H + abajo * 0.38
        fov = 52
    if tipo == "seguimiento" and (ajuste[0] or ajuste[1] != 1.0):
        # en el seguimiento el punto de mira va por delante del personaje: se gira toda la cámara alrededor de su
        # cabeza para que siga en el mismo sitio del encuadre (girar alrededor del punto de mira lo sacaba de cuadro)
        eye = H + _lateral(np.asarray(eye, float) - H, ajuste[0]) * ajuste[1]
        target = H + _lateral(np.asarray(target, float) - H, ajuste[0])
    elif tipo != "general" and (ajuste[0] or ajuste[1] != 1.0):
        piv = np.array(target, float)
        eye = piv + _lateral(np.asarray(eye, float) - piv, ajuste[0]) * ajuste[1]
    if tipo not in ("general", "detalle", "pov"):
        target = _reencuadrar(np.asarray(eye, float), target, H, fov)
    if not vivo:
        return {"eye": np.asarray(eye, float), "target": np.asarray(target, float), "fov": fov, "roll": 0.0}
    # cámara en mano: siempre un poco viva; más con el temblor de los sustos
    t = u * dur
    amp = 0.012 + 0.07 * temblor
    eye = eye + np.array([_ruido(t, semilla, 1.0), _ruido(t, semilla + 3, 1.1), _ruido(t, semilla + 7, 0.9)]) * amp
    target = target + np.array([_ruido(t, semilla + 11, 1.3), _ruido(t, semilla + 13, 1.2), 0]) * amp * 0.6
    if temblor > 0.3:
        eye = eye + np.array([math.sin(t * 61), math.sin(t * 53), math.sin(t * 47)]) * 0.025 * temblor
        roll = 0.03 * temblor * math.sin(t * 29)
    eye = _limitar(eye, lim, target)
    return {"eye": eye, "target": target, "fov": fov, "roll": roll}


def fija(ojo, H, u, dur, semilla=0, temblor=0.0, lim=None):
    """Cámara quieta en un punto del escenario (una marca) que mira a la cabeza del personaje en foco y se acerca
    muy despacio. Sirve para que un personaje se gire hacia ella («mira_camara»)."""
    ojo = np.asarray(ojo, float)
    eye = ojo + (H - ojo) * 0.14 * _suave(u)
    target = H + np.array([0, -0.12, 0])
    t = u * dur
    amp = 0.008 + 0.05 * temblor
    eye = eye + np.array([_ruido(t, semilla, 0.7), _ruido(t, semilla + 3, 0.8), _ruido(t, semilla + 7, 0.6)]) * amp
    if lim is not None:
        eye = _limitar(eye, lim, target)
    return {"eye": eye, "target": target, "fov": 44, "roll": 0.0}


def en_pantalla(eye, target, punto, fov, aspecto=RW / RH, roll=0.0):
    """Coordenadas de pantalla (−1..1) de un punto visto desde eye→target; None si queda detrás de la cámara."""
    f = np.asarray(target, float) - np.asarray(eye, float)
    f = f / (np.linalg.norm(f) or 1)
    r = np.cross(f, np.array([0, 1.0, 0]))
    r = r / (np.linalg.norm(r) or 1)
    u = np.cross(r, f)
    v = np.asarray(punto, float) - np.asarray(eye, float)
    z = float(v @ f)
    if z <= 1e-3:
        return None
    th = math.tan(math.radians(fov) / 2)
    return float(v @ r) / z / (th * aspecto), float(v @ u) / z / th


def _reencuadrar(eye, target, H, fov, margen=0.78):
    """Red de seguridad: si la cabeza del personaje en foco se sale del encuadre (personajes que se mueven durante
    el plano, giros de ajuste), el punto de mira se acerca a ella hasta que vuelve a quedar dentro."""
    target = np.asarray(target, float)
    for _ in range(10):
        p = en_pantalla(eye, target, H, fov)
        if p is not None and abs(p[0]) <= margen and abs(p[1]) <= margen:
            break
        target = target + (H - target) * 0.4
    return target


CANDIDATOS = [0.0, 0.35, -0.35, 0.7, -0.7, 1.05, -1.05, 1.45, -1.45, 1.9, -1.9, math.pi]


def obstaculos(filas):
    """Cajas de un escenario como AABB (centro, semiejes) para comprobar si algo tapa la vista."""
    if not len(filas):
        return np.zeros((0, 3)), np.zeros((0, 3))
    rot = filas[:, :9].reshape(-1, 3, 3)            # columnas guardadas por filas → R^T
    c = filas[:, 9:12]
    half = filas[:, 12:15] / 2
    ext = np.einsum("nij,nj->ni", np.abs(rot.transpose(0, 2, 1)), half)
    util = (c[:, 1] + ext[:, 1] > 0.25) & (ext[:, 0] < 6) & (ext[:, 2] < 6)    # fuera suelo, alfombras y paredes
    return c[util], ext[util]


def _corta(a, b, c, e):
    """¿El segmento a→b atraviesa alguna caja? (método de las losas, vectorizado)."""
    if not len(c):
        return False
    d = b - a
    with np.errstate(divide="ignore", invalid="ignore"):
        inv = np.where(np.abs(d) > 1e-9, 1.0 / d, 1e9)
        t1 = (c - e - a) * inv
        t2 = (c + e - a) * inv
    tmin = np.max(np.minimum(t1, t2), axis=1)
    tmax = np.min(np.maximum(t1, t2), axis=1)
    return bool(np.any((tmax >= np.maximum(tmin, 0.02)) & (tmin <= 0.92)))


def _dentro(eye, lim, margen=0.15):
    x0, x1, z0, z1, techo = lim
    return x0 + margen <= eye[0] <= x1 - margen and z0 + margen <= eye[2] <= z1 - margen and 0.3 <= eye[1] <= techo


CARA = {"medio", "primer_plano", "contrapicado", "picado", "revelacion", "orbita"}
FRENTE = [0.0, 0.35, -0.35, 0.7, -0.7, 1.05, -1.05]
ESPALDA = [1.45, -1.45, 1.9, -1.9, math.pi]


def ajustar(tipo, foco, otros, lim, obst, otros_cuerpos, semilla, punto=None, planos_set=None):
    """Una vez por plano: giro alrededor del sujeto y factor de distancia que dejan la cámara dentro del escenario
    y con la vista libre (sin muebles ni otros personajes delante). Primero se acerca la cámara sin perder el frente;
    si en un plano de cara solo queda sitio por detrás, devuelve None y el director cambia de plano."""
    if tipo == "general":
        return (0.0, 1.0)
    c, e = obst
    if otros_cuerpos:
        c = np.vstack([c, np.array([[x, 1.0, z] for x, z in otros_cuerpos])])
        e = np.vstack([e, np.tile([0.42, 1.0, 0.42], (len(otros_cuerpos), 1))])

    def libre(ang, k):
        for u in (0.0, 1.0):
            cam = plano(tipo, u, 1.0, foco, otros, lim, semilla, 0.0, punto, planos_set, (ang, k), vivo=False)
            if not _dentro(cam["eye"], lim) or _corta(cam["eye"], cam["target"], c, e):
                return False
        return True

    for ang in FRENTE:
        for k in (1.0, 0.85, 0.7, 0.55):
            if libre(ang, k):
                return (ang, k)
    if tipo in CARA:
        return None
    for ang in ESPALDA:
        for k in (1.0, 0.85, 0.7, 0.55):
            if libre(ang, k):
                return (ang, k)
    return (0.0, 0.5)

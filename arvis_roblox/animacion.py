"""Animación procedural de los personajes (sin capturas ni archivos de terceros).

Cada acción devuelve los ángulos de las articulaciones en un instante. Convención: «adelante» positivo = la
extremidad va hacia delante; «abre» positivo = el brazo se separa del cuerpo. Radianes.
"""
import math

ACCIONES = ["quieto", "habla", "camina", "corre", "asustado", "mira", "senala", "agacha", "cae", "salta",
            "saluda", "brazos_cruzados", "sienta", "rie", "tapa_cara", "tiembla", "escucha", "susurra", "frota", "mira_suelo"]
EN_MOVIMIENTO = {"camina": 1.25, "corre": 3.2}     # metros por segundo


def _base():
    return {"bob": 0.0, "inclina": 0.0, "cab_yaw": 0.0, "cab_pitch": 0.0, "bi": [0.0, 0.08], "bd": [0.0, 0.08],
            "pi": 0.0, "pd": 0.0, "agacha": 0.0, "sienta": 0.0, "cae": 0.0}


def pose(accion, t, fase=0.0, intensidad=1.0):
    """Pose de la acción en el segundo t (desde que empezó). fase desincroniza a dos personajes iguales."""
    p = _base()
    tt = t + fase
    respira = math.sin(2 * math.pi * tt / 3.1)
    p["bob"] = 0.012 * respira
    p["bi"] = [0.04 * respira, 0.08]
    p["bd"] = [-0.04 * respira, 0.08]
    p["cab_yaw"] = 0.06 * math.sin(tt * 0.7) + 0.03 * math.sin(tt * 1.9)
    a = accion
    if a == "habla" or a == "susurra":
        p["cab_pitch"] = 0.07 * math.sin(tt * 2 * math.pi * 1.6)
        g = 0.5 + 0.5 * math.sin(tt * 3.1)
        p["bd"] = [0.35 + 0.35 * g * intensidad, 0.18]
        p["bi"] = [0.1 + 0.15 * math.sin(tt * 2.3), 0.12]
        if a == "susurra":
            p["inclina"] = 0.12
            p["cab_pitch"] += 0.1
    elif a in EN_MOVIMIENTO:
        f = 1.8 if a == "camina" else 2.8
        amp_p, amp_b = (0.55, 0.45) if a == "camina" else (0.95, 0.9)
        s = math.sin(2 * math.pi * f * tt)
        p["pi"], p["pd"] = amp_p * s, -amp_p * s
        p["bi"], p["bd"] = [-amp_b * s, 0.1], [amp_b * s, 0.1]
        p["bob"] = (0.035 if a == "camina" else 0.08) * abs(math.cos(2 * math.pi * f * tt))
        p["inclina"] = 0.04 if a == "camina" else 0.2
        p["cab_yaw"] *= 0.3
    elif a == "asustado":
        tr = 0.06 * math.sin(tt * 38) * intensidad
        p["bi"], p["bd"] = [2.45 + tr, 0.35], [2.45 - tr, 0.35]
        p["inclina"] = -0.12
        p["cab_pitch"] = -0.08
        p["bob"] += 0.01 * math.sin(tt * 30)
    elif a == "mira":
        p["cab_yaw"] = 0.75 * math.sin(2 * math.pi * tt / 2.6)
        p["cab_pitch"] = -0.05
    elif a == "senala":
        p["bd"] = [1.55, 0.05]
        p["cab_pitch"] = 0.02
    elif a == "agacha":
        p["agacha"] = 1.0
        p["bi"], p["bd"] = [0.9, 0.12], [0.9, 0.12]
        p["cab_yaw"] = 0.35 * math.sin(tt * 1.3)
    elif a == "cae":
        k = min(1.0, t / 0.55)
        p["cae"] = k * k
        p["bi"], p["bd"] = [1.2 * k, 0.6], [1.2 * k, 0.6]
    elif a == "salta":
        c = (tt * 1.4) % 1.0
        p["bob"] = 0.55 * math.sin(math.pi * c)
        p["bi"], p["bd"] = [2.2 * math.sin(math.pi * c), 0.3], [2.2 * math.sin(math.pi * c), 0.3]
    elif a == "saluda":
        p["bd"] = [2.7, 0.25 + 0.35 * math.sin(2 * math.pi * 2.4 * tt)]
    elif a == "brazos_cruzados":
        p["bi"], p["bd"] = [1.15, -0.42], [1.15, -0.42]
        p["cab_pitch"] = -0.05
    elif a == "sienta":
        p["sienta"] = 1.0
        p["bi"], p["bd"] = [0.35, 0.1], [0.35, 0.1]
    elif a == "rie":
        p["bob"] = 0.03 * abs(math.sin(tt * 14))
        p["cab_pitch"] = -0.18
        p["bi"], p["bd"] = [0.5, 0.35], [0.5, 0.35]
    elif a == "tapa_cara":
        p["bi"], p["bd"] = [2.35, -0.5], [2.35, -0.5]
        p["cab_pitch"] = 0.25
        p["inclina"] = 0.1
    elif a == "tiembla":
        p["bob"] += 0.012 * math.sin(tt * 34)
        p["bi"], p["bd"] = [0.25, -0.25], [0.25, -0.25]
        p["cab_yaw"] = 0.05 * math.sin(tt * 27)
    elif a == "frota":         # se frota las manos (el «¡je, je!» de los villanos de dibujos)
        g = math.sin(tt * 2 * math.pi * 3.2)
        p["bi"], p["bd"] = [1.25 + 0.08 * g, -0.38 + 0.06 * g], [1.25 - 0.08 * g, -0.38 - 0.06 * g]
        p["cab_pitch"] = 0.06
        p["bob"] += 0.01 * abs(g)
    elif a == "mira_suelo":    # cabizbajo, hombros caídos
        p["cab_pitch"] = 0.42
        p["inclina"] = 0.08
        p["bi"], p["bd"] = [0.08, 0.02], [0.08, 0.02]
        p["cab_yaw"] *= 0.3
    elif a == "escucha":
        p["cab_yaw"] = 0.25
        p["cab_pitch"] = 0.05
        p["bd"] = [2.3, -0.2]
    return p


def mezclar(a, b, k):
    """Interpola dos poses (transición suave entre acciones)."""
    out = {}
    for key in a:
        va, vb = a[key], b[key]
        if isinstance(va, list):
            out[key] = [x + (y - x) * k for x, y in zip(va, vb)]
        else:
            out[key] = va + (vb - va) * k
    return out


def suave(x):
    x = max(0.0, min(1.0, x))
    return x * x * (3 - 2 * x)

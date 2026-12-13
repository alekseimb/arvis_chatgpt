"""VISUAL DESIGNER · texturas y caras generadas por código (sin recursos de terceros).

Cada textura es una capa RGBA de 256×256 de un array de texturas. Las de material son casi grises: el color lo pone
cada pieza (así una misma madera sirve para un suelo claro o una puerta oscura). Las caras (ojos, boca, cejas) se
dibujan con cairo sobre fondo transparente y se pegan delante de la cabeza de cada personaje.
"""
import math

import numpy as np

T = 512
_RNG = np.random.default_rng(1307)

# nombre: metros del mundo que ocupa una repetición de la textura
MATERIALES = {
    "liso": 2.0, "madera": 2.0, "baldosa": 1.2, "ladrillo": 1.6, "cesped": 2.5, "hormigon": 3.0,
    "moqueta": 2.0, "papel": 1.5, "metal": 1.0, "tierra": 3.0, "tela": 1.0, "hojas": 1.5,
    "asfalto": 4.0, "pizarra": 2.0, "ventana": 1.0, "taquilla": 1.0, "corteza": 1.0, "azulejo": 0.8,
    "plastico": 2.0, "pelo": 0.6, "vaquero": 0.5, "adoquin": 1.3, "estuco": 2.5, "teja": 1.2,
    "marmol": 2.0, "rayas": 0.5, "agua": 2.0, "billetes": 0.4,
}
EXPRESIONES = ["neutral", "feliz", "habla", "miedo", "enfado", "sospecha", "sorpresa", "cerrados", "triste", "malvado"]
ESTILOS_CARA = ["redondos", "pestanas", "serios", "brillo", "antifaz"]


def capa(nombre):
    """Índice de una capa: material («madera») o cara («cara:redondos:miedo»)."""
    return _INDICE[nombre]


def _ruido(n=T, escala=8, octavas=4, semilla=0):
    rng = np.random.default_rng(semilla)
    out = np.zeros((n, n))
    amp, tot = 1.0, 0.0
    for o in range(octavas):
        s = escala * 2 ** o
        g = rng.random((s + 1, s + 1))
        g[-1, :] = g[0, :]
        g[:, -1] = g[:, 0]
        x = np.linspace(0, s, n, endpoint=False)
        i = x.astype(int)
        f = x - i
        f = f * f * (3 - 2 * f)
        a = g[np.ix_(i, i)] * (1 - f)[None, :] + g[np.ix_(i, i + 1)] * f[None, :]
        b = g[np.ix_(i + 1, i)] * (1 - f)[None, :] + g[np.ix_(i + 1, i + 1)] * f[None, :]
        out += amp * (a * (1 - f)[:, None] + b * f[:, None])
        tot += amp
        amp *= 0.5
    return out / tot


def _gris(v):
    v = np.clip(v, 0, 1)
    return np.dstack([v, v, v, np.ones_like(v)])


def _material(nombre, k):
    y, x = np.mgrid[0:T, 0:T] / T
    r = _ruido(semilla=k)
    if nombre == "liso":
        return _gris(0.92 + 0.08 * r)
    if nombre == "madera":
        tabla = (y * 4).astype(int)
        veta = 0.5 + 0.5 * np.sin((x * 40 + _ruido(escala=4, semilla=k + 9) * 6 + tabla * 3.1) * 1.3)
        v = 0.70 + 0.18 * veta + 0.08 * r
        v[(y * 4 % 1) < 0.025] *= 0.55
        return _gris(v)
    if nombre in ("baldosa", "azulejo"):
        v = 0.86 + 0.1 * r
        v[((x * 2) % 1 < 0.03) | ((y * 2) % 1 < 0.03)] = 0.55
        return _gris(v)
    if nombre == "marmol":      # blanco con vetas grises
        vet = np.abs(np.sin((x * 3 + y * 1.5) * np.pi * 2 + 6 * _ruido(escala=4, octavas=4, semilla=k)))
        v = 0.9 + 0.08 * r - 0.22 * (vet < 0.05)
        v[((x * 2) % 1 < 0.008) | ((y * 2) % 1 < 0.008)] = 0.7
        return _gris(v)
    if nombre == "rayas":       # camiseta de rayas (la de los ladrones de dibujos)
        v = np.where((y * 4) % 1 < 0.5, 0.12, 0.97)
        return _gris(v)
    if nombre == "agua":        # agua de piscina: ondas claras sobre fondo
        v = 0.75 + 0.25 * np.abs(np.sin((x * 6 + 1.8 * _ruido(escala=3, octavas=3, semilla=k)) * np.pi))
        return _gris(v)
    if nombre == "billetes":    # fajo de billetes visto de lado
        v = np.full((T, T), 0.85)
        v[(y * 16) % 1 < 0.18] = 0.6
        v[(x > 0.35) & (x < 0.65) & ((y * 16) % 1 > 0.3)] = 0.95
        return _gris(v)
    if nombre == "adoquin":     # piedras redondeadas en hileras (calle de pueblo)
        fila = (y * 8).astype(int)
        xx = (x * 6 + 0.5 * (fila % 2)) % 1
        yy = (y * 8) % 1
        piedra = _ruido(escala=48, octavas=1, semilla=k + 3)          # cada piedra con su tono
        d = np.sqrt(((xx - 0.5) / 0.5) ** 4 + ((yy - 0.5) / 0.5) ** 4) ** 0.5
        v = 0.74 + 0.10 * np.clip(1.0 - d, 0, 1) + 0.10 * piedra + 0.05 * _ruido(escala=16, semilla=k)
        v[d > 0.92] = 0.58
        return _gris(v)
    if nombre == "estuco":      # pared enlucida, casi lisa
        return _gris(0.9 + 0.08 * _ruido(escala=10, octavas=3, semilla=k))
    if nombre == "teja":
        fila = (y * 6).astype(int)
        xx = (x * 5 + 0.5 * (fila % 2)) % 1
        yy = (y * 6) % 1
        v = 0.7 + 0.25 * (1 - yy) + 0.06 * r
        v[(xx < 0.05) | (yy < 0.06)] = 0.45
        return _gris(v)
    if nombre == "ladrillo":
        fila = (y * 8).astype(int)
        xx = (x * 4 + 0.5 * (fila % 2)) % 1
        v = 0.78 + 0.18 * _ruido(escala=16, semilla=k)
        v[(xx < 0.04) | ((y * 8) % 1 < 0.08)] = 0.95
        return _gris(v)
    if nombre in ("cesped", "hojas"):
        v = 0.65 + 0.35 * _ruido(escala=24, octavas=3, semilla=k)
        return _gris(v)
    if nombre in ("hormigon", "asfalto", "tierra"):
        v = 0.75 + 0.2 * r - 0.12 * (_ruido(escala=3, semilla=k + 3) > 0.62)
        if nombre == "asfalto":
            v = v * 0.9 + 0.08 * (_RNG.random((T, T)) > 0.97)
        return _gris(v)
    if nombre == "moqueta":
        return _gris(0.82 + 0.16 * _RNG.random((T, T)) * 0.6 + 0.06 * r)
    if nombre == "tela":       # trama suave (sin ruido de píxel: no parpadea en movimiento ni gasta bits)
        trama = 0.5 + 0.5 * np.sin(x * np.pi * 40) * np.sin(y * np.pi * 40)
        return _gris(0.95 + 0.015 * trama + 0.03 * r)
    if nombre == "plastico":   # el plástico liso de los juguetes de bloques: casi uniforme
        return _gris(0.97 + 0.03 * _ruido(escala=2, octavas=2, semilla=k))
    if nombre == "pelo":       # mechones verticales suaves
        v = 0.86 + 0.08 * np.sin(x * np.pi * 18 + 2.5 * _ruido(escala=3, octavas=2, semilla=k)) + 0.04 * r
        return _gris(v)
    if nombre == "vaquero":    # sarga diagonal fina
        v = 0.88 + 0.06 * np.sin((x + y) * np.pi * 48) + 0.04 * r
        return _gris(v)
    if nombre == "papel":
        v = 0.88 + 0.06 * np.sin(x * math.pi * 12) ** 8 + 0.05 * r
        return _gris(v)
    if nombre == "metal":
        return _gris(0.80 + 0.12 * _ruido(escala=2, semilla=k)[:, :1].repeat(T, 1) + 0.05 * r)
    if nombre == "pizarra":
        return _gris(0.85 + 0.15 * r)
    if nombre == "ventana":
        v = np.full((T, T), 1.0)
        v[(x % 0.5 < 0.04) | (y % 0.5 < 0.04)] = 0.15
        return _gris(v)
    if nombre == "taquilla":
        v = np.full((T, T), 0.9) + 0.05 * r
        rej = (y > 0.08) & (y < 0.3) & ((y * 40) % 1 < 0.45) & (x > 0.25) & (x < 0.75)
        v[rej] = 0.45
        v[(x < 0.03) | (x > 0.97)] = 0.6
        return _gris(v)
    if nombre == "corteza":
        v = 0.7 + 0.25 * _ruido(escala=4, semilla=k)[:, :1].repeat(T, 1) * 0.5 + 0.2 * np.sin(x * 60 + r * 8) * 0.3
        return _gris(v)
    return _gris(np.ones((T, T)))


def _cara(estilo, expr):
    import cairocffi as cairo
    s = cairo.ImageSurface(cairo.FORMAT_ARGB32, T, T)
    c = cairo.Context(s)
    c.scale(T / 256.0, T / 256.0)          # dibujo vectorial: a 512 px los ojos y la boca salen nítidos
    c.set_line_cap(cairo.LINE_CAP_ROUND)
    negro = (0.08, 0.07, 0.07)
    ojo_y, sep = 108, 52
    brillo_ojos = estilo == "brillo"

    def ojo(cx, cy, rx, ry, cerrado=False):
        if cerrado:
            c.set_source_rgb(*negro)
            c.set_line_width(9)
            c.move_to(cx - rx, cy)
            c.curve_to(cx - rx / 2, cy + 9, cx + rx / 2, cy + 9, cx + rx, cy)
            c.stroke()
            return
        c.save()
        c.translate(cx, cy)
        c.scale(rx, ry)
        c.arc(0, 0, 1, 0, 2 * math.pi)
        c.restore()
        if brillo_ojos:
            c.set_source_rgb(1.0, 0.15, 0.1)
        else:
            c.set_source_rgb(*negro)
        c.fill()
        if not brillo_ojos:
            c.set_source_rgb(1, 1, 1)
            c.arc(cx - rx * 0.3, cy - ry * 0.35, max(3, rx * 0.32), 0, 2 * math.pi)
            c.fill()

    rx, ry = (15, 21) if estilo != "serios" else (12, 15)
    if estilo == "antifaz":     # antifaz negro con agujeros para los ojos (se dibuja antes que ellos)
        c.set_fill_rule(cairo.FILL_RULE_EVEN_ODD)
        x0, x1 = 128 - sep - rx - 26, 128 + sep + rx + 26
        y0, y1 = ojo_y - ry - 12, ojo_y + ry + 12
        rr = 16
        c.new_path()
        c.arc(x0 + rr, y0 + rr, rr, math.pi, 1.5 * math.pi)
        c.arc(x1 - rr, y0 + rr, rr, 1.5 * math.pi, 0)
        c.arc(x1 - rr, y1 - rr, rr, 0, 0.5 * math.pi)
        c.arc(x0 + rr, y1 - rr, rr, 0.5 * math.pi, math.pi)
        c.close_path()
        for lado in (-1, 1):
            c.new_sub_path()
            c.save()
            c.translate(128 + lado * sep, ojo_y)
            c.scale(rx + 9, ry + 8)
            c.arc(0, 0, 1, 0, 2 * math.pi)
            c.restore()
        c.set_source_rgb(0.06, 0.06, 0.08)
        c.fill()
        c.set_fill_rule(cairo.FILL_RULE_WINDING)
    if expr in ("miedo", "sorpresa"):
        rx, ry = rx + 4, ry + 6
    if expr == "sospecha":
        ry = ry * 0.55
    cerr = expr == "cerrados"
    for lado in (-1, 1):
        ojo(128 + lado * sep, ojo_y, rx, ry, cerr)
        if estilo == "pestanas" and not cerr:
            c.set_source_rgb(*negro)
            c.set_line_width(5)
            c.move_to(128 + lado * (sep + rx - 2), ojo_y - ry + 6)
            c.line_to(128 + lado * (sep + rx + 9), ojo_y - ry - 2)
            c.stroke()
    # cejas
    c.set_source_rgb(*negro)
    c.set_line_width(9 if estilo == "serios" else 7)
    for lado in (-1, 1):
        x0, x1 = 128 + lado * (sep - 18), 128 + lado * (sep + 18)
        if expr in ("enfado", "malvado"):
            y0, y1 = ojo_y - ry - 4, ojo_y - ry - 18
        elif expr in ("miedo", "triste"):
            y0, y1 = ojo_y - ry - 20, ojo_y - ry - 8
        elif expr == "sorpresa":
            y0 = y1 = ojo_y - ry - 22
        elif expr == "sospecha":
            y0, y1 = (ojo_y - ry - 6, ojo_y - ry - 14) if lado < 0 else (ojo_y - ry - 18, ojo_y - ry - 10)
        else:
            y0 = y1 = ojo_y - ry - 12
        if brillo_ojos and expr not in ("enfado", "malvado"):
            continue
        c.move_to(x0, y0)
        c.line_to(x1, y1)
        c.stroke()
    # boca
    by = 178
    c.set_source_rgb(*negro)
    c.set_line_width(8)
    if expr in ("feliz",):
        c.arc(128, by - 16, 30, 0.15 * math.pi, 0.85 * math.pi)
        c.stroke()
    elif expr == "malvado":
        c.move_to(92, by - 8)
        c.curve_to(110, by + 16, 146, by + 16, 168, by - 18)
        c.stroke()
    elif expr == "habla":
        c.save()
        c.translate(128, by)
        c.scale(18, 14)
        c.arc(0, 0, 1, 0, 2 * math.pi)
        c.restore()
        c.set_source_rgb(0.35, 0.05, 0.08)
        c.fill()
    elif expr in ("miedo", "sorpresa"):
        c.save()
        c.translate(128, by + 4)
        c.scale(14, 20)
        c.arc(0, 0, 1, 0, 2 * math.pi)
        c.restore()
        c.set_source_rgb(0.25, 0.04, 0.06)
        c.fill()
    elif expr in ("triste", "enfado"):
        c.arc(128, by + 22, 26, 1.2 * math.pi, 1.8 * math.pi)
        c.stroke()
    elif expr == "sospecha":
        c.move_to(104, by + 2)
        c.line_to(150, by - 6)
        c.stroke()
    elif not brillo_ojos:
        c.move_to(108, by)
        c.line_to(148, by)
        c.stroke()
    s.flush()
    buf = np.frombuffer(s.get_data(), np.uint8).reshape(T, T, 4).astype(np.float64) / 255.0
    rgba = buf[:, :, [2, 1, 0, 3]].copy()           # BGRA premultiplicado → RGBA
    a = rgba[:, :, 3:4]
    rgba[:, :, :3] = np.where(a > 0, rgba[:, :, :3] / np.maximum(a, 1e-6), 0)
    return rgba


_INDICE = {m: k for k, m in enumerate(MATERIALES)}


def construir():
    """Devuelve (array uint8 [n, T, T, 4], lista de metros por repetición). Se calcula una vez por proceso."""
    capas, tiles = [], []
    for k, m in enumerate(MATERIALES):
        capas.append(_material(m, k))
        tiles.append(MATERIALES[m])
    for e in ESTILOS_CARA:
        for x in EXPRESIONES:
            _INDICE["cara:%s:%s" % (e, x)] = len(capas)
            capas.append(_cara(e, x))
            tiles.append(1.0)
    arr = (np.clip(np.stack(capas), 0, 1) * 255).astype(np.uint8)
    return arr, tiles


# los índices de cara se conocen sin dibujar (mismo orden que construir)
for _e in ESTILOS_CARA:
    for _x in EXPRESIONES:
        _INDICE["cara:%s:%s" % (_e, _x)] = len(_INDICE)

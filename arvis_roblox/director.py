"""Director: convierte una historia en una línea de tiempo filmable.

1. Sintetiza la voz de cada beat y fija sus tiempos (35–60 s; si se pasa, habla un poco más rápido).
2. Calcula, para cada instante, dónde está cada personaje, qué hace, hacia dónde mira y qué cara pone.
3. Elige los planos (ROBLOX CAMERA) con reglas de montaje: plano general al entrar en un sitio, alternancia de
   planos en los diálogos, revelación en el giro, nunca dos planos iguales seguidos ni un plano de más de 4,5 s.
4. Prepara luces (parpadeos, apagones, linternas, relámpagos), sonidos y subtítulos.
"""
import hashlib
import math

import numpy as np

from . import animacion, camara, escenarios, personajes, voz
from .config import DURACION, NARRADOR, SR

HUECO, HUECO_PREGUNTA, HUECO_ESCENA, COLA = 0.20, 0.32, 0.40, 0.7
MAX_PLANO = 4.5


def _semilla(*cosas):
    return int(hashlib.sha1("|".join(map(str, cosas)).encode()).hexdigest()[:8], 16)


class Plan:
    pass


def _sintetizar(h, reparto, ritmo):
    out = []
    for e in h["escenas"]:
        for b in e["beats"]:
            a, palabras = voz.sintetizar(b["texto"], voz.config_de(b["voz"], reparto), ritmo)
            out.append((a, palabras))
    return out


NEGRO_MAX = 0.5      # un corte a negro más largo lo rechazaría el control de negros (0,6 s)


def _tiempos(h, audios):
    t, k, filas = 0.25, 0, []
    for ei, e in enumerate(h["escenas"]):
        if ei > 0:
            t += HUECO_ESCENA
        for bi, b in enumerate(e["beats"]):
            a, _ = audios[k]
            dur = len(a) / SR
            hueco = HUECO_PREGUNTA if b["texto"].rstrip().endswith(("?", "!", "…")) else HUECO
            negro = min(NEGRO_MAX, max(0.0, float(b.get("negro", 0.0))))     # corte a negro al empezar el beat
            tv = t + negro
            fin = tv + dur + hueco + float(b.get("pausa", 0.0))
            filas.append({"escena": ei, "i": k, "t0": t, "t_voz": tv, "t_fin_voz": tv + dur, "t1": fin, "beat": b,
                          "negro": negro})
            t = fin
            k += 1
    return filas, t + COLA


def preparar(h, reparto=None, semilla=0):
    reparto = reparto or personajes.reparto()
    ritmo = 1.0
    audios = _sintetizar(h, reparto, ritmo)
    filas, total = _tiempos(h, audios)
    if total > DURACION[1] - 0.5:
        ritmo = max(0.82, (DURACION[1] - 1.5) / total)
        audios = _sintetizar(h, reparto, ritmo)
        filas, total = _tiempos(h, audios)
    if total < DURACION[0] + 0.5:
        extra = (DURACION[0] + 1.0 - total) / max(1, len(filas))
        for f in filas:
            f["beat"] = dict(f["beat"], pausa=float(f["beat"].get("pausa", 0)) + extra)
        filas, total = _tiempos({"escenas": [{"beats": [f["beat"] for f in filas if f["escena"] == i]}
                                             for i in range(len(h["escenas"]))]}, audios)
    p = Plan()
    p.h, p.reparto, p.audios, p.beats, p.total, p.ritmo = h, reparto, audios, filas, total, ritmo
    p.semilla = _semilla(h["id"], semilla)
    p.sets = [escenarios.crear(e["escenario"], e.get("variante", "noche"), _semilla(h["id"], i, semilla))
              for i, e in enumerate(h["escenas"])]
    p.piezas_set = [s.piezas() for s in p.sets]
    p.obst = [camara.obstaculos(cast) for cast, _ in p.piezas_set]
    p.ajustes = {}
    _pistas(p)
    _planos(p)
    _eventos(p)
    return p


# ---------------------------------------------------------------- personajes
def _yaw_hacia(a, b):
    return math.atan2(b[0] - a[0], b[1] - a[1])


def _pistas(p):
    """Para cada beat y personaje: posición inicial/final, acción, emoción, visibilidad y orientación."""
    p.pistas = []          # por beat: {pj: dict}
    estado = {}
    escena_act = -1
    for f in p.beats:
        e = p.h["escenas"][f["escena"]]
        s = p.sets[f["escena"]]
        b = f["beat"]
        if f["escena"] != escena_act:
            escena_act = f["escena"]
            estado = {}
            for pj, m in e.get("posiciones", {}).items():
                x, z, yaw = s.marcas[m]
                estado[pj] = {"pos": (x, z), "yaw": yaw, "visible": True, "accion": "quieto", "linterna": False}
        for ap in b.get("aparece", []):
            pj, _, m = ap.partition("@")
            x, z, yaw = s.marcas[m]
            estado[pj] = {"pos": (x, z), "yaw": yaw, "visible": True, "accion": "quieto", "linterna": False}
        for pj in b.get("desaparece", []):
            if pj in estado:
                estado[pj] = dict(estado[pj], visible=False)
        if b.get("luz") == "linterna":
            foco = b.get("foco") or (b["voz"] if b["voz"] != NARRADOR else next(iter(b.get("accion", {})), None))
            if foco in estado:
                estado[foco]["linterna"] = True
        vis = [k for k, v in estado.items() if v["visible"]]
        hablante = b["voz"] if b["voz"] in vis else None
        pista = {}
        for pj in vis:
            st = estado[pj]
            d = {"pos0": st["pos"], "pos1": st["pos"], "yaw0": st["yaw"], "linterna": st["linterna"]}
            if pj in b.get("mover", {}):
                x, z, _ = s.marcas[b["mover"][pj]]
                d["pos1"] = (x, z)
            acc = b.get("accion", {}).get(pj)
            if acc is None:
                acc = "habla" if pj == hablante else ("escucha" if hablante and st["accion"] == "escucha" else "quieto")
            if pj in b.get("mover", {}) and acc not in animacion.EN_MOVIMIENTO:
                acc_mov = "corre" if b.get("accion", {}).get(pj) == "corre" else "camina"
            else:
                acc_mov = acc if acc in animacion.EN_MOVIMIENTO else "camina"
            d["accion"], d["accion_mov"] = acc, acc_mov
            # mirada: «orienta» manda; si no, al que habla; si habla él, al más cercano; si se mueve, hacia donde va
            otros = [o for o in vis if o != pj]
            if pj in b.get("mira_camara", {}) and b.get("camara"):
                mx, mz, _ = s.marcas[b["camara"]]
                d["yaw1"] = _yaw_hacia(d["pos1"], (mx, mz))
                d["giro_lento"] = float(b["mira_camara"][pj])
            elif pj in b.get("orienta", {}):
                mx, mz, _ = s.marcas[b["orienta"][pj]]
                d["yaw1"] = _yaw_hacia(d["pos1"], (mx, mz))
            elif d["pos1"] != d["pos0"]:
                d["yaw1"] = _yaw_hacia(d["pos0"], d["pos1"])
            elif hablante and hablante != pj:
                d["yaw1"] = _yaw_hacia(st["pos"], estado[hablante]["pos"])
            elif otros:
                cerca = min(otros, key=lambda o: (estado[o]["pos"][0] - st["pos"][0]) ** 2 + (estado[o]["pos"][1] - st["pos"][1]) ** 2)
                d["yaw1"] = _yaw_hacia(st["pos"], estado[cerca]["pos"])
            else:
                d["yaw1"] = st["yaw"]
            emo = b.get("reaccion", {}).get(pj)
            if pj == hablante or (b["voz"] == NARRADOR and pj == b.get("foco")):
                emo = b.get("emocion", emo)
            d["emocion"] = emo or st.get("emocion", "neutral")
            if pj == "sombra" and d["emocion"] == "neutral":
                d["emocion"] = "malvado"
            pista[pj] = d
            # el estado al final del beat
            st["pos"], st["yaw"], st["accion"], st["emocion"] = d["pos1"], d["yaw1"], acc, d["emocion"]
            if (d["pos1"] != d["pos0"] and len(otros)) or pj in b.get("orienta", {}):
                st["yaw"] = d["yaw1"]
        p.pistas.append(pista)


def _beat_en(p, t):
    for k, f in enumerate(p.beats):
        if t < f["t1"]:
            return k
    return len(p.beats) - 1


def personajes_en(p, t):
    """Lista de (id, estado) para el render en el instante t."""
    k = _beat_en(p, t)
    f = p.beats[k]
    tb = t - f["t0"]
    out = []
    for pj, d in p.pistas[k].items():
        x0, z0 = d["pos0"]
        x1, z1 = d["pos1"]
        dist = math.hypot(x1 - x0, z1 - z0)
        accion, yaw = d["accion"], d["yaw1"]
        if dist > 0.01:
            v = animacion.EN_MOVIMIENTO[d["accion_mov"]]
            dur = max(0.5, min(dist / v, f["t1"] - f["t0"] - 0.1))
            u = min(1.0, tb / dur)
            pos = (x0 + (x1 - x0) * u, z0 + (z1 - z0) * u)
            if u < 1.0:
                accion = d["accion_mov"]
            else:
                accion = d["accion"] if d["accion"] not in animacion.EN_MOVIMIENTO else "quieto"
        else:
            pos = (x0, z0)
            if d.get("giro_lento"):       # se gira despacio (empieza a los 0,4 s del beat)
                k_yaw = animacion.suave((tb - 0.4) / d["giro_lento"])
            else:
                k_yaw = animacion.suave(tb / 0.35)
            dy = (d["yaw1"] - d["yaw0"] + math.pi) % (2 * math.pi) - math.pi
            yaw = d["yaw0"] + dy * k_yaw
        fase = (_semilla(pj) % 100) / 37.0
        pose = animacion.pose(accion, tb, fase)
        if tb < 0.25 and k > 0:   # transición suave desde la pose del beat anterior
            prev = p.pistas[k - 1].get(pj)
            if prev:
                pose = animacion.mezclar(animacion.pose(prev["accion"], tb + 2.0, fase), pose, animacion.suave(tb / 0.25))
        out.append((pj, {"pos": pos, "yaw": yaw, "pose": pose, "expresion": _cara(p, k, pj, d, t, tb),
                         "linterna": d["linterna"]}))
    return out


def _cara(p, k, pj, d, t, tb):
    f = p.beats[k]
    pj_def = p.reparto[pj]
    emo = d["emocion"]
    if f["beat"]["voz"] == pj and f["t_voz"] <= t <= f["t_fin_voz"]:
        _, palabras = p.audios[f["i"]]
        tv = t - f["t_voz"]
        for w in palabras:
            if w["t0"] <= tv <= w["t1"]:
                fr = (tv - w["t0"]) / max(0.05, w["t1"] - w["t0"])
                abierta = (fr * 2.0) % 1.0 < 0.62
                if abierta and emo not in ("miedo", "sorpresa"):
                    return "habla"
                break
    if pj_def.get("cara") != "brillo":
        per = 3.1 + (_semilla(pj, "parpadeo") % 120) / 100.0
        if (t + (_semilla(pj) % 50) / 10.0) % per < 0.13:
            return "cerrados"
    return emo


# ---------------------------------------------------------------- planos
def _foco(p, k):
    f = p.beats[k]
    b = f["beat"]
    vis = list(p.pistas[k])
    for cand in (b.get("foco"), b["voz"] if b["voz"] != NARRADOR else None,
                 next(iter(b.get("mover", {})), None), next(iter(b.get("accion", {})), None),
                 (b.get("aparece") or ["@"])[0].partition("@")[0]):
        if cand in vis:
            return cand
    return vis[0] if vis else None


def _planos(p):
    p.planos = []
    previo = None
    alterna = {"medio": ["primer_plano", "hombro", "contrapicado"], "primer_plano": ["medio", "dos", "hombro"],
               "dos": ["medio", "primer_plano"], "hombro": ["primer_plano", "medio"], "general": ["medio", "dos"],
               "revelacion": ["medio", "dos"], "seguimiento": ["medio", "dos"], "contrapicado": ["medio", "primer_plano"],
               "picado": ["medio", "primer_plano"], "detalle": ["medio", "dos"], "pov": ["primer_plano", "medio"],
               "orbita": ["medio", "primer_plano"]}
    for k, f in enumerate(p.beats):
        b = f["beat"]
        foco = _foco(p, k)
        vis = list(p.pistas[k])
        n_vis = len(vis)
        primero_escena = k == 0 or p.beats[k - 1]["escena"] != f["escena"]
        tipo = "fija" if b.get("camara") else b.get("plano")
        if not tipo:
            if k == 0:
                tipo = "revelacion" if p.h["genero"] in ("terror", "misterio") else "primer_plano"
            elif primero_escena:
                tipo = "general"
            elif b.get("giro"):
                tipo = "revelacion"
            elif b.get("detalle"):
                tipo = "detalle"
            elif b.get("mover"):
                tipo = "seguimiento"
            elif b["voz"] != NARRADOR:
                tipo = "primer_plano" if b.get("emocion") in ("miedo", "sorpresa", "enfado") else "medio"
                if previo == tipo:
                    tipo = "hombro" if n_vis > 1 else alterna[tipo][0]
            else:
                tipo = "dos" if n_vis > 1 else ("contrapicado" if foco == "sombra" else "medio")
            if tipo == previo and tipo != "general":
                tipo = next(x for x in alterna.get(tipo, ["medio"]) if x != previo)
        if tipo in ("dos", "hombro") and n_vis < 2:
            tipo = "medio"
        temblor = 0.0
        if b.get("sfx") in ("golpe", "trueno", "cristal") or b.get("luz") in ("destello", "apagon") or b.get("giro"):
            temblor = 0.45
        dur = f["t1"] - f["t0"]
        trozos = [(f["t0"], f["t1"], tipo)]
        if tipo == "fija":
            pass
        elif dur > MAX_PLANO and tipo != "general":
            m = f["t0"] + dur * 0.55
            otro = next(x for x in alterna.get(tipo, ["medio"]) if not (x in ("dos", "hombro") and n_vis < 2))
            trozos = [(f["t0"], m, tipo), (m, f["t1"], otro)]
        elif dur > MAX_PLANO + 1.5 and tipo != "fija":
            m = f["t0"] + dur * 0.5
            trozos = [(f["t0"], m, tipo), (m, f["t1"], "dos" if n_vis > 1 else "medio")]
        for t0, t1, tp in trozos:
            p.planos.append({"t0": t0, "t1": t1, "tipo": tp, "beat": k, "foco": foco, "temblor": temblor,
                             "semilla": _semilla(p.semilla, len(p.planos)), "detalle": b.get("detalle")})
            previo = tp


def camara_en(p, t, estados):
    pl = p.planos[-1]
    for x in p.planos:
        if t < x["t1"]:
            pl = x
            break
    s = p.sets[p.beats[pl["beat"]]["escena"]]
    est = dict(estados)
    foco = pl["foco"] if pl["foco"] in est else (next(iter(est)) if est else None)
    if foco is None:
        eye, tg = s.planos[0]
        return {"eye": np.array(eye), "target": np.array(tg), "fov": 56, "roll": 0}
    pj = p.reparto[foco]
    H = personajes.punto_cabeza(pj, est[foco])
    otros = sorted([personajes.punto_cabeza(p.reparto[o], est[o]) for o in est if o != foco],
                   key=lambda v: np.linalg.norm(v - H))
    punto = None
    if pl["detalle"]:
        x, z, _ = s.marcas[pl["detalle"]]
        punto = (x, 1.1, z)
    u = (t - pl["t0"]) / max(0.05, pl["t1"] - pl["t0"])
    marca_cam = p.beats[pl["beat"]]["beat"].get("camara")
    if pl["tipo"] == "fija" and marca_cam:
        mx, mz, _ = s.marcas[marca_cam]
        return camara.fija((mx, 1.5, mz), H, u, pl["t1"] - pl["t0"], pl["semilla"], pl["temblor"], s.lim)
    fo = {"cabeza": H, "frente": personajes.frente(est[foco]["yaw"])}
    clave = id(pl)
    if clave not in p.ajustes:
        # el ángulo y la distancia del plano se eligen con los personajes a mitad de plano (si alguien se mueve,
        # con la posición del primer fotograma la cámara quedaba pegada o de lado el resto del plano)
        tm = (pl["t0"] + pl["t1"]) / 2
        est_m = dict(personajes_en(p, tm)) if abs(tm - t) > 0.05 else est
        if foco in est_m:
            Hm = personajes.punto_cabeza(pj, est_m[foco])
            fo_m = {"cabeza": Hm, "frente": personajes.frente(est_m[foco]["yaw"])}
            otros_m = sorted([personajes.punto_cabeza(p.reparto[o], est_m[o]) for o in est_m if o != foco],
                             key=lambda v: np.linalg.norm(v - Hm))
            cuerpos = [est_m[o]["pos"] for o in est_m if o != foco]
        else:
            fo_m, otros_m, cuerpos = fo, otros, [est[o]["pos"] for o in est if o != foco]
        obst = p.obst[p.beats[pl["beat"]]["escena"]]
        aj = camara.ajustar(pl["tipo"], fo_m, otros_m, s.lim, obst, cuerpos, pl["semilla"], punto, s.planos)
        if aj is None:   # de frente no cabe: por encima del hombro del otro (le ve la cara) o plano general
            pl["tipo"] = "hombro" if otros_m else "general"
            aj = camara.ajustar(pl["tipo"], fo_m, otros_m, s.lim, obst, cuerpos, pl["semilla"], punto, s.planos) or (0.0, 0.6)
        p.ajustes[clave] = aj
    return camara.plano(pl["tipo"], u, pl["t1"] - pl["t0"], fo, otros, s.lim, pl["semilla"], pl["temblor"], punto, s.planos,
                        p.ajustes[clave])


# ---------------------------------------------------------------- luces, sonido y etalonaje
def _eventos(p):
    p.sfx, p.flashes, p.apagones = [], [], {}
    for f in p.beats:
        b = f["beat"]
        if b.get("sfx"):
            p.sfx.append((f["t0"] + float(b.get("sfx_t", 0.0)), b["sfx"]))
        if b.get("luz") == "destello":
            p.flashes.append(f["t0"] + 0.05)
            p.sfx.append((f["t0"] + 0.12, "trueno"))
        if b.get("luz") == "apagon":
            p.apagones.setdefault(f["escena"], []).append((f["t0"] + 0.2, "off"))
            p.sfx.append((f["t0"] + 0.18, "clic"))
        if b.get("luz") == "enciende":
            p.apagones.setdefault(f["escena"], []).append((f["t0"] + 0.1, "on"))
            p.sfx.append((f["t0"] + 0.08, "clic"))
    p.giro = next((f["t0"] + f["negro"] for f in p.beats if f["beat"].get("giro")), p.total * 0.7)
    p.negros = [(f["t0"], f["t0"] + f["negro"]) for f in p.beats if f["negro"] > 0]
    p.escenas_t = []
    for i in range(len(p.sets)):
        fs = [f for f in p.beats if f["escena"] == i]
        p.escenas_t.append((fs[0]["t0"] - (0.2 if i else 0.0), fs[-1]["t1"] if i < len(p.sets) - 1 else p.total))


def ambiente_en(p, t, estados):
    k = _beat_en(p, t)
    f = p.beats[k]
    s = p.sets[f["escena"]]
    luces = list(s.luces)
    encendidas = True
    for (tt, que) in p.apagones.get(f["escena"], []):
        if t >= tt:
            encendidas = que == "on"
    if not encendidas:
        luces = [l for i, l in enumerate(luces) if l[2] > 15]     # solo la luz de la luna/cielo
    elif f["beat"].get("luz") == "parpadeo":
        tb = t - f["t0"]
        nuevas = []
        for i, (pos, col, r) in enumerate(luces):
            if i in s.parpadean:
                on = (math.sin(tb * 23.0 + i) + math.sin(tb * 7.3 + i * 2)) > -0.4
                col = tuple(c * (1.0 if on else 0.08) for c in col)
            nuevas.append((pos, col, r))
        luces = nuevas
    for pj, est in estados:
        if est.get("linterna"):
            fr = personajes.frente(est["yaw"])
            x, z = est["pos"]
            luces = [((x + fr[0] * 1.6, 1.3, z + fr[2] * 1.6), (1.6, 1.6, 1.4), 5.5)] + luces
    amb = dict(s.amb)
    amb["luces"] = luces[:8]
    if not encendidas:
        amb["cielo"] = tuple(c * 0.6 for c in amb["cielo"])
    return amb


def post_en(p, t):
    k = _beat_en(p, t)
    s = p.sets[p.beats[k]["escena"]]
    post = dict(s.post)
    post["time"] = t
    fl = 0.0
    for tf in p.flashes:
        if tf <= t < tf + 0.35:
            fl = max(fl, 0.85 * (1 - (t - tf) / 0.35))
    post["flash"] = fl
    fade = 0.0
    for i, (t0, t1) in enumerate(p.escenas_t):
        if i > 0 and t0 <= t < t0 + 0.2:
            fade = max(fade, 1 - (t - t0) / 0.2)
        if i < len(p.escenas_t) - 1 and t1 - 0.2 <= t < t1:
            fade = max(fade, (t - (t1 - 0.2)) / 0.2)
    if t < 0.12:
        fade = 1 - t / 0.12
    for a, b in p.negros:          # corte a negro seco y vuelta en 3 fotogramas
        if a <= t < b:
            fade = 1.0
        elif b <= t < b + 0.05:
            fade = max(fade, 1 - (t - b) / 0.05)
    post["fade"] = fade
    return post


def escena_en(p, t):
    return p.beats[_beat_en(p, t)]["escena"]

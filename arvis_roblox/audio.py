"""VIDEO EDITOR · música, ambientes y efectos compuestos por código (sin bibliotecas de audio de terceros) y mezcla.

- Música por género (terror, misterio, traición, secreto, inesperado, humor) con tonalidad y tempo según la semilla.
- Subida de tensión antes del giro y golpe en el giro, con un silencio corto después.
- Ambiente por escenario (viento, zumbido de fluorescentes, grillos, pájaros, ciudad, sala).
- Efectos: puerta, pasos, golpe, trueno, latido, cristal, teléfono, notificación, susurro, campana, clic…
- La música baja sola cuando alguien habla (ducking) y el resultado se normaliza a -14 LUFS.
"""
import json
import math
import os
import random
import re
import subprocess

import numpy as np
from scipy.io import wavfile
from scipy.signal import butter, lfilter

from .config import LUFS, SR


def _t(d):
    return np.arange(int(d * SR)) / SR


def _lp(x, f, orden=2):
    b, a = butter(orden, min(0.99, f / (SR / 2)), "low")
    return lfilter(b, a, x)


def _hp(x, f, orden=2):
    b, a = butter(orden, min(0.99, f / (SR / 2)), "high")
    return lfilter(b, a, x)


def _bp(x, f0, f1):
    b, a = butter(2, [f0 / (SR / 2), min(0.99, f1 / (SR / 2))], "band")
    return lfilter(b, a, x)


def _env(n, a=0.01, r=0.2):
    e = np.ones(n)
    na, nr = min(n, int(a * SR)), min(n, int(r * SR))
    if na:
        e[:na] = np.linspace(0, 1, na)
    if nr:
        e[-nr:] *= np.linspace(1, 0, nr)
    return e


def _ruido(n, rng):
    return rng.standard_normal(n)


def _saw(f, t):
    return 2 * ((f * t) % 1.0) - 1


def _nota(m):
    return 440.0 * 2 ** ((m - 69) / 12.0)


# ---------------------------------------------------------------- efectos
def sfx(nombre, rng):
    if nombre == "notificacion":
        x = np.concatenate([np.sin(2 * np.pi * 1320 * _t(0.09)) * _env(int(0.09 * SR), 0.003, 0.05),
                            np.zeros(int(0.05 * SR)), np.sin(2 * np.pi * 1760 * _t(0.14)) * _env(int(0.14 * SR), 0.003, 0.1)])
        return x * 0.5
    if nombre == "puerta":
        t = _t(1.1)
        f = 180 + 120 * np.sin(2 * np.pi * 0.9 * t) + 40 * np.sin(2 * np.pi * 7 * t)
        cr = np.sin(2 * np.pi * np.cumsum(f) / SR) * (0.5 + 0.5 * np.sign(np.sin(2 * np.pi * 31 * t)))
        cr = _bp(cr, 250, 2500) * np.exp(-t * 1.2) * 0.6
        golpe = _lp(_ruido(len(t), rng), 300) * np.exp(-t * 18) * 0.8
        return cr + np.roll(golpe, int(0.8 * SR)) * (t > 0.8)
    if nombre in ("pasos",):
        out = np.zeros(int(1.6 * SR))
        for k in range(4):
            i = int(k * 0.38 * SR)
            n = int(0.12 * SR)
            out[i:i + n] += _lp(_ruido(n, rng), 600) * np.exp(-_t(0.12) * 35) * (0.9 - k * 0.1)
        return out
    if nombre == "golpe":
        t = _t(0.9)
        return (np.sin(2 * np.pi * (55 + 40 * np.exp(-t * 20)) * t) * np.exp(-t * 6) * 1.0 +
                _lp(_ruido(len(t), rng), 900) * np.exp(-t * 25) * 0.6)
    if nombre == "trueno":
        t = _t(3.2)
        return _lp(_ruido(len(t), rng), 380, 3) * (np.exp(-t * 1.3) * (1 + 0.6 * np.sin(2 * np.pi * 3 * t))) * 2.2
    if nombre in ("latido", "corazon"):
        out = np.zeros(int(2.0 * SR))
        for k in range(2):
            for d, g in ((0.0, 1.0), (0.22, 0.7)):
                i = int((k * 0.95 + d) * SR)
                tt = _t(0.18)
                out[i:i + len(tt)] += np.sin(2 * np.pi * 48 * tt) * np.exp(-tt * 22) * g
        return out * 1.1
    if nombre == "cristal":
        t = _t(1.2)
        x = _hp(_ruido(len(t), rng), 2500) * np.exp(-t * 9) * 0.7
        for f in (2900, 4100, 5300, 6700):
            x += np.sin(2 * np.pi * f * t + rng.random() * 6) * np.exp(-t * (4 + rng.random() * 4)) * 0.12
        return x
    if nombre == "telefono":
        t = _t(1.8)
        tono = (np.sin(2 * np.pi * 440 * t) + np.sin(2 * np.pi * 480 * t)) * 0.25
        return tono * (np.sin(2 * np.pi * 20 * t) > 0) * (t % 0.9 < 0.6) * 0.6
    if nombre == "susurro":
        t = _t(1.4)
        return _bp(_ruido(len(t), rng), 1800, 6000) * (0.5 + 0.5 * np.sin(2 * np.pi * 3.3 * t)) * _env(len(t), 0.2, 0.4) * 0.35
    if nombre == "campana":
        t = _t(2.0)
        return sum(np.sin(2 * np.pi * f * t) * np.exp(-t * d) for f, d in ((880, 2.0), (1320, 3.0), (2210, 4.0))) * 0.25
    if nombre == "clic":
        t = _t(0.05)
        return _hp(_ruido(len(t), rng), 2000) * np.exp(-t * 200) * 0.6
    if nombre == "viento":
        t = _t(2.5)
        return _bp(_ruido(len(t), rng), 300, 1400) * (0.4 + 0.6 * np.sin(np.pi * t / 2.5)) * 0.5
    if nombre == "risa_lejana":
        t = _t(1.3)
        f = 260 + 60 * np.sin(2 * np.pi * 5 * t)
        x = np.sin(2 * np.pi * np.cumsum(f) / SR) * (np.sin(2 * np.pi * 6 * t) > 0.2) * _env(len(t), 0.05, 0.5)
        return _lp(x, 1500) * 0.15
    if nombre == "chirrido":
        t = _t(0.8)
        f = 900 + 700 * t
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 3) * 0.2
    if nombre == "chapuzon":       # caída al agua: golpe grave + espuma + burbujas
        n = int(1.1 * SR)
        golpe = _lp(rng.standard_normal(n), 900) * np.exp(-_t(1.1) * 9) * 1.4
        espuma = _bp(rng.standard_normal(n), 1500, 7000) * np.exp(-_t(1.1) * 4) * 0.5
        burb = np.zeros(n)
        for _ in range(14):
            i0 = int(rng.uniform(0.15, 0.9) * SR)
            tt = _t(0.06)
            f = rng.uniform(500, 1300)
            b = np.sin(2 * np.pi * f * tt * (1 + 2.5 * tt)) * np.exp(-tt * 50) * 0.25
            burb[i0:i0 + len(b)] += b[: max(0, n - i0)]
        return golpe + espuma + burb
    if nombre == "monedas":        # tintineo de monedas
        n = int(1.0 * SR)
        x = np.zeros(n)
        for k in range(9):
            i0 = int((k * 0.07 + rng.uniform(0, 0.03)) * SR)
            tt = _t(0.35)
            f = rng.uniform(2600, 4200)
            b = (np.sin(2 * np.pi * f * tt) + 0.5 * np.sin(2 * np.pi * f * 1.51 * tt)) * np.exp(-tt * 14) * 0.22
            x[i0:i0 + len(b)] += b[: max(0, n - i0)]
        return x
    if nombre == "boing":          # muelle de dibujos animados
        tt = _t(0.55)
        f = 180 + 140 * np.exp(-tt * 3) * (1 + 0.5 * np.sin(2 * np.pi * 18 * tt))
        fase = 2 * np.pi * np.cumsum(f) / SR
        return np.sin(fase) * np.exp(-tt * 4.5) * 0.6
    if nombre == "whoosh":
        t = _t(0.6)
        return _bp(_ruido(len(t), rng), 400, 3000) * np.sin(np.pi * t / 0.6) ** 2 * 0.5
    return np.zeros(int(0.2 * SR))


# ---------------------------------------------------------------- ambientes
def ambiente(tipo, dur, rng):
    n = int(dur * SR)
    t = np.arange(n) / SR
    if tipo == "viento":
        x = _bp(_ruido(n, rng), 200, 900) * (0.5 + 0.35 * np.sin(2 * np.pi * 0.11 * t) + 0.15 * np.sin(2 * np.pi * 0.37 * t))
        return x * 0.22
    if tipo == "zumbido":
        return (np.sin(2 * np.pi * 100 * t) * 0.05 + np.sin(2 * np.pi * 200 * t) * 0.02 + _hp(_ruido(n, rng), 6000) * 0.01)
    if tipo in ("grillos", "pajaros"):
        x = _lp(_ruido(n, rng), 400) * 0.03
        paso = 0.7 if tipo == "grillos" else 1.6
        for k in np.arange(rng.random(), dur - 0.4, paso):
            i = int(k * SR)
            tt = _t(0.25 if tipo == "grillos" else 0.18)
            f = 4300 if tipo == "grillos" else 2600 + 900 * np.sin(2 * np.pi * 9 * tt)
            ch = np.sin(2 * np.pi * (f * tt if np.isscalar(f) else np.cumsum(f) / SR)) * (np.sin(2 * np.pi * 30 * tt) > 0)
            x[i:i + len(tt)] += ch * _env(len(tt), 0.01, 0.05) * 0.05 * (0.5 + rng.random())
        return x
    if tipo == "ciudad":
        return _lp(_ruido(n, rng), 250) * 0.12
    return _lp(_ruido(n, rng), 500) * 0.025          # sala


# ---------------------------------------------------------------- música
ESCALAS = {"terror": [0, 1, 3, 6, 7, 8], "misterio": [0, 2, 3, 5, 7, 8, 10], "traicion": [0, 2, 3, 5, 7, 8, 11],
           "secreto": [0, 2, 3, 5, 7, 9, 10], "inesperado": [0, 2, 4, 6, 7, 9, 11], "humor": [0, 2, 4, 5, 7, 9, 11]}
PROGRESIONES = {"terror": [0, 1, 0, 6], "misterio": [0, 5, 3, 6], "traicion": [0, 5, 4, 0], "secreto": [0, 3, 5, 4],
                "inesperado": [0, 4, 5, 3], "humor": [0, 3, 4, 0]}


def musica(genero, dur, semilla, giro):
    rng = random.Random(semilla)
    n = int(dur * SR)
    t = np.arange(n) / SR
    raiz = rng.choice([45, 47, 48, 50, 52, 53])          # La2…Fa3
    escala = ESCALAS.get(genero, ESCALAS["misterio"])
    prog = PROGRESIONES.get(genero, PROGRESIONES["misterio"])
    bpm = {"terror": 70, "misterio": 92, "traicion": 98, "secreto": 84, "inesperado": 104, "humor": 124}.get(genero, 90) + rng.randint(-6, 6)
    compas = 4 * 60.0 / bpm
    x = np.zeros(n)
    nr = np.random.default_rng(semilla % (2 ** 32))
    # colchón de acordes
    for c0 in np.arange(0, dur, compas * 2):
        grado = prog[int(c0 / (compas * 2)) % len(prog)]
        notas = [raiz + escala[(grado + k) % len(escala)] + 12 * ((grado + k) // len(escala)) for k in (0, 2, 4)]
        i0, i1 = int(c0 * SR), min(n, int((c0 + compas * 2) * SR))
        tt = t[i0:i1]
        acorde = sum(_saw(_nota(m + 12) * (1 + 0.003 * d), tt) for m in notas for d in (-1, 1)) / 6
        x[i0:i1] += acorde * _env(i1 - i0, 0.6, 0.8) * 0.16
    x = _lp(x, 1400 if genero != "terror" else 700)
    # pulso de bajo
    if genero in ("misterio", "traicion", "secreto", "inesperado"):
        paso = 60.0 / bpm / 2
        for k, c0 in enumerate(np.arange(0, dur, paso)):
            grado = prog[int(c0 / (compas * 2)) % len(prog)]
            m = raiz - 12 + escala[grado % len(escala)]
            i0 = int(c0 * SR)
            tt = _t(paso * 0.9)
            nota = np.sin(2 * np.pi * _nota(m) * tt) * np.exp(-tt * 6) * (0.32 if k % 2 == 0 else 0.2)
            x[i0:i0 + len(nota)] += nota[: max(0, n - i0)]
    # campanas / arpegio
    if genero in ("secreto", "inesperado", "misterio"):
        paso = 60.0 / bpm
        for k, c0 in enumerate(np.arange(compas, dur, paso)):
            if rng.random() < 0.55:
                m = raiz + 24 + escala[rng.randrange(len(escala))]
                i0 = int(c0 * SR)
                tt = _t(1.2)
                b = (np.sin(2 * np.pi * _nota(m) * tt) + 0.3 * np.sin(2 * np.pi * _nota(m) * 2.76 * tt)) * np.exp(-tt * 3.5) * 0.07
                x[i0:i0 + len(b)] += b[: max(0, n - i0)]
    # dron y racimos disonantes (terror)
    if genero in ("terror", "traicion"):
        x += np.sin(2 * np.pi * _nota(raiz - 24) * t) * 0.12 * (0.7 + 0.3 * np.sin(2 * np.pi * 0.07 * t))
        x += _lp(nr.standard_normal(n), 120) * 0.25
        for c0 in np.arange(rng.uniform(4, 7), dur, rng.uniform(6, 9)):
            i0 = int(c0 * SR)
            tt = _t(2.5)
            cl = sum(np.sin(2 * np.pi * _nota(raiz + 12 + d) * tt) for d in (0, 1, 6)) * _env(len(tt), 1.2, 1.0) * 0.05
            x[i0:i0 + len(cl)] += cl[: max(0, n - i0)]
    if genero == "humor":
        return _humor(x * 0.0, dur, semilla, giro, raiz, escala, prog, bpm, rng, nr)
    # tensión antes del giro, golpe en el giro y silencio breve
    i_g = int(giro * SR)
    sube = int(1.6 * SR)
    if 0 < i_g - sube:
        tt = _t(1.6)
        riser = _bp(nr.standard_normal(len(tt)), 300, 5000) * (tt / 1.6) ** 2.5 * 0.35
        x[i_g - sube:i_g] += riser
    hueco = np.ones(n)
    a, b = i_g, min(n, i_g + int(0.9 * SR))
    hueco[a:b] = np.linspace(0.0, 1.0, b - a) ** 2 if b > a else 1
    x *= hueco
    boom = sfx("golpe", nr) * 1.2
    x[i_g:i_g + len(boom)] += boom[: max(0, n - i_g)]
    return x


def _pluck(f, d, caida=9.0):
    tt = _t(d)
    return (np.sin(2 * np.pi * f * tt) + 0.35 * np.sin(4 * np.pi * f * tt) + 0.12 * np.sin(6 * np.pi * f * tt)) * np.exp(-tt * caida)


def _humor(x, dur, semilla, giro, raiz, escala, prog, bpm, rng, nr):
    """Música de comedia: bajo saltarín (oom-pah), acordes cortos a contratiempo, melodía de pizzicato con silencios y
    un «ta-chán» en el remate (sin subida de tensión ni golpe de miedo)."""
    n = len(x)
    pulso = 60.0 / bpm
    compas = 4 * pulso
    raiz = raiz + 5 if raiz < 50 else raiz
    for k, c0 in enumerate(np.arange(0, dur, pulso)):
        grado = prog[int(c0 / (compas * 2)) % len(prog)]
        i0 = int(c0 * SR)
        if k % 2 == 0:       # bajo: tónica y quinta alternas
            m = raiz - 12 + escala[grado % 7] + (0 if (k // 2) % 2 == 0 else 7)
            b = _pluck(_nota(m), pulso * 0.9, 7.0) * 0.30
        else:                # acorde corto a contratiempo
            notas = [raiz + escala[(grado + j) % 7] + 12 * ((grado + j) // 7) for j in (0, 2, 4)]
            b = sum(_pluck(_nota(m + 12), pulso * 0.5, 16.0) for m in notas) * 0.07
        x[i0:i0 + len(b)] += b[: max(0, n - i0)]
    paso = pulso / 2
    m_prev = raiz + 12
    for k, c0 in enumerate(np.arange(compas, dur, paso)):
        if rng.random() < 0.42:
            continue
        grado = prog[int(c0 / (compas * 2)) % len(prog)]
        cand = [raiz + 12 + escala[(grado + j) % 7] + 12 * ((grado + j) // 7) for j in (0, 2, 4, 1, 5)]
        m = min(cand, key=lambda v: abs(v - m_prev) + rng.random() * 4)
        m_prev = m
        i0 = int(c0 * SR)
        b = _pluck(_nota(m + 12), paso * 1.6, 11.0) * 0.11
        x[i0:i0 + len(b)] += b[: max(0, n - i0)]
    # remate: pequeña pausa y «ta-chán»
    i_g = int(giro * SR)
    a, b2 = max(0, i_g - int(0.35 * SR)), min(n, i_g + int(0.15 * SR))
    if b2 > a:
        x[a:b2] *= np.linspace(1.0, 0.0, b2 - a)
    for j, (dt, m) in enumerate(((0.15, raiz + 19), (0.32, raiz + 24))):
        i0 = int((giro + dt) * SR)
        tad = sum(_pluck(_nota(m + d), 0.9, 4.0 if j else 9.0) for d in (0, 4, 7)) * 0.09
        x[i0:i0 + len(tad)] += tad[: max(0, n - i0)]
    return x


# ---------------------------------------------------------------- mezcla
def _envolvente(x, ventana=0.12):
    k = max(1, int(ventana * SR))
    return np.sqrt(np.convolve(x ** 2, np.ones(k) / k, mode="same"))


def mezclar(plan, ruta_wav):
    n = int(plan.total * SR)
    voz = np.zeros(n)
    for f in plan.beats:
        a, _ = plan.audios[f["i"]]
        i0 = int(f["t_voz"] * SR)
        voz[i0:i0 + len(a)] += a[: max(0, n - i0)]
    semilla = plan.semilla
    rng = np.random.default_rng(semilla % (2 ** 32))
    mus = musica(plan.h["genero"], plan.total, semilla, plan.giro)
    env = _envolvente(voz)
    duck = 1.0 - 0.6 * np.clip(env / 0.08, 0, 1)
    duck = _lp(duck, 3)
    amb = np.zeros(n)
    for i, (t0, t1) in enumerate(plan.escenas_t):
        i0, i1 = int(max(0, t0) * SR), min(n, int(t1 * SR))
        if i1 > i0:
            a = ambiente(plan.sets[i].sonido, (i1 - i0) / SR + 0.05, rng)[: i1 - i0]   # +0,05 s: el redondeo
            if len(a) < i1 - i0:                                                          # no deja muestras sueltas
                a = np.pad(a, (0, i1 - i0 - len(a)))
            amb[i0:i1] += a * _env(i1 - i0, 0.3, 0.3)
    ef = np.zeros(n)
    for tt, nombre in plan.sfx:
        s = sfx(nombre, rng)
        i0 = int(tt * SR)
        ef[i0:i0 + len(s)] += s[: max(0, n - i0)]
    for i in range(1, len(plan.escenas_t)):
        s = sfx("whoosh", rng)
        i0 = int(max(0, plan.escenas_t[i][0] - 0.3) * SR)
        ef[i0:i0 + len(s)] += s[: max(0, n - i0)] * 0.6
    mezcla = voz * 1.0 + mus * 0.5 * duck + amb * 0.6 + ef * 0.55
    mezcla = np.tanh(mezcla * 0.9) / 0.9
    crudo = ruta_wav + ".crudo.wav"
    wavfile.write(crudo, SR, (mezcla / max(1e-6, np.max(np.abs(mezcla))) * 0.8).astype(np.float32))
    _normalizar(crudo, ruta_wav)
    os.remove(crudo)
    return {"voz_rms": float(np.sqrt(np.mean(voz ** 2))), "musica_rms": float(np.sqrt(np.mean(mus ** 2)))}


def _normalizar(entrada, salida):
    """loudnorm en dos pasadas a -14 LUFS integrados y -1,5 dBTP."""
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", entrada, "-af", "loudnorm=I=%.1f:TP=-1.5:LRA=11:print_format=json" % LUFS,
                        "-f", "null", "-"], capture_output=True, text=True)
    m = json.loads(re.search(r"\{[^{}]*\"input_i\"[^{}]*\}", r.stderr, re.S).group(0))
    af = ("loudnorm=I=%.1f:TP=-1.5:LRA=11:measured_I=%s:measured_TP=%s:measured_LRA=%s:measured_thresh=%s:offset=%s:linear=true"
          % (LUFS, m["input_i"], m["input_tp"], m["input_lra"], m["input_thresh"], m["target_offset"]))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", entrada, "-af", af, "-ar", str(SR), "-ac", "2", salida], check=True)

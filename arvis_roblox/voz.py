"""VIDEO EDITOR · narración y diálogos en español con Kokoro-82M (Apache-2.0), en local y sin coste.

Cada personaje tiene su voz (mezcla de estilos, velocidad, semitonos y efecto) en datos/personajes.json.
El narrador usa «alex_grave», la voz que eligió Aleksei el 12/12/2026.
Adaptado de arvis-shorts/arvis_lifehacks/voz.py (rama vida, commit 4e83fc2): reparto de tiempos por palabra
anclado a los silencios reales del audio. La voz se guarda en caché: el mismo texto con la misma voz suena igual.
"""
import hashlib
import os
import re
import subprocess
import tempfile
from math import gcd

import numpy as np
from scipy.io import wavfile
from scipy.signal import resample_poly

from . import recursos
from .config import CACHE, SR

NARRADOR = {"mezcla": {"em_alex": 0.75, "im_nicola": 0.25}, "velocidad": 1.10, "tono": 0.0}
LOCUCION = ("highpass=f=70,equalizer=f=300:t=q:w=1:g=-1.5,equalizer=f=3500:t=q:w=1.2:g=2,"
            "deesser=i=0.4:m=0.5:f=0.5,acompressor=threshold=-20dB:ratio=3:attack=5:release=90:makeup=2")
EFECTOS = {"eco": "aecho=0.8:0.7:60|180:0.35|0.2,lowpass=f=5200", "radio": "highpass=f=400,lowpass=f=3200"}
_K = {}


def _kokoro():
    if "k" not in _K:
        from kokoro_onnx import Kokoro
        _K["k"] = Kokoro(*recursos.modelo_kokoro())
    return _K["k"]


def _af(x, cadena, sr):
    with tempfile.TemporaryDirectory() as d:
        a, b = os.path.join(d, "a.wav"), os.path.join(d, "b.wav")
        wavfile.write(a, sr, x.astype(np.float32))
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", a, "-af", cadena, "-ar", str(SR), "-ac", "1",
                        "-c:a", "pcm_f32le", b], check=True)
        return wavfile.read(b)[1].astype(np.float64)


def _crudo(texto, cfg, ritmo):
    """Audio de Kokoro a 24 kHz, guardado en caché (int16) la primera vez."""
    clave = hashlib.sha1(("%s|%.4f|%s" % (sorted(cfg["mezcla"].items()), cfg["velocidad"] / ritmo, texto)).encode()).hexdigest()[:20]
    ruta = os.path.join(CACHE, "voz", clave + ".npz")
    if os.path.exists(ruta):
        z = np.load(ruta)
        return z["a"].astype(np.float64) / 32767.0, int(z["sr"])
    k = _kokoro()
    estilo = sum(k.get_voice_style(v) * p for v, p in cfg["mezcla"].items()) / sum(cfg["mezcla"].values())
    a, sr = k.create(texto, voice=estilo, speed=cfg["velocidad"] / ritmo, lang="es")
    q = np.clip(np.round(np.asarray(a, dtype=np.float64) * 32767), -32767, 32767).astype(np.int16)
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    np.savez_compressed(ruta + ".part.npz", a=q, sr=np.array(sr))
    os.replace(ruta + ".part.npz", ruta)
    return q.astype(np.float64) / 32767.0, int(sr)


def _pesos(palabras):
    try:
        from kokoro_onnx.tokenizer import Tokenizer
        tok = _K.setdefault("tok", Tokenizer())
        fon = [tok.phonemize(re.sub(r"[^\w]", "", w) or w, "es") for w in palabras]
        return [max(1, len(re.sub(r"[ˈˌ\s]", "", f))) for f in fon]
    except Exception:
        return [max(1, len(re.sub(r"\W", "", w))) for w in palabras]


def _reparto(texto, dur):
    ws = texto.split()
    pesos = _pesos(ws)
    tot, acc, out = float(sum(pesos) or 1), 0.0, []
    for w, p in zip(ws, pesos):
        t0 = dur * acc / tot
        acc += p
        out.append({"w": w, "t0": t0, "t1": dur * acc / tot})
    return out


def _huecos(a, sr):
    k = max(1, int(0.01 * sr))
    env = np.sqrt(np.convolve(a ** 2, np.ones(k) / k, mode="same"))
    sil = env < 0.03 * (np.max(env) or 1)
    out, i, n = [], 0, len(sil)
    while i < n:
        if sil[i]:
            j = i
            while j < n and sil[j]:
                j += 1
            if i > 0 and j < n and (j - i) / sr >= 0.07:
                out.append((i / sr, j / sr))
            i = j
        else:
            i += 1
    return out


def tiempos(texto, a, sr):
    """Tiempo de cada palabra: grupos por puntuación anclados a silencios reales y, dentro, reparto por fonemas."""
    ws = texto.split()
    if not ws:
        return []
    grupos, act = [], []
    for w in ws:
        act.append(w)
        if re.search(r"[,.;:?!…]$", w):
            grupos.append(act)
            act = []
    if act:
        grupos.append(act)
    pesos_g = [sum(_pesos(g)) + 3 for g in grupos]
    nz = np.where(np.abs(a) > 0.01)[0]
    ini, fin = (nz[0] / sr, nz[-1] / sr) if len(nz) else (0.0, len(a) / sr)
    huecos = [h for h in _huecos(a, sr) if ini < h[0] and h[1] < fin]
    tot, acc, cortes, usados = float(sum(pesos_g)), 0.0, [], set()
    for p in pesos_g[:-1]:
        acc += p
        esperado = ini + (fin - ini) * acc / tot
        cand = [(abs((h[0] + h[1]) / 2 - esperado), i) for i, h in enumerate(huecos) if i not in usados]
        cand = [c for c in cand if c[0] <= 0.6]
        if cand:
            i = min(cand)[1]
            usados.add(i)
            cortes.append(huecos[i])
        else:
            cortes.append((esperado, esperado))
    cortes.sort()
    limites = [ini] + [x for c in cortes for x in c] + [fin]
    out = []
    for gi, g in enumerate(grupos):
        g0, g1 = limites[2 * gi], max(limites[2 * gi] + 0.05, limites[2 * gi + 1])
        for p in _reparto(" ".join(g), g1 - g0):
            out.append({"w": p["w"], "t0": round(float(g0 + p["t0"]), 3), "t1": round(float(g0 + p["t1"]), 3)})
    return out


def config_de(voz_id, reparto):
    if voz_id == "narrador":
        return NARRADOR
    return reparto[voz_id]["voz"]


def sintetizar(texto, cfg, ritmo=1.0):
    """Devuelve (audio float32 a 48 kHz mono, [{w, t0, t1}]). ritmo < 1 habla más rápido."""
    texto = re.sub(r"\s+", " ", texto).strip()
    a, sr0 = _crudo(texto, cfg, ritmo)
    k = gcd(SR, sr0)
    a = resample_poly(a, SR // k, sr0 // k)
    nz = np.where(np.abs(a) > 0.01)[0]
    if len(nz):
        a = a[max(0, nz[0] - int(0.05 * SR)): nz[-1] + int(0.08 * SR)]
    cadena = LOCUCION
    if cfg.get("tono"):
        cadena = "rubberband=pitch=%.5f:formant=preserved," % (2 ** (cfg["tono"] / 12.0)) + cadena
    if cfg.get("efecto") in EFECTOS:
        cadena += "," + EFECTOS[cfg["efecto"]]
    a = _af(a, cadena, SR)
    palabras = tiempos(texto, a, SR)
    pico = float(np.max(np.abs(a))) or 1.0
    return (a / pico * 0.85).astype(np.float32), palabras

"""QUALITY AUDITOR · controles medidos sobre el MP4 real + rúbrica de 7 criterios (100 puntos, mínimo 85).

Puertas (si falla una, el vídeo no se entrega aunque tenga buena nota): formato, duración 35–60 s, sonoridad,
sin negros ni imagen congelada, sin planos tapados, personajes válidos y sin duplicados.
Rúbrica (orden de Aleksei del 13/12/2026): gancho 15 · originalidad 15 · narrativa 15 · visual 15 ·
sincronización 15 · retención potencial 15 · final 10.
Honestidad: gancho, originalidad, narrativa y final combinan la nota editorial que se puso al escribir la historia
con medidas del vídeo; no hay una IA viendo cada vídeo. La retención real solo se sabe al publicarlo.
"""
import hashlib
import json
import os
import re
import subprocess

import numpy as np
from PIL import Image

from . import historias
from .config import DURACION, FPS, H, NARRADOR, UMBRAL, W


def _ff(args):
    return subprocess.run(["ffmpeg", "-hide_banner", "-nostats"] + args + ["-f", "null", "-"], capture_output=True, text=True).stderr


def sondeo(mp4):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", mp4], capture_output=True, text=True)
    return json.loads(r.stdout or "{}")


def sha256(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def medir(mp4):
    """Medidas técnicas con FFmpeg: formato, duración, sonoridad, negros, congelados y silencios."""
    info = sondeo(mp4)
    v = next((s for s in info.get("streams", []) if s["codec_type"] == "video"), {})
    a = next((s for s in info.get("streams", []) if s["codec_type"] == "audio"), {})
    num, den = (v.get("r_frame_rate", "0/1").split("/") + ["1"])[:2]
    m = {"ancho": v.get("width"), "alto": v.get("height"), "codec_v": v.get("codec_name"), "pix": v.get("pix_fmt"),
         "fps": round(float(num) / float(den or 1), 2), "codec_a": a.get("codec_name"),
         "duracion": round(float(info.get("format", {}).get("duration", 0)), 2),
         "mb": round(os.path.getsize(mp4) / 1e6, 1)}
    s = _ff(["-i", mp4, "-filter_complex", "ebur128=peak=true", "-map", "0:a"])
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", s)
    tp = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", s)
    m["lufs"] = float(i[-1]) if i else None
    m["pico_dbtp"] = float(tp[-1]) if tp else None
    s = _ff(["-i", mp4, "-vf", "blackdetect=d=0.4:pix_th=0.08", "-an"])
    m["negros"] = [(float(a), float(b)) for a, b in re.findall(r"black_start:([\d.]+) black_end:([\d.]+)", s)]
    s = _ff(["-i", mp4, "-vf", "freezedetect=n=-55dB:d=2.5", "-an"])
    m["congelados"] = [float(x) for x in re.findall(r"freeze_duration: ([\d.]+)", s)]
    s = _ff(["-i", mp4, "-af", "silencedetect=n=-45dB:d=1.2", "-vn"])
    m["silencios"] = [float(x) for x in re.findall(r"silence_duration: ([\d.]+)", s)]
    return m


def imagen(stills):
    """Brillo, contraste y «plano tapado» (un solo color ocupa casi toda la imagen: la cámara choca con algo)."""
    out = []
    for ruta in stills:
        im = np.asarray(Image.open(ruta).convert("RGB").resize((180, 320)), dtype=np.int32)
        lum = (im[..., 0] * 299 + im[..., 1] * 587 + im[..., 2] * 114) / 1000
        q = (im // 24).reshape(-1, 3)
        _, cuentas = np.unique(q[:, 0] * 10000 + q[:, 1] * 100 + q[:, 2], return_counts=True)
        out.append({"still": os.path.basename(ruta), "brillo": round(float(lum.mean()), 1),
                    "contraste": round(float(lum.std()), 1), "color_dominante": round(float(cuentas.max() / q.shape[0]), 3)})
    return out


def evaluar(h, informe, carpeta, otras=(), shas_previos=(), reparto=None):
    """Devuelve el dictamen: puertas, medidas, desglose de la nota y decisión."""
    mp4 = os.path.join(carpeta, informe["mp4"])
    m = medir(mp4)
    img = imagen([os.path.join(carpeta, s) for s in informe["stills"]])
    puertas, avisos = {}, []
    puertas["formato"] = (m["ancho"], m["alto"], m["codec_v"], m["pix"], m["codec_a"]) == (W, H, "h264", "yuv420p", "aac") and abs(m["fps"] - FPS) < 0.1
    puertas["duracion"] = DURACION[0] <= m["duracion"] <= DURACION[1]
    lufs_ok = m["lufs"] is not None and -15.5 <= m["lufs"] <= -12.5
    pico_ok = m["pico_dbtp"] is not None and m["pico_dbtp"] <= -0.8
    puertas["sonoridad"] = lufs_ok
    negros = [b - a for a, b in m["negros"] if a > 0.3]
    puertas["sin_negros"] = not any(d > 0.6 for d in negros)
    puertas["sin_congelados"] = not m["congelados"]
    tapados = [x for x in img if x["color_dominante"] > 0.55 or x["brillo"] < 10]
    puertas["sin_planos_tapados"] = len(tapados) <= 1
    if tapados:
        avisos.append("fotogramas dudosos: " + ", ".join(x["still"] for x in tapados))
    reparto = reparto or {}
    puertas["personajes"] = all(p in reparto for p in h["personajes"]) if reparto else True
    sims = [(historias.similitud(h, o), o["id"]) for o in otras if o["id"] != h["id"]]
    max_sim = max(sims)[0] if sims else 0.0
    sha = sha256(mp4)
    puertas["sin_duplicados"] = max_sim <= 0.5 and sha not in set(shas_previos)

    beats = informe["beats"]
    planos = informe["planos"]
    dur = m["duracion"]
    ed = h["editorial"]
    # 1) gancho (15)
    fin_gancho = beats[0]["voz_t1"] if beats else 99
    primer_corte = planos[1]["t0"] if len(planos) > 1 else 99
    rapidez = min(1.0, max(0.0, (5.0 - fin_gancho) / 1.8))       # 1 si el gancho acaba antes de 3,2 s; 0 a partir de 5 s
    g = ed["gancho"] * 0.9 + 3.0 * rapidez + 1.5 * (primer_corte <= 4.6) + 1.5 * bool(h.get("portada"))
    # 2) originalidad (15)
    o = ed["originalidad"] + (5 if max_sim <= 0.15 else 3 if max_sim <= 0.25 else 1 if max_sim <= 0.35 else 0)
    # 3) narrativa (15)
    giro_rel = informe["giro"] / max(1.0, dur)
    dialogo = sum(1 for b in beats if b["voz"] != NARRADOR) / max(1, len(beats))
    n = ed["narrativa"] + 2.5 * (0.4 <= giro_rel <= 0.88) + 1.5 * (8 <= len(beats) <= 18) + 1.0 * (0.2 <= dialogo <= 0.75)
    # 4) visual (15)
    tipos = {p["tipo"] for p in planos}
    largos = [p["t1"] - p["t0"] for p in planos]
    medio = sum(largos) / max(1, len(largos))
    consecutivos = sum(1 for a, b in zip(planos, planos[1:]) if a["tipo"] == b["tipo"])
    malos = len(tapados) + sum(1 for x in img if x["contraste"] < 10)
    v = ((4 if len(tipos) >= 5 else 2.5 if len(tipos) >= 4 else 1) + (3 if len(informe["escenarios"]) >= 2 else 1.5)
         + max(0, 5 - 2 * malos) + (3 if 1.8 <= medio <= 4.0 else 1.5) - consecutivos)
    # 5) sincronización (15)
    ventanas = [(b["voz_t0"] - 0.08, b["t1"] + 0.3) for b in beats]
    fuera = sum(1 for a, b in informe["subtitulos"] if not any(x0 <= a and b <= x1 for x0, x1 in ventanas))
    silencios_largos = [s for s in m["silencios"] if s > 1.6]
    sy = (6 if fuera == 0 else max(0, 6 - fuera)) + 4 * lufs_ok + 2 * pico_ok + 3 * (not silencios_largos)
    # 6) retención potencial (15)
    r = ((4 if dur <= 50 else 2.5) + (4 if medio <= 3.5 else 2 if medio <= 4.5 else 0) + 3 * rapidez
         + 2 * (len(informe["sfx"]) >= 2) + 2 * bool(h.get("portada")))
    # 7) final (10)
    ultimo = h["escenas"][-1]["beats"][-1]["texto"].strip()
    f = ed["final"] * 0.7 + 1.5 * (dur - informe["giro"] >= 3.0) + 1.5 * bool(re.search(r"[?!…]$", ultimo))
    desglose = {"gancho": round(min(15, g), 1), "originalidad": round(min(15, o), 1), "narrativa": round(min(15, n), 1),
                "visual": round(min(15, max(0, v)), 1), "sincronizacion": round(min(15, sy), 1),
                "retencion": round(min(15, r), 1), "final": round(min(10, f), 1)}
    nota = round(sum(desglose.values()), 1)
    if not pico_ok:
        avisos.append("pico de audio por encima de -0,8 dBTP")
    if silencios_largos:
        avisos.append("silencios largos: %s s" % silencios_largos)
    if fuera:
        avisos.append("%d subtítulos fuera de su frase" % fuera)
    if max_sim > 0.25:
        avisos.append("parecida a otra historia (%.2f)" % max_sim)
    aprobado = all(puertas.values()) and nota >= UMBRAL
    return {"id": h["id"], "nota": nota, "desglose": desglose, "puertas": puertas, "aprobado": aprobado,
            "decision": "Aprobado" if aprobado else ("Puerta fallida: " + ", ".join(k for k, ok in puertas.items() if not ok)
                                                       if not all(puertas.values()) else "Nota < %d" % UMBRAL),
            "avisos": avisos, "medidas": m, "imagen": img, "similitud_max": round(max_sim, 3), "sha256": sha}

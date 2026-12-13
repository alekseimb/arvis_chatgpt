"""VIDEO EDITOR · montaje automático: render de cada fotograma → FFmpeg (escala a 1080×1920, subtítulos, audio).

Guarda también fotogramas de control (para el QUALITY AUDITOR) y la portada con la frase de gancho.
"""
import json
import os
import subprocess
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import audio, director, personajes, recursos, subtitulos
from .config import FPS, H, RH, RW, W
from .render import Renderizador, apilar

_R = {}


def renderizador():
    if "r" not in _R:
        _R["r"] = Renderizador()
    return _R["r"]


def _fotograma(r, plan, t):
    estados = director.personajes_en(plan, t)
    e = director.escena_en(plan, t)
    cast, techo = plan.piezas_set[e]
    filas = []
    for pj, est in estados:
        filas += personajes.piezas(plan.reparto[pj], est)
    chars = apilar(filas)
    inst = np.concatenate([cast, chars, techo]) if len(techo) else np.concatenate([cast, chars])
    cam = director.camara_en(plan, t, estados)
    amb = director.ambiente_en(plan, t, estados)
    post = director.post_en(plan, t)
    return r.dibujar(inst, cam, amb, post, n_sombra=len(cast) + len(chars))


def _portada(img, texto, ruta):
    im = img.resize((W, H), Image.LANCZOS)
    d = ImageDraw.Draw(im)
    f = ImageFont.truetype(recursos.fuente(), 120)
    lineas, act = [], ""
    for w in texto.upper().split():
        prueba = (act + " " + w).strip()
        if d.textlength(prueba, font=f) > W - 140 and act:
            lineas.append(act)
            act = w
        else:
            act = prueba
    lineas.append(act)
    y = 230
    for ln in lineas:
        x = (W - d.textlength(ln, font=f)) / 2
        d.text((x, y), ln, font=f, fill=(255, 216, 77), stroke_width=10, stroke_fill=(0, 0, 0))
        y += 140
    im.save(ruta, quality=90)


def producir(h, salida, semilla=0, max_seg=None):
    """Produce el Short de la historia h en la carpeta salida. Devuelve el informe de montaje."""
    os.makedirs(salida, exist_ok=True)
    os.makedirs(os.path.join(salida, "stills"), exist_ok=True)
    tiempos = {}
    t0 = time.time()
    plan = director.preparar(h, semilla=semilla)
    tiempos["voz_y_plan"] = round(time.time() - t0, 1)
    total = plan.total if max_seg is None else min(plan.total, max_seg)
    wav = os.path.join(salida, "mezcla.wav")
    ass = os.path.join(salida, "subtitulos.ass")
    t0 = time.time()
    mezcla = audio.mezclar(plan, wav)
    cubre = subtitulos.generar(plan, ass, portada=h.get("portada"))
    tiempos["audio_y_subtitulos"] = round(time.time() - t0, 1)
    mp4 = os.path.join(salida, "%s.mp4" % h["id"])
    fuentes = recursos.carpeta_fuentes()
    vf = "vflip,scale=%d:%d:flags=lanczos,ass=%s:fontsdir=%s" % (W, H, ass, fuentes)
    cmd = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (RW, RH),
           "-r", str(FPS), "-i", "-", "-i", wav, "-vf", vf, "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-maxrate", "6M", "-bufsize", "12M",
           "-profile:v", "high", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest",
           "-movflags", "+faststart", mp4]
    t0 = time.time()
    r = renderizador()
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    n = int(round(total * FPS))
    controles = sorted(set([int(0.6 * FPS)] + [int(k * FPS) for k in np.arange(3.0, total, 3.0)] +
                           [int((plan.giro + 0.6) * FPS)]))
    stills = []
    img_giro = None
    for i in range(n):
        t = i / FPS
        b = _fotograma(r, plan, t)
        ff.stdin.write(b)
        if i in controles:
            im = Image.frombytes("RGB", (RW, RH), b).transpose(Image.FLIP_TOP_BOTTOM)
            ruta = os.path.join(salida, "stills", "t%05.1f.jpg" % t)
            im.save(ruta, quality=85)
            stills.append(ruta)
            if i == int((plan.giro + 0.6) * FPS):
                img_giro = im
    ff.stdin.close()
    if ff.wait() != 0:
        raise RuntimeError("FFmpeg falló al montar %s" % h["id"])
    tiempos["render_y_codificacion"] = round(time.time() - t0, 1)
    portada = os.path.join(salida, "portada.jpg")
    _portada(img_giro or Image.open(stills[0]), h.get("portada") or h["titulo"], portada)
    informe = {
        "id": h["id"], "titulo": h["titulo"], "genero": h["genero"], "duracion": round(total, 2), "ritmo_voz": round(plan.ritmo, 3),
        "planos": [{"t0": round(p["t0"], 2), "t1": round(p["t1"], 2), "tipo": p["tipo"], "foco": p["foco"]} for p in plan.planos],
        "escenarios": [s.nombre + ":" + s.variante for s in plan.sets],
        "beats": [{"t0": round(f["t0"], 2), "t1": round(f["t1"], 2), "voz": f["beat"]["voz"],
                   "voz_t0": round(f["t_voz"], 2), "voz_t1": round(f["t_fin_voz"], 2),
                   "palabras": len(f["beat"]["texto"].split()), "giro": bool(f["beat"].get("giro"))} for f in plan.beats],
        "subtitulos": [[round(a, 2), round(b, 2)] for a, b in cubre],
        "giro": round(plan.giro, 2), "sfx": [[round(t, 2), s] for t, s in plan.sfx], "mezcla": mezcla,
        "personajes": sorted({pj for pista in plan.pistas for pj in pista}),
        "stills": [os.path.relpath(s, salida) for s in stills], "portada": "portada.jpg", "mp4": os.path.basename(mp4),
        "tiempos_s": tiempos,
    }
    with open(os.path.join(salida, "montaje.json"), "w", encoding="utf-8") as f:
        json.dump(informe, f, ensure_ascii=False, indent=1)
    os.remove(wav)
    return informe


def hoja_planos(plan, ruta, ancho=240):
    """Un fotograma en la mitad de cada plano, en una hoja de contactos (revisión rápida sin montar el vídeo)."""
    r = renderizador()
    ims = []
    for pl in plan.planos:
        t = (pl["t0"] + pl["t1"]) / 2
        b = _fotograma(r, plan, t)
        ims.append(Image.frombytes("RGB", (RW, RH), b).transpose(Image.FLIP_TOP_BOTTOM))
    alto = int(ancho * RH / RW)
    cols = 7
    filas = (len(ims) + cols - 1) // cols
    hoja = Image.new("RGB", (cols * ancho, filas * alto))
    d = ImageDraw.Draw(hoja)
    for i, (im, pl) in enumerate(zip(ims, plan.planos)):
        x, y = (i % cols) * ancho, (i // cols) * alto
        hoja.paste(im.resize((ancho, alto)), (x, y))
        d.text((x + 6, y + 6), "%d %s" % (i + 1, pl["tipo"]), fill=(255, 255, 0))
    hoja.save(ruta, quality=85)
    return ruta

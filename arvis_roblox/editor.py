"""VIDEO EDITOR · montaje automático: render nativo de cada fotograma (1080×1920, 60 fps) → FFmpeg (subtítulos, audio,
H.264 BT.709 de alta calidad para subir a YouTube Shorts).

Guarda también fotogramas de control (para el QUALITY AUDITOR), fotogramas de referencia sin pérdida (para medir lo
que pierde la compresión), el encuadre de cada plano y la portada con la frase de gancho.
"""
import json
import os
import subprocess
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from . import audio, director, personajes, recursos, subtitulos
from .config import CRF, FPS, H, PRESET, RH, RW, W
from .render import Renderizador, apilar, proyectar

# planos en los que la cara del personaje en foco tiene que verse dentro del encuadre
PLANOS_CON_CARA = {"medio", "primer_plano", "contrapicado", "picado", "dos", "hombro", "orbita", "seguimiento", "revelacion",
                   "fija"}

_R = {}


def renderizador():
    if "r" not in _R:
        _R["r"] = Renderizador()
    return _R["r"]


def _fotograma(r, plan, t, devolver_cam=False):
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
    b = r.dibujar(inst, cam, amb, post, n_sombra=len(cast) + len(chars))
    return (b, cam, estados, post) if devolver_cam else b


def _encuadre(plan, pl, t, cam, estados):
    """Dónde cae la cabeza del personaje en foco (coordenadas de pantalla −1..1). None si no hay que comprobarlo."""
    est = dict(estados)
    if pl["tipo"] not in PLANOS_CON_CARA or pl["foco"] not in est:
        return None
    x, y, z = proyectar(cam, personajes.punto_cabeza(plan.reparto[pl["foco"]], est[pl["foco"]]))
    return {"t": round(t, 2), "tipo": pl["tipo"], "foco": pl["foco"], "x": round(x, 3), "y": round(y, 3),
            "dentro": bool(z > 0 and abs(x) <= 0.92 and abs(y) <= 0.92)}


def comando_ffmpeg(ass, wav, mp4, refs_dir, refs, fuentes):
    """H.264 para YouTube: 1080×1920 nativo, 60 fps, CRF 12 «slow», GOP de 2 s, 2 B-frames, BT.709 etiquetado,
    4:2:0 con conversión de color precisa. Una rama del mismo filtro guarda en PNG (sin pérdida) los fotogramas de
    referencia ya con subtítulos, para que el QUALITY AUDITOR mida exactamente lo que pierde la compresión."""
    sel = "+".join("eq(n\\,%d)" % k for k in refs)
    fc = ("[0:v]vflip,ass=%s:fontsdir=%s,split=2[a][b];"
          "[a]scale=out_color_matrix=bt709:out_range=tv:flags=lanczos+accurate_rnd+full_chroma_int,format=yuv420p[v];"
          "[b]select='%s'[r]" % (ass, fuentes, sel))
    return ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (RW, RH),
            "-r", str(FPS), "-i", "-", "-i", wav, "-filter_complex", fc,
            "-map", "[v]", "-map", "1:a", "-c:v", "libx264", "-preset", PRESET, "-tune", "animation", "-crf", str(CRF),
            "-refs", "4", "-bf", "2", "-g", str(2 * FPS), "-keyint_min", str(FPS), "-maxrate", "30M", "-bufsize", "60M",
            "-profile:v", "high", "-level:v", "4.2", "-pix_fmt", "yuv420p",
            "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-color_range", "tv",
            "-c:a", "aac", "-b:a", "320k", "-ar", "48000", "-shortest", "-movflags", "+faststart", mp4,
            "-map", "[r]", "-fps_mode", "passthrough", "-f", "image2", os.path.join(refs_dir, "r%02d.png")]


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
    n = int(round(total * FPS))
    controles = sorted(set([int(0.6 * FPS)] + [int(k * FPS) for k in np.arange(3.0, total, 3.0)] +
                           [int((plan.giro + 0.6) * FPS)]))
    controles = [k for k in controles if k < n]
    # los fotogramas de control no caen en un fundido ni en un corte a negro (medirían una imagen lisa)
    def _limpio(k):
        for d in range(0, int(1.2 * FPS), max(1, FPS // 10)):
            if k + d < n and director.post_en(plan, (k + d) / FPS)["fade"] < 0.01:
                return k + d
        return k
    controles = sorted(set(_limpio(k) for k in controles))
    refs_dir = os.path.join(salida, "referencia")
    os.makedirs(refs_dir, exist_ok=True)
    for f in os.listdir(refs_dir):
        os.remove(os.path.join(refs_dir, f))
    refs = controles[1::2] + ([controles[-1]] if len(controles) % 2 else [])   # ~7 fotogramas repartidos
    refs = sorted(set(refs))
    cmd = comando_ffmpeg(ass, wav, mp4, refs_dir, refs, fuentes)
    # encuadre: la mitad (y el final en las revelaciones) de cada plano
    muestras = {}
    for pl in plan.planos:
        for tm in ((pl["t0"] + pl["t1"]) / 2, pl["t1"] - 0.1) if pl["tipo"] == "revelacion" else ((pl["t0"] + pl["t1"]) / 2,):
            if tm < total:
                muestras.setdefault(int(tm * FPS), pl)
    encuadres, luz, efectos = [], [], set()
    t0 = time.time()
    r = renderizador()
    ff = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    stills = []
    img_giro = None
    for i in range(n):
        t = i / FPS
        b, cam, estados, post = _fotograma(r, plan, t, devolver_cam=True)
        ff.stdin.write(b)
        luz.append(float(np.frombuffer(b, np.uint8)[::2999].mean()))
        if post.get("fade", 0) > 0.005 or post.get("flash", 0) > 0.005:
            efectos.add(i)
        if i in muestras:
            e = _encuadre(plan, muestras[i], t, cam, estados)
            if e:
                encuadres.append(e)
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
    # parpadeo: saltos de brillo medio entre fotogramas seguidos que no coinciden con un corte, un destello o un apagón
    cortes = ({int(round(p["t0"] * FPS)) for p in plan.planos} | {int(round(x * FPS)) for x in plan.flashes}
              | {int(round(tt * FPS)) for ev in plan.apagones.values() for tt, _ in ev})
    for f in plan.beats:       # luces que parpadean a propósito
        if f["beat"].get("luz") in ("parpadeo", "destello", "apagon", "enciende"):
            efectos.update(range(int(f["t0"] * FPS), int(f["t1"] * FPS) + 1))
    saltos = [abs(b - a) for k, (a, b) in enumerate(zip(luz, luz[1:]), start=1)
              if not any(abs(k - c) <= 6 for c in cortes) and k not in efectos and k - 1 not in efectos]
    referencias = [{"n": k, "t": round(k / FPS, 2), "png": os.path.relpath(os.path.join(refs_dir, "r%02d.png" % (j + 1)), salida)}
                   for j, k in enumerate(refs)]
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
        "referencias": referencias, "encuadres": encuadres,
        "parpadeo": {"salto_max": round(max(saltos), 1) if saltos else 0.0, "saltos_mayores_8": sum(1 for x in saltos if x > 8)},
        "render": {"resolucion": "%dx%d" % (RW, RH), "fps": FPS, "msaa": r.muestras},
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

"""QUALITY AUDITOR · controles medidos sobre el MP4 real + rúbrica de 7 criterios (100 puntos, mínimo 85).

Puertas (si falla una, el vídeo no se entrega aunque tenga buena nota): formato (1080×1920, 60 fps, H.264 4:2:0,
BT.709 etiquetado), duración 35–60 s, sonoridad, sin negros ni imagen congelada, sin planos tapados, calidad de imagen
(SSIM/PSNR frente a fotogramas de referencia sin pérdida, nitidez conservada, sin bloques de compresión, imagen no
borrosa), sujeto dentro del encuadre, personajes válidos y sin duplicados.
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

import tempfile

import numpy as np
from PIL import Image
from scipy import ndimage

from . import historias
from .config import BITRATE_MIN_MBPS, DURACION, FPS, H, NARRADOR, UMBRAL, W

# umbrales de la imagen (medidos sobre el MP4 final frente a los fotogramas renderizados sin pérdida)
SSIM_MIN = 0.975          # similitud estructural de la luminancia (1 = idéntico)
PSNR_MIN = 36.0           # dB, en RGB (incluye la pérdida de color del 4:2:0)
NITIDEZ_RATIO_MIN = 0.80  # nitidez del MP4 / nitidez de la referencia
NITIDEZ_MIN = 15.0        # varianza del laplaciano (mediana de los fotogramas): por debajo, imagen borrosa
BLOQUES_MAX = 1.20        # bordes en la rejilla de 8 px / bordes fuera de ella (1 = sin bloques visibles)
LISO = 20.0               # por debajo de esta nitidez el fotograma es casi liso (fundido, negro): no se mide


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
         "color": [v.get("color_space"), v.get("color_primaries"), v.get("color_transfer"), v.get("color_range")],
         "mbps_video": round(int(v.get("bit_rate") or 0) / 1e6, 2), "kbps_audio": round(int(a.get("bit_rate") or 0) / 1e3),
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


def _luma(rgb):
    rgb = rgb.astype(np.float32)
    return rgb[..., 0] * 0.2126 + rgb[..., 1] * 0.7152 + rgb[..., 2] * 0.0722


def ssim(a, b):
    """SSIM clásico (ventana gaussiana σ=1,5) sobre luminancia 0–255."""
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    f = lambda x: ndimage.gaussian_filter(x, 1.5, truncate=3.5)
    ma, mb = f(a), f(b)
    va, vb, cab = f(a * a) - ma * ma, f(b * b) - mb * mb, f(a * b) - ma * mb
    return float(np.mean(((2 * ma * mb + c1) * (2 * cab + c2)) / ((ma * ma + mb * mb + c1) * (va + vb + c2))))


def psnr(a, b):
    mse = float(np.mean((a.astype(np.float32) - b.astype(np.float32)) ** 2))
    return 99.0 if mse < 1e-9 else round(10 * np.log10(255.0 ** 2 / mse), 2)


def nitidez(y):
    return float(ndimage.laplace(y).var())


def bloques(y):
    """Bordes que caen justo en la rejilla de 8 px (bloques de compresión) frente al resto. ≈1 si no hay bloques."""
    dx = np.abs(np.diff(y, axis=1))
    cols = np.arange(dx.shape[1])
    en = dx[:, (cols % 8) == 7].mean()
    fuera = dx[:, (cols % 8) != 7].mean()
    return float(en / max(fuera, 1e-6))


def decodificar(mp4, indices, carpeta):
    """Extrae del MP4 los fotogramas indicados (convertidos a RGB con la matriz BT.709)."""
    sel = "+".join("eq(n\\,%d)" % k for k in indices)
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", mp4, "-vf",
                    "select='%s',scale=in_color_matrix=bt709:in_range=tv:flags=accurate_rnd+full_chroma_int,format=rgb24" % sel,
                    "-fps_mode", "passthrough", os.path.join(carpeta, "d%02d.png")], check=True)
    return [os.path.join(carpeta, "d%02d.png" % (i + 1)) for i in range(len(indices))]


def imagen_tecnica(mp4, informe, carpeta):
    """Calidad de imagen del MP4 frente a los fotogramas de referencia sin pérdida que guardó el editor."""
    refs = informe.get("referencias") or []
    if not refs:
        return None
    with tempfile.TemporaryDirectory() as tmp:
        decs = decodificar(mp4, [r["n"] for r in refs], tmp)
        filas = []
        for r, d in zip(refs, decs):
            ref = np.asarray(Image.open(os.path.join(carpeta, r["png"])).convert("RGB"))
            dec = np.asarray(Image.open(d).convert("RGB"))
            yr, yd = _luma(ref), _luma(dec)
            nr, nd = nitidez(yr), nitidez(yd)
            liso = nr < LISO           # fotograma casi liso (negro, fundido): nitidez y bloques no significan nada
            filas.append({"t": r["t"], "ssim": round(ssim(yr, yd), 4), "psnr": psnr(ref, dec),
                          "nitidez_ref": round(nr, 1), "nitidez_mp4": round(nd, 1),
                          "nitidez_ratio": 1.0 if liso else round(nd / nr, 3),
                          "bloques": 1.0 if liso else round(bloques(yd), 3), "brillo": round(float(yd.mean()), 1),
                          "liso": liso})
    return {"fotogramas": filas,
            "ssim_min": min(f["ssim"] for f in filas), "psnr_min": min(f["psnr"] for f in filas),
            "nitidez_ratio_min": min(f["nitidez_ratio"] for f in filas),
            "nitidez_mediana": round(float(np.median([f["nitidez_mp4"] for f in filas if not f["liso"]] or [0.0])), 1),
            "bloques_max": max(f["bloques"] for f in filas)}


def evaluar(h, informe, carpeta, otras=(), shas_previos=(), reparto=None):
    """Devuelve el dictamen: puertas, medidas, desglose de la nota y decisión."""
    mp4 = os.path.join(carpeta, informe["mp4"])
    m = medir(mp4)
    img = imagen([os.path.join(carpeta, s) for s in informe["stills"]])
    puertas, avisos = {}, []
    puertas["formato"] = ((m["ancho"], m["alto"], m["codec_v"], m["pix"], m["codec_a"]) == (W, H, "h264", "yuv420p", "aac")
                          and abs(m["fps"] - FPS) < 0.1 and m["color"] == ["bt709", "bt709", "bt709", "tv"])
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
    tec = imagen_tecnica(mp4, informe, carpeta)
    if tec is not None:
        puertas["calidad_imagen"] = (tec["ssim_min"] >= SSIM_MIN and tec["psnr_min"] >= PSNR_MIN
                                     and tec["nitidez_ratio_min"] >= NITIDEZ_RATIO_MIN and tec["bloques_max"] <= BLOQUES_MAX
                                     and tec["nitidez_mediana"] >= NITIDEZ_MIN)
        if not puertas["calidad_imagen"]:
            avisos.append("imagen: SSIM %.4f · PSNR %.1f dB · nitidez %.2f · bloques %.2f · nitidez mediana %.0f" % (
                tec["ssim_min"], tec["psnr_min"], tec["nitidez_ratio_min"], tec["bloques_max"], tec["nitidez_mediana"]))
    fuera_cuadro = [e for e in informe.get("encuadres", []) if not e["dentro"]]
    if "encuadres" in informe:
        puertas["sujeto_en_cuadro"] = len(fuera_cuadro) == 0
        if fuera_cuadro:
            avisos.append("cara fuera de encuadre en: " + ", ".join("%.1f s (%s)" % (e["t"], e["tipo"]) for e in fuera_cuadro))
    # el bitrate solo es aviso: con imagen de síntesis limpia, CRF 14 da ~5 Mbps y la pérdida medida ya es invisible
    if m.get("mbps_video") and m["mbps_video"] < BITRATE_MIN_MBPS and (tec is None or tec["ssim_min"] < 0.99):
        avisos.append("bitrate de vídeo bajo para YouTube: %.1f Mbps" % m["mbps_video"])
    if informe.get("parpadeo", {}).get("saltos_mayores_8", 0) > 0:
        avisos.append("cambios bruscos de brillo sin corte: %d" % informe["parpadeo"]["saltos_mayores_8"])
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
            "avisos": avisos, "medidas": m, "imagen": img, "imagen_tecnica": tec,
            "encuadre": {"comprobados": len(informe.get("encuadres", [])), "fuera": len(fuera_cuadro)},
            "parpadeo": informe.get("parpadeo"), "similitud_max": round(max_sim, 3), "sha256": sha}

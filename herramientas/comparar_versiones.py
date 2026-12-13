"""Compara dos MP4 del mismo Short (p. ej. v1 y v2) en los mismos instantes: recortes al 100 % lado a lado y métricas.

Uso: python herramientas/comparar_versiones.py viejo.mp4 nuevo.mp4 carpeta_salida [t1 t2 ...]
Escribe comparacion.json, comparacion.md y lado_a_lado_<t>.jpg. Las métricas son las del QUALITY AUDITOR
(nitidez = varianza del laplaciano de la luminancia; bloques = bordes en la rejilla de 8 px / resto).
"""
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from arvis_roblox import calidad, recursos  # noqa: E402


def fotograma(mp4, t, ruta):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "%.3f" % t, "-i", mp4, "-frames:v", "1", "-vf",
                    "scale=1080:1920:flags=lanczos:in_color_matrix=bt709:in_range=tv,format=rgb24", ruta], check=True)
    return np.asarray(Image.open(ruta).convert("RGB"))


def ficha(mp4, ts, tmp):
    info = calidad.sondeo(mp4)
    v = next(s for s in info["streams"] if s["codec_type"] == "video")
    num, den = v["r_frame_rate"].split("/")
    filas = []
    for t in ts:
        im = fotograma(mp4, t, os.path.join(tmp, "f.png"))
        y = calidad._luma(im)
        hsv = np.asarray(Image.fromarray(im).convert("HSV"))
        filas.append({"t": t, "nitidez": round(calidad.nitidez(y), 1), "brillo": round(float(y.mean()), 1),
                      "casi_negro_pct": round(float((y < 20).mean() * 100), 1), "saturacion": round(float(hsv[..., 1].mean()), 1),
                      "bloques": round(calidad.bloques(y), 3)})
    media = {k: round(float(np.mean([f[k] for f in filas])), 3) for k in filas[0] if k != "t"}
    return {"resolucion_codificada": "%sx%s" % (v["width"], v["height"]), "fps": round(float(num) / float(den), 2),
            "mbps_video": round(int(v.get("bit_rate") or 0) / 1e6, 2), "mb": round(os.path.getsize(mp4) / 1e6, 1),
            "color": v.get("color_space") or "sin etiquetar", "fotogramas": filas, "media": media}


def lado_a_lado(viejo, nuevo, t, ruta, caja=(240, 420, 840, 1020)):
    a = Image.fromarray(fotograma(viejo, t, "/tmp/_a.png")).crop(caja)
    b = Image.fromarray(fotograma(nuevo, t, "/tmp/_b.png")).crop(caja)
    lienzo = Image.new("RGB", (a.width * 2 + 12, a.height + 44), (20, 20, 20))
    lienzo.paste(a, (0, 44))
    lienzo.paste(b, (a.width + 12, 44))
    d = ImageDraw.Draw(lienzo)
    f = ImageFont.truetype(recursos.fuente(), 26)
    d.text((10, 8), "ANTES (v1) · %.1f s · recorte al 100 %%" % t, fill=(255, 255, 255), font=f)
    d.text((a.width + 22, 8), "DESPUÉS (v2) · %.1f s · recorte al 100 %%" % t, fill=(255, 216, 77), font=f)
    lienzo.save(ruta, quality=92)


def main(viejo, nuevo, salida, ts):
    os.makedirs(salida, exist_ok=True)
    r = {"antes": ficha(viejo, ts, salida), "despues": ficha(nuevo, ts, salida)}
    for t in ts:
        lado_a_lado(viejo, nuevo, t, os.path.join(salida, "lado_a_lado_%04.1f.jpg" % t))
    os.remove(os.path.join(salida, "f.png"))
    with open(os.path.join(salida, "comparacion.json"), "w", encoding="utf-8") as f:
        json.dump(r, f, ensure_ascii=False, indent=1)
    a, b = r["antes"], r["despues"]
    md = ["| Medida | Antes (v1) | Después (v2) |", "|---|---|---|",
          "| Resolución de render | 720×1280 escalado | 1080×1920 nativo |",
          "| Fotogramas por segundo | %g | %g |" % (a["fps"], b["fps"]),
          "| Bitrate de vídeo | %.1f Mbps | %.1f Mbps |" % (a["mbps_video"], b["mbps_video"]),
          "| Tamaño | %.1f MB | %.1f MB |" % (a["mb"], b["mb"]),
          "| Espacio de color | %s | %s |" % (a["color"], b["color"])]
    for k, n in (("nitidez", "Nitidez media (laplaciano)"), ("brillo", "Brillo medio (0–255)"),
                 ("casi_negro_pct", "Píxeles casi negros (%)"), ("saturacion", "Saturación media"),
                 ("bloques", "Bloques de compresión (1 = ninguno)")):
        md.append("| %s | %s | %s |" % (n, a["media"][k], b["media"][k]))
    with open(os.path.join(salida, "comparacion.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")
    print("\n".join(md))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2], sys.argv[3], [float(x) for x in sys.argv[4:]] or [1.5, 6.0, 12.0, 18.0, 24.0, 30.0])

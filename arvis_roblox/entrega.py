"""YOUTUBE MANAGER · paquete diario para que Aleksei revise y publique a mano (decisión del 13/12/2026).

Por cada día: los MP4 con el nombre de su franja (1200_, 1700_, 2100_), su portada y entrega.md con título,
descripción con créditos, hashtags, nota de calidad y avisos. ARVIS no sube nada a YouTube.
"""
import json
import os
import shutil

from .config import CREDITOS, FRANJAS


def descripcion(h):
    seo = h["seo"]
    return "%s\n\n%s\n\n%s" % (seo["descripcion"].strip(), " ".join(seo.get("hashtags", [])), CREDITOS)


def paquete(fecha, resultados, carpeta):
    """resultados: lista de (historia, informe de montaje, dictamen de calidad, carpeta de trabajo), ya aprobados."""
    os.makedirs(carpeta, exist_ok=True)
    md = ["# Entrega ARVIS ROBLOX · %s" % fecha, "",
          "Vídeos listos para revisar y publicar a mano en el canal nuevo. ARVIS no sube nada.", ""]
    datos = []
    for (h, inf, dic, trabajo), franja in zip(resultados, FRANJAS):
        base = "%s_%s" % (franja.replace(":", ""), h["id"])
        mp4 = os.path.join(carpeta, base + ".mp4")
        jpg = os.path.join(carpeta, base + "_portada.jpg")
        shutil.copy2(os.path.join(trabajo, inf["mp4"]), mp4)
        shutil.copy2(os.path.join(trabajo, inf["portada"]), jpg)
        d = dic["desglose"]
        m, it = dic["medidas"], dic.get("imagen_tecnica") or {}
        imagen = "%dx%d · %g fps · H.264 %.1f Mbps · %s" % (m["ancho"], m["alto"], m["fps"], m.get("mbps_video", 0),
                                                         "BT.709" if m.get("color", [None])[0] == "bt709" else "color sin etiquetar")
        if it:
            imagen += " · SSIM %.4f · PSNR %.1f dB · nitidez conservada %d %%" % (it["ssim_min"], it["psnr_min"],
                                                                               round(100 * it["nitidez_ratio_min"]))
        md += ["## %s · %s" % (franja, h["titulo"]), "",
               "- **Archivo:** %s (%.1f s, %.1f MB)" % (os.path.basename(mp4), dic["medidas"]["duracion"], dic["medidas"]["mb"]),
               "- **Nota:** %.1f / 100 · gancho %.1f · originalidad %.1f · narrativa %.1f · visual %.1f · sincronización %.1f · retención %.1f · final %.1f"
               % (dic["nota"], d["gancho"], d["originalidad"], d["narrativa"], d["visual"], d["sincronizacion"], d["retencion"], d["final"]),
               "- **Imagen:** " + imagen,
               "- **Género:** %s · **Personajes:** %s" % (h["genero"], ", ".join(h["personajes"])),
               "- **Avisos:** %s" % ("; ".join(dic["avisos"]) if dic["avisos"] else "ninguno"), "",
               "**Título**", "", "```", h["titulo"], "```", "",
               "**Descripción**", "", "```", descripcion(h), "```", ""]
        datos.append({"franja": franja, "id": h["id"], "titulo": h["titulo"], "archivo": os.path.basename(mp4),
                      "portada": os.path.basename(jpg), "nota": dic["nota"], "desglose": d, "sha256": dic["sha256"],
                      "descripcion": descripcion(h), "avisos": dic["avisos"], "imagen": imagen})
    md += ["---", "Al subir: vídeo vertical (Short), «No es contenido para niños» solo si lo decides tú, y la "
           "etiqueta de contenido alterado o sintético no hace falta (animación claramente no realista)."]
    with open(os.path.join(carpeta, "entrega.md"), "w", encoding="utf-8") as f:
        f.write("\n".join(md) + "\n")
    with open(os.path.join(carpeta, "entrega.json"), "w", encoding="utf-8") as f:
        json.dump({"fecha": fecha, "videos": datos}, f, ensure_ascii=False, indent=1)
    return os.path.join(carpeta, "entrega.md")

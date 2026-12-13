"""STORY DIRECTOR + SCREENWRITER · banco de historias: formato, validación, antiduplicados y selección diaria.

Una historia es un JSON en datos/historias/RB-NNNN.json. El formato está en docs/FORMATO_HISTORIA.md.
El validador rechaza lo que el motor no puede filmar (personajes, sitios, marcas, acciones o planos que no existen)
y lo que no cumple la orden: 35–60 s, gancho corto, un giro, final.
"""
import glob
import json
import os
import re
import unicodedata

from . import animacion, camara, escenarios
from .config import HISTORIAS, NARRADOR

GENEROS = ["terror", "misterio", "traicion", "secreto", "inesperado", "humor"]
EMOCIONES = ["neutral", "feliz", "miedo", "enfado", "sospecha", "sorpresa", "triste", "malvado"]
SFX = ["notificacion", "puerta", "pasos", "golpe", "trueno", "latido", "cristal", "telefono", "susurro", "campana",
       "viento", "clic", "risa_lejana", "corazon", "chirrido", "whoosh", "chapuzon", "monedas", "boing"]
LUCES = ["parpadeo", "apagon", "enciende", "destello", "linterna"]
PALABRAS = (80, 170)            # ≈ 35–60 s de voz a 2,7–3 palabras por segundo
_MARCAS = {}


def marcas(escenario):
    if escenario not in _MARCAS:
        _MARCAS[escenario] = set(escenarios.crear(escenario, "noche", 0).marcas)
    return _MARCAS[escenario]


def cargar(ruta):
    with open(ruta, encoding="utf-8") as f:
        return json.load(f)


def todas():
    return [cargar(r) for r in sorted(glob.glob(os.path.join(HISTORIAS, "RB-*.json")))]


def beats(h):
    return [b for e in h["escenas"] for b in e["beats"]]


def texto_total(h):
    return " ".join(b["texto"] for b in beats(h))


def validar(h, reparto):
    """Devuelve (errores, avisos). Con errores, la historia no se produce."""
    err, av = [], []
    hid = h.get("id", "?")
    if not re.fullmatch(r"RB-\d{4}", hid):
        err.append("id con formato RB-NNNN")
    for k in ("titulo", "genero", "personajes", "escenas", "portada", "seo", "editorial"):
        if k not in h:
            err.append("falta «%s»" % k)
    if err:
        return err, av
    if h["genero"] not in GENEROS:
        err.append("género desconocido: %s" % h["genero"])
    for p in h["personajes"]:
        if p not in reparto:
            err.append("personaje desconocido: %s" % p)
    if not 1 <= len(h["escenas"]) <= 4:
        err.append("entre 1 y 4 escenas")
    voces = set(h["personajes"]) | {NARRADOR}
    giros = 0
    for i, e in enumerate(h["escenas"]):
        if e.get("escenario") not in escenarios.ESCENARIOS:
            err.append("escena %d: escenario desconocido %s" % (i + 1, e.get("escenario")))
            continue
        if e.get("variante", "noche") not in escenarios.VARIANTES:
            err.append("escena %d: variante desconocida" % (i + 1))
        mk = marcas(e["escenario"])
        presentes = set()
        for pj, m in e.get("posiciones", {}).items():
            if pj not in h["personajes"]:
                err.append("escena %d: %s no está en «personajes»" % (i + 1, pj))
            if m not in mk:
                err.append("escena %d: marca «%s» no existe en %s (hay: %s)" % (i + 1, m, e["escenario"], ", ".join(sorted(mk))))
            presentes.add(pj)
        if not e.get("beats"):
            err.append("escena %d sin beats" % (i + 1))
        for j, b in enumerate(e.get("beats", [])):
            donde = "escena %d beat %d" % (i + 1, j + 1)
            if b.get("voz") not in voces:
                err.append("%s: voz «%s» no está en personajes" % (donde, b.get("voz")))
            t = b.get("texto", "")
            if not t.strip() or len(t) > 170:
                err.append("%s: texto vacío o de más de 170 caracteres" % donde)
            for ap in b.get("aparece", []):
                pj, _, m = ap.partition("@")
                if pj not in h["personajes"] or m not in mk:
                    err.append("%s: «aparece» %s no válido" % (donde, ap))
                presentes.add(pj)
            if b.get("mensaje"):
                if b.get("voz") == NARRADOR:
                    err.append("%s: un «mensaje» lo manda un personaje, no el narrador" % donde)
            elif b.get("voz") != NARRADOR and b.get("voz") not in presentes:
                err.append("%s: %s habla sin estar en la escena (posiciones o aparece)" % (donde, b.get("voz")))
            if b.get("camara") and b["camara"] not in mk:
                err.append("%s: cámara en la marca «%s», que no existe" % (donde, b["camara"]))
            for pj, sg in b.get("mira_camara", {}).items():
                if not b.get("camara") or pj not in presentes or not (isinstance(sg, (int, float)) and 0.5 <= sg <= 4):
                    err.append("%s: mira_camara %s no válido (hace falta «camara» y 0,5–4 s)" % (donde, pj))
            for pj, a in b.get("accion", {}).items():
                if a not in animacion.ACCIONES:
                    err.append("%s: acción desconocida %s" % (donde, a))
                if pj not in presentes:
                    err.append("%s: %s actúa sin estar en la escena" % (donde, pj))
            for pj, m in b.get("mover", {}).items():
                if m not in mk or pj not in presentes:
                    err.append("%s: mover %s→%s no válido" % (donde, pj, m))
            for pj, m in b.get("orienta", {}).items():
                if m not in mk or pj not in presentes:
                    err.append("%s: orienta %s→%s no válido" % (donde, pj, m))
                if pj in b.get("mover", {}):
                    err.append("%s: %s no puede moverse y orientarse a la vez" % (donde, pj))
            if "rotulo" in b and not (isinstance(b["rotulo"], str) and 0 < len(b["rotulo"]) <= 40):
                err.append("%s: «rotulo» de 1–40 caracteres" % donde)
            if "negro" in b and not (isinstance(b["negro"], (int, float)) and 0.1 <= b["negro"] <= 0.5):
                err.append("%s: «negro» entre 0,1 y 0,5 s (más largo lo rechaza el control de negros)" % donde)
            if "rotulo" in b and "roblox" in b["rotulo"].lower():
                err.append("%s: no uses «Roblox» en un rótulo" % donde)
            for pj in b.get("desaparece", []):
                presentes.discard(pj)
            if b.get("plano") and b["plano"] not in camara.TIPOS:
                err.append("%s: plano desconocido %s" % (donde, b["plano"]))
            if b.get("detalle") and b["detalle"] not in mk:
                err.append("%s: detalle «%s» no es una marca" % (donde, b["detalle"]))
            if b.get("sfx") and b["sfx"] not in SFX:
                err.append("%s: sonido desconocido %s" % (donde, b["sfx"]))
            if b.get("luz") and b["luz"] not in LUCES:
                err.append("%s: luz desconocida %s" % (donde, b["luz"]))
            for emo in [b.get("emocion")] + list(b.get("reaccion", {}).values()):
                if emo and emo not in EMOCIONES:
                    err.append("%s: emoción desconocida %s" % (donde, emo))
            giros += 1 if b.get("giro") else 0
    bs = beats(h)
    n = len(texto_total(h).split())
    if not PALABRAS[0] <= n <= PALABRAS[1]:
        err.append("%d palabras: hacen falta %d–%d para 35–60 s" % (n, *PALABRAS))
    if bs and len(bs[0]["texto"].split()) > 14:
        err.append("gancho de más de 14 palabras")
    elif bs and len(bs[0]["texto"].split()) > 10:
        av.append("gancho de más de 10 palabras: puede pasar de 3,6 s y bajar la nota")
    if giros != 1:
        err.append("tiene que haber exactamente un beat con \"giro\": true (hay %d)" % giros)
    if len(h.get("portada", "").split()) > 5:
        err.append("portada de más de 5 palabras")
    seo = h.get("seo", {})
    if not seo.get("descripcion"):
        err.append("falta seo.descripcion")
    tags = seo.get("hashtags", [])
    if not 3 <= len(tags) <= 8:
        av.append("pon 3–8 hashtags")
    if any("roblox" in t.lower() for t in tags + [h["titulo"], seo.get("descripcion", "")]):
        err.append("no uses «Roblox» en título, descripción ni hashtags: los vídeos no son de Roblox")
    ed = h.get("editorial", {})
    for k in ("gancho", "originalidad", "narrativa", "final"):
        if not isinstance(ed.get(k), (int, float)) or not 0 <= ed[k] <= 10:
            err.append("editorial.%s entre 0 y 10" % k)
    if len({e["escenario"] for e in h["escenas"]}) == 1 and len(bs) < 8:
        av.append("un solo escenario y pocos beats: puede verse repetitivo")
    return err, av


def _normal(t):
    t = unicodedata.normalize("NFKD", t.lower())
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.findall(r"[a-zñ0-9]+", t)


def huella(h):
    w = _normal(texto_total(h))
    return {" ".join(w[i:i + 3]) for i in range(max(0, len(w) - 2))}


def similitud(a, b):
    ha, hb = huella(a), huella(b)
    return len(ha & hb) / max(1, len(ha | hb))


def nota_editorial(h):
    ed = h["editorial"]
    return sum(ed[k] for k in ("gancho", "originalidad", "narrativa", "final")) / 4.0


def elegir(n, usadas, todas_h, reparto, max_sim=0.35):
    """STORY DIRECTOR: n historias válidas, no usadas, distintas entre sí (género, escenario, reparto)."""
    usadas_h = [h for h in todas_h if h["id"] in usadas]
    cand = []
    for h in todas_h:
        if h["id"] in usadas:
            continue
        err, _ = validar(h, reparto)
        if err:
            continue
        if any(similitud(h, u) > max_sim for u in usadas_h):
            continue
        cand.append(h)
    cand.sort(key=lambda h: (-nota_editorial(h), h["id"]))
    elegidas = []
    for relajar in (0, 1, 2):
        for h in cand:
            if len(elegidas) >= n or h in elegidas:
                continue
            if relajar < 2 and any(h["genero"] == e["genero"] for e in elegidas):
                continue
            if relajar < 1 and any(h["escenas"][0]["escenario"] == e["escenas"][0]["escenario"] for e in elegidas):
                continue
            if any(similitud(h, e) > max_sim for e in elegidas):
                continue
            elegidas.append(h)
    return elegidas

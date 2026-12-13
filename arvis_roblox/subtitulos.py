"""VIDEO EDITOR · subtítulos ASS (libass los quema en FFmpeg): trozos de 1–3 palabras sincronizados con la voz,
palabra actual resaltada, nombre del personaje que habla con su color y frase de portada arriba al empezar.
Zona segura de Shorts: nada debajo de y≈1450 ni pegado al borde derecho (botones de YouTube)."""
import re

from .config import H, NARRADOR, W
from .recursos import FUENTE_NOMBRE, FUENTE_SUBS_NOMBRE

CAB = """[Script Info]
ScriptType: v4.00+
PlayResX: %d
PlayResY: %d
WrapStyle: 2
ScaledBorderAndShadow: yes

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Sub,{fs},160,&H00FFFFFF,&H00FFFFFF,&H00000000,&H90000000,0,0,0,0,100,100,0,0,1,12,6,2,50,50,640,1
Style: Portada,{f},92,&H004DD8FF,&H00FFFFFF,&H00000000,&H96000000,0,0,0,0,100,100,1,0,1,8,4,8,70,70,250,1
Style: Mensaje,{f},50,&H00FFFFFF,&H00FFFFFF,&H50140F0C,&H00000000,0,0,0,0,100,100,1,0,3,22,0,8,110,110,190,1
Style: Rotulo,{f},112,&H002A2AFF,&H00FFFFFF,&H00000000,&HB4000000,0,0,0,0,100,100,2,0,1,10,6,2,70,70,420,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""".replace("{fs}", FUENTE_SUBS_NOMBRE).replace("{f}", FUENTE_NOMBRE) % (W, H)

AMARILLO = "&H004DD8FF&"


def _ts(t):
    t = max(0.0, t)
    h, r = divmod(t, 3600)
    m, s = divmod(r, 60)
    return "%d:%02d:%05.2f" % (h, m, s)


def _ass_color(hexrgb):
    h = hexrgb.lstrip("#")
    return "&H00%s%s%s&" % (h[4:6], h[2:4], h[0:2])


def _limpia(w):
    return w.replace("{", "(").replace("}", ")")


def trozos(palabras, max_pal=3, max_car=17):
    out, act = [], []
    for w in palabras:
        act.append(w)
        largo = sum(len(x["w"]) + 1 for x in act)
        if len(act) >= max_pal or largo >= max_car or re.search(r"[,.;:?!…]$", w["w"]):
            out.append(act)
            act = []
    if act:
        out.append(act)
    return out


CORTAS = {"a", "y", "o", "e", "u", "de", "la", "el", "en", "no", "se", "lo", "un", "mi", "tu", "me", "te", "le", "al",
          "es", "ya", "si", "su", "con", "las", "los", "del", "una", "por", "que", "qué", "ni", "les", "sus"}


def palabra_a_palabra(palabras):
    """Una palabra por subtítulo; las palabras cortas (artículos, preposiciones…) van con la siguiente."""
    out, act = [], []
    for w in palabras:
        act.append(w)
        limpia = re.sub(r"[^\wáéíóúñü]", "", w["w"].lower())
        if limpia in CORTAS and len(act) < 3 and not re.search(r"[,.;:?!…]$", w["w"]):
            continue
        out.append(act)
        act = []
    if act:
        out.append(act)
    return out


def lineas_rotulo(texto, max_car=13, mayusculas=True):
    """Parte el rótulo en líneas cortas (el estilo no hace saltos solo y a 112 px caben ~14 letras por línea)."""
    lineas, act = [], ""
    for w in _limpia(texto.upper() if mayusculas else texto).split():
        prueba = (act + " " + w).strip()
        if len(prueba) > max_car and act:
            lineas.append(act)
            act = w
        else:
            act = prueba
    return lineas + [act]


def generar(plan, ruta, portada=None):
    lineas = [CAB]
    eventos = []
    for f in plan.beats:
        b = f["beat"]
        _, palabras = plan.audios[f["i"]]
        if b.get("mensaje") and b["voz"] != NARRADOR:
            # mensaje privado de un personaje (en una caja, con su nombre y «desconectado»); la voz lo lee
            pj = plan.reparto[b["voz"]]
            cab = "{\\fs36\\c%s}MENSAJE PRIVADO DE %s{\\c&H00A0A0A0&} · DESCONECTADO" % (
                _ass_color(pj["color_texto"]), _limpia(pj["nombre"].upper()))
            cuerpo = "\\N".join(lineas_rotulo(b["texto"], max_car=26, mayusculas=False))
            eventos.append((f["t_voz"] - 0.15, f["t1"], "Mensaje", "{\\fad(120,80)}" + cab + "\\N{\\r}" + cuerpo))
            eventos.append((f["t_voz"], f["t1"], "_cubre", None))
            continue
        if b.get("rotulo"):
            # mensaje en pantalla: sustituye a los subtítulos de ese beat (aparece con un pequeño temblor)
            ini = f["t0"] + f.get("negro", 0.0)
            temblor = "".join("\\t(%d,%d,\\frz%s)" % (i * 70, i * 70 + 70, ("1.2" if i % 2 == 0 else "-1.2")) for i in range(6))
            eventos.append((ini, f["t1"], "Rotulo", "{\\fad(60,0)%s\\t(420,480,\\frz0)}%s" % (temblor, "\\N".join(lineas_rotulo(b["rotulo"])))))
            eventos.append((ini, f["t1"], "_cubre", None))
            continue
        base = f["t_voz"]
        nombre = ""
        if b["voz"] != NARRADOR:
            pj = plan.reparto[b["voz"]]
            nombre = "{\\fs56\\c%s\\bord7}%s\\N{\\r}" % (_ass_color(pj["color_texto"]), pj["nombre"].upper())
        tr = palabra_a_palabra(palabras)
        for ti, tz in enumerate(tr):
            t0 = base + tz[0]["t0"]
            if ti + 1 < len(tr):
                t1 = base + tr[ti + 1][0]["t0"]
            else:
                t1 = min(base + tz[-1]["t1"] + 0.3, f["t1"])
            txt = " ".join(_limpia(x["w"]) for x in tz)
            # aparece con un pequeño «salto» (como en las animaciones de juegos), en blanco con borde negro
            eventos.append((t0, t1, "Sub", "{\\fscx112\\fscy112\\t(0,90,\\fscx100\\fscy100)}" + nombre + txt))
            eventos.append((t0, t1, "_cubre", None))
    if portada:
        eventos.append((0.15, min(2.8, plan.beats[0]["t1"] + 0.4), "Portada", "{\\fad(120,200)}" + _limpia(portada.upper())))
    for t0, t1, estilo, txt in sorted(eventos, key=lambda e: e[0]):
        if txt is None or t1 - t0 < 0.02:
            continue
        lineas.append("Dialogue: 0,%s,%s,%s,,0,0,0,,%s\n" % (_ts(t0), _ts(t1), estilo, txt))
    with open(ruta, "w", encoding="utf-8") as f:
        f.writelines(lineas)
    return [(e[0], e[1]) for e in eventos if e[2] == "_cubre"]

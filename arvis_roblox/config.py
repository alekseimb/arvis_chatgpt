"""Constantes de ARVIS ROBLOX 4.0 (formato, rutas y ritmo)."""
import os

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATOS = os.path.join(RAIZ, "datos")
HISTORIAS = os.path.join(DATOS, "historias")
ESTADO = os.environ.get("ARVIS_ROBLOX_ESTADO", os.path.join(DATOS, "estado.json"))
CACHE = os.path.expanduser(os.environ.get("ARVIS_ROBLOX_CACHE", "~/.cache/arvis_roblox"))

W, H = 1080, 1920                 # salida final (Shorts 9:16)
RW, RH = 720, 1280                # resolución de render (se escala a 1080×1920 con lanczos en FFmpeg)
FPS = 30
SR = 48000
MSAA = 4

DURACION = (35.0, 60.0)           # orden de Aleksei del 13/12/2026
POR_DIA = 3
FRANJAS = ["12:00", "17:00", "21:00"]
ZONA = "Europe/Madrid"
UMBRAL = 85                       # nota mínima para entregar un vídeo
LUFS = -14.0

NARRADOR = "narrador"
CREDITOS = ("Historia, personajes, escenarios, animación, música y efectos: originales, creados por ARVIS. "
            "Voces: Kokoro-82M (Apache-2.0).")

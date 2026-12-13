"""Constantes de ARVIS ROBLOX 4.0 (formato, rutas y ritmo)."""
import os

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATOS = os.path.join(RAIZ, "datos")
HISTORIAS = os.path.join(DATOS, "historias")
ESTADO = os.environ.get("ARVIS_ROBLOX_ESTADO", os.path.join(DATOS, "estado.json"))
CACHE = os.path.expanduser(os.environ.get("ARVIS_ROBLOX_CACHE", "~/.cache/arvis_roblox"))

W, H = 1080, 1920                 # salida final (Shorts 9:16)
RW, RH = 1080, 1920               # render nativo a 1080×1920 (sin escalado: nitidez real, sin IA que invente detalles)
FPS = 60                          # el motor anima en tiempo continuo: 60 fps reales, no interpolados
if os.environ.get("ARVIS_ROBLOX_RAPIDO"):   # solo para pruebas rápidas y hojas de planos
    RW, RH, FPS = 540, 960, 30
SR = 48000
MSAA = 4

DURACION = (35.0, 60.0)           # orden de Aleksei del 13/12/2026
POR_DIA = 3
FRANJAS = ["12:00", "17:00", "21:00"]
ZONA = "Europe/Madrid"
UMBRAL = 85                       # nota mínima para entregar un vídeo
LUFS = -14.0
# exportación para subir a YouTube (recomendación de YouTube para 1080p60 SDR: ≈12 Mbps, BT.709)
CRF = 12
PRESET = "slow"
BITRATE_MIN_MBPS = 6.0              # solo avisa si además la imagen medida pierde calidad (SSIM < 0,99)

NARRADOR = "narrador"
CREDITOS = ("Historia, personajes, escenarios, animación, música y efectos: originales, creados por ARVIS. "
            "Voces: Kokoro-82M (Apache-2.0).")

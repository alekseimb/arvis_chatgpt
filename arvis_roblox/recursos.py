"""Recursos libres descargados de GitHub (accesible desde GitHub Actions y desde el Mac), con sha256.

- Kokoro-82M v1.0 (pesos Apache-2.0) en formato ONNX de kokoro-onnx (MIT): ~354 MB.
- Tipografía Lilita One (SIL Open Font License 1.1) de google/fonts para portadas, rótulos y mensajes.
- Tipografía Poppins Black (SIL Open Font License 1.1) de google/fonts para los subtítulos palabra a palabra.
"""
import hashlib
import os
import subprocess

from .config import CACHE

KOKORO_URL = "https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0/"
KOKORO = {
    "kokoro-v1.0.onnx": "7d5df8ecf7d4b1878015a32686053fd0eebe2bc377234608764cc0ef3636a6c5",
    "voices-v1.0.bin": "bca610b8308e8d99f32e6fe4197e7ec01679264efed0cac9140fe9c29f1fbf7d",
}
FUENTE_URL = "https://raw.githubusercontent.com/google/fonts/main/ofl/lilitaone/LilitaOne-Regular.ttf"
FUENTE_NOMBRE = "Lilita One"
FUENTE_SUBS_URL = "https://raw.githubusercontent.com/google/fonts/main/ofl/poppins/Poppins-Black.ttf"
FUENTE_SUBS_SHA = "d82aaaf98a9283f9a8edd24e51173337d8eaf09e25cd3d98831f8ec8461748a1"
FUENTE_SUBS_NOMBRE = "Poppins Black"


def _bajar(url, dest, intentos=3):
    if os.path.exists(dest) and os.path.getsize(dest) > 1000:
        return dest
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    err = None
    for _ in range(intentos):
        r = subprocess.run(["curl", "-sSL", "--fail", "-m", "900", "-o", dest + ".part", url], capture_output=True, text=True)
        if r.returncode == 0 and os.path.getsize(dest + ".part") > 1000:
            os.replace(dest + ".part", dest)
            return dest
        err = r.stderr
    raise RuntimeError("No se pudo descargar %s: %s" % (url, err))


def _sha256(ruta):
    h = hashlib.sha256()
    with open(ruta, "rb") as f:
        for b in iter(lambda: f.read(1 << 20), b""):
            h.update(b)
    return h.hexdigest()


def modelo_kokoro():
    d = os.path.join(CACHE, "kokoro")
    rutas = []
    for nombre, sha in KOKORO.items():
        ruta, ok = os.path.join(d, nombre), os.path.join(d, nombre + ".ok")
        if not os.path.exists(ok):
            _bajar(KOKORO_URL + nombre, ruta)
            if _sha256(ruta) != sha:
                os.remove(ruta)
                raise RuntimeError("Descarga de %s incompleta o distinta (sha256)" % nombre)
            open(ok, "w").close()
        rutas.append(ruta)
    return tuple(rutas)


def carpeta_fuentes():
    d = os.path.join(CACHE, "fonts")
    _bajar(FUENTE_URL, os.path.join(d, "LilitaOne-Regular.ttf"))
    ruta = _bajar(FUENTE_SUBS_URL, os.path.join(d, "Poppins-Black.ttf"))
    if _sha256(ruta) != FUENTE_SUBS_SHA:
        os.remove(ruta)
        raise RuntimeError("Descarga de Poppins-Black.ttf incompleta o distinta (sha256)")
    return d


def fuente():
    return os.path.join(carpeta_fuentes(), "LilitaOne-Regular.ttf")


def preparar():
    modelo_kokoro()
    carpeta_fuentes()
    return CACHE


if __name__ == "__main__":
    print(preparar())

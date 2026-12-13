"""Pruebas rápidas del motor (sin montar vídeos completos)."""
import copy
import datetime as dt
import math

import numpy as np
import pytest

from arvis_roblox import (animacion, camara, director, escenarios, historias, personajes, produccion, render,
                          subtitulos, texturas)


@pytest.fixture(scope="module")
def rep():
    return personajes.reparto()


@pytest.fixture(scope="module")
def banco():
    return historias.todas()


def test_reparto_valido(rep):
    for pid, pj in rep.items():
        assert personajes.validar(pid, pj) == []


def test_banco_valido(banco, rep):
    assert len(banco) >= 15
    for h in banco:
        err, _ = historias.validar(h, rep)
        assert err == [], (h["id"], err)


def test_banco_sin_parecidos(banco):
    for i, a in enumerate(banco):
        for b in banco[i + 1:]:
            assert historias.similitud(a, b) < 0.25, (a["id"], b["id"])


def test_validador_rechaza(banco, rep):
    h = copy.deepcopy(banco[0])
    h["escenas"][0]["beats"][0]["texto"] = "palabra " * 20
    h["escenas"][0]["posiciones"]["leo"] = "marca_inventada"
    h["titulo"] = "Historia de Roblox"
    err, _ = historias.validar(h, rep)
    assert any("gancho" in e for e in err)
    assert any("marca" in e for e in err)
    assert any("Roblox" in e for e in err)


def test_eleccion_variada(banco, rep):
    elegidas = historias.elegir(3, set(), banco, rep)
    assert len(elegidas) == 3
    assert len({h["genero"] for h in elegidas}) == 3


def test_escenarios_todas_las_variantes():
    for n in escenarios.ESCENARIOS:
        for v in escenarios.VARIANTES:
            e = escenarios.crear(n, v, 3)
            cast, techo = e.piezas()
            assert len(cast) > 5 and len(e.marcas) >= 4
            x0, x1, z0, z1, _ = e.lim
            for m, (x, z, _) in e.marcas.items():
                assert x0 - 0.5 <= x <= x1 + 0.5 and z0 - 0.5 <= z <= z1 + 0.5, (n, m)


def test_camara_dentro_de_limites():
    e = escenarios.crear("pasillo", "noche", 1)
    obst = camara.obstaculos(e.piezas()[0])
    foco = {"cabeza": np.array([-0.5, 2.0, -0.7]), "frente": np.array([0, 0, 1.0])}
    for tipo in camara.TIPOS:
        aj = camara.ajustar(tipo, foco, [np.array([0.55, 2.0, 0.6])], e.lim, obst, [(0.55, 0.6)], 7,
                            punto=(1.0, 1.1, -3.4), planos_set=e.planos)
        for u in (0.0, 0.5, 1.0):
            c = camara.plano(tipo, u, 3.0, foco, [np.array([0.55, 2.0, 0.6])], e.lim, 7, 0.0, (1.0, 1.1, -3.4), e.planos, aj)
            x0, x1, z0, z1, techo = e.lim
            assert x0 - 1e-6 <= c["eye"][0] <= x1 + 1e-6 and z0 - 1e-6 <= c["eye"][2] <= z1 + 1e-6, tipo


def test_poses_finitas():
    for a in animacion.ACCIONES:
        for t in (0.0, 0.4, 1.3, 5.0):
            p = animacion.pose(a, t)
            assert all(math.isfinite(v) for v in (p["bob"], p["inclina"], p["cae"]))


def test_personajes_piezas(rep):
    for pid, pj in rep.items():
        filas = personajes.piezas(pj, {"pos": (0, 0), "yaw": 0.3, "pose": animacion.pose("habla", 0.5), "expresion": "feliz"})
        assert len(filas) >= 10
        assert all(np.isfinite(f).all() for f in filas)


def test_trozos_subtitulos():
    pal = [{"w": w, "t0": i * 0.3, "t1": i * 0.3 + 0.25} for i, w in enumerate("Hola, ¿quién eres tú de verdad?".split())]
    tr = subtitulos.trozos(pal)
    assert sum(len(t) for t in tr) == len(pal)
    assert all(len(t) <= 3 for t in tr)


def test_fecha_objetivo():
    from zoneinfo import ZoneInfo
    z = ZoneInfo("Europe/Madrid")
    assert produccion.fecha_objetivo(dt.datetime(2026, 12, 13, 20, 11, tzinfo=z)) == "2026-12-14"
    assert produccion.fecha_objetivo(dt.datetime(2026, 12, 14, 9, 30, tzinfo=z)) == "2026-12-14"


def test_texturas_y_caras():
    capas, tiles = texturas.construir()
    assert capas.shape[0] == len(tiles) == len(texturas.MATERIALES) + len(texturas.EXPRESIONES) * len(texturas.ESTILOS_CARA)
    i = texturas.capa("cara:redondos:miedo")
    assert capas[i, :, :, 3].max() == 255 and capas[i, :, :, 3].min() == 0


def test_render_fotograma():
    r = render.Renderizador(90, 160, 1, 256)
    e = escenarios.crear("dormitorio", "noche", 0)
    cast, techo = e.piezas()
    amb = dict(e.amb, luces=e.luces)
    b = r.dibujar(np.concatenate([cast, techo]), {"eye": (2, 1.8, 2.5), "target": (0, 1, 0), "fov": 55}, amb, e.post,
                  n_sombra=len(cast))
    img = np.frombuffer(b, np.uint8)
    assert img.size == 90 * 160 * 3 and img.std() > 3


# ---------------------------------------------------------------- calidad visual (v1.2)
def test_salida_nativa_1080p60():
    from arvis_roblox import config
    if not __import__("os").environ.get("ARVIS_ROBLOX_RAPIDO"):
        assert (config.RW, config.RH, config.FPS) == (1080, 1920, 60) == (config.W, config.H, 60)
    assert texturas.T >= 512


def test_comando_ffmpeg_bt709():
    from arvis_roblox import editor
    cmd = " ".join(editor.comando_ffmpeg("s.ass", "a.wav", "o.mp4", "/tmp/r", [60, 120], "/f"))
    for k in ("out_color_matrix=bt709", "-colorspace bt709", "-color_primaries bt709", "-color_trc bt709",
              "-color_range tv", "-preset slow", "-bf 2", "eq(n\\,60)+eq(n\\,120)"):
        assert k in cmd, k
    assert "scale=1080" not in cmd           # sin reescalado: el render ya es nativo


def test_metricas_imagen():
    from arvis_roblox import calidad
    rng = np.random.default_rng(1)
    a = rng.integers(0, 255, (64, 64)).astype(np.float32)
    assert calidad.ssim(a, a) == pytest.approx(1.0)
    assert calidad.ssim(a, np.clip(a + rng.normal(0, 60, a.shape), 0, 255)) < 0.9
    assert calidad.psnr(a, a) == 99.0
    suave = np.tile(np.linspace(0, 255, 64, dtype=np.float32), (64, 1))
    bloque = np.repeat(np.repeat(rng.integers(0, 255, (8, 8)), 8, 0), 8, 1).astype(np.float32)
    assert calidad.bloques(bloque) > 5 * calidad.bloques(suave + rng.normal(0, 1, suave.shape))
    assert calidad.nitidez(a) > calidad.nitidez(suave)


def test_proyeccion_encuadre():
    cam = {"eye": (0, 1.6, 4), "target": (0, 1.6, 0), "fov": 50}
    x, y, z = render.proyectar(cam, (0, 1.6, 0))
    assert abs(x) < 1e-6 and abs(y) < 1e-6 and z > 0
    assert render.proyectar(cam, (0, 1.6, 8))[2] < 0        # detrás de la cámara
    assert abs(render.proyectar(cam, (5, 1.6, 0))[0]) > 1   # fuera del encuadre


# ---------------------------------------------------------------- rótulo, corte a negro y orientación (RB-0022)
def test_campos_rotulo_negro_orienta(banco, rep):
    h = next(x for x in banco if x["id"] == "RB-0022")
    assert historias.validar(h, rep)[0] == []
    mala = copy.deepcopy(h)
    b = mala["escenas"][1]["beats"][4]
    b["negro"] = 0.9
    b["rotulo"] = "x" * 41
    b["orienta"] = {"leo": "no_existe"}
    err = " ".join(historias.validar(mala, rep)[0])
    assert "negro" in err and "rotulo" in err and "orienta" in err


def test_corte_a_negro_y_rotulo(banco, rep, tmp_path):
    h = next(x for x in banco if x["id"] == "RB-0022")
    p = director.preparar(h, rep)
    f = next(f for f in p.beats if f["beat"].get("giro"))
    assert f["negro"] == 0.5 and p.giro == pytest.approx(f["t0"] + 0.5)
    assert director.post_en(p, f["t0"] + 0.2)["fade"] == 1.0
    assert director.post_en(p, f["t0"] + 0.7)["fade"] == 0.0
    ass = tmp_path / "s.ass"
    subtitulos.generar(p, str(ass))
    txt = ass.read_text(encoding="utf-8")
    assert "Rotulo" in txt and "NO MIRES\\NDETRÁS DE TI" in txt
    assert all(len(x) <= 13 for x in subtitulos.lineas_rotulo("No mires detrás de ti"))
    # en el giro, Leo mira hacia la calle (de espaldas a la sombra que aparece detrás)
    k = p.beats.index(f)
    sx, sz = p.pistas[k]["sombra"]["pos0"]
    lx, lz = p.pistas[k]["leo"]["pos0"]
    fr = personajes.frente(p.pistas[k]["leo"]["yaw1"])
    assert fr[0] * (sx - lx) + fr[2] * (sz - lz) < 0


def test_reencuadre_mantiene_la_cabeza_en_cuadro():
    H = np.array([0.0, 1.7, 0.0])
    eye = np.array([0.0, 1.8, 3.0])
    lejos = np.array([3.0, 1.2, 0.0])                    # mirando muy a un lado: la cabeza queda fuera
    x, _ = camara.en_pantalla(eye, lejos, H, 52)
    assert abs(x) > 1
    t = camara._reencuadrar(eye, lejos, H, 52)
    x, y = camara.en_pantalla(eye, t, H, 52)
    assert abs(x) <= 0.78 and abs(y) <= 0.78


# ---------------------------------------------------------------- mensajes privados y cámara fija (RB-0023)
def test_mensaje_y_camara_fija(banco, rep, tmp_path):
    h = next(x for x in banco if x["id"] == "RB-0023")
    assert historias.validar(h, rep)[0] == []
    p = director.preparar(h, rep)
    ass = tmp_path / "s.ass"
    subtitulos.generar(p, str(ass))
    txt = ass.read_text(encoding="utf-8")
    assert "MENSAJE PRIVADO DE DANI" in txt and "DESCONECTADO" in txt
    f = p.beats[-1]
    assert f["beat"].get("camara") == "fondo"
    pl = next(x for x in p.planos if x["beat"] == len(p.beats) - 1)
    assert pl["tipo"] == "fija"
    # al final del beat, Alex mira hacia la cámara fija (se ha girado)
    est = dict(director.personajes_en(p, f["t1"] - 0.05))
    cam = director.camara_en(p, f["t1"] - 0.05, list(est.items()))
    fr = personajes.frente(est["alex"]["yaw"])
    hacia = np.array(cam["eye"]) - personajes.punto_cabeza(rep["alex"], est["alex"])
    assert fr[0] * hacia[0] + fr[2] * hacia[2] > 0
    mala = copy.deepcopy(h)
    mala["escenas"][3]["beats"][-1]["camara"] = "no_existe"
    mala["escenas"][1]["beats"][1]["voz"] = "narrador"
    err = " ".join(historias.validar(mala, rep)[0])
    assert "cámara" in err and "mensaje" in err


# ---------------------------------------------------------------- estilo v1.3 y humor (RB-0024)
def test_estilo_y_escenarios_nuevos(banco, rep):
    from arvis_roblox import audio
    for n in ("mansion", "jardin"):
        e = escenarios.crear(n, "noche", 1)
        cast, extra = e.piezas()
        assert len(cast) > 40 and cast.shape[1] == render.INST
    e = escenarios.crear("calle", "dia", 1)
    _, extra = e.piezas()
    assert any(f[20] == 5 for f in extra)                    # cúpula del cielo en exteriores
    filas = personajes.piezas(rep["kevin"], {"pos": (0, 0), "yaw": 0, "pose": animacion.pose("frota", 0.3)})
    assert any(f[20] == 4 and f[21] > 0 for f in filas)     # cabeza redondeada con cara pintada
    h = next(x for x in banco if x["id"] == "RB-0024")
    assert historias.validar(h, rep)[0] == []
    m = audio.musica("humor", 6.0, 3, 4.0)
    assert np.isfinite(m).all() and np.abs(m).max() > 0.05
    for s in ("chapuzon", "monedas", "boing"):
        assert np.abs(audio.sfx(s, np.random.default_rng(1))).max() > 0.05

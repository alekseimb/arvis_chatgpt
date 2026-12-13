"""Orquestador de ARVIS ROBLOX 4.0 (lo que ejecuta la tarea diaria).

  python -m arvis_roblox.produccion validar                 valida el banco de historias
  python -m arvis_roblox.produccion estado                  historias disponibles y días de reserva
  python -m arvis_roblox.produccion historia RB-0001        produce un vídeo suelto (--previa: solo hoja de planos)
  python -m arvis_roblox.produccion dia [--fecha AAAA-MM-DD] [--n 3] [--salida entregas/AAAA-MM-DD]
  python -m arvis_roblox.produccion fecha-objetivo          fecha que toca preparar (hoy o mañana, hora de Madrid)
  python -m arvis_roblox.produccion rehacer --fecha AAAA-MM-DD   vuelve a montar las historias de esa entrega con el motor actual

El día: STORY DIRECTOR elige → director/editor montan → QUALITY AUDITOR decide → YOUTUBE MANAGER empaqueta.
Una historia que no pasa la calidad no se entrega: se apunta en el estado y entra la siguiente (máx. n + 3 intentos).
"""
import argparse
import datetime as dt
import json
import os
import sys
import traceback

from . import calidad, director, editor, entrega, historias, personajes
from .config import ESTADO, POR_DIA, RAIZ, ZONA


def cargar_estado():
    if os.path.exists(ESTADO):
        with open(ESTADO, encoding="utf-8") as f:
            return json.load(f)
    return {"version": 1, "usadas": {}, "descartadas": {}, "entregas": {}, "errores": []}


def guardar_estado(est):
    os.makedirs(os.path.dirname(ESTADO), exist_ok=True)
    with open(ESTADO + ".tmp", "w", encoding="utf-8") as f:
        json.dump(est, f, ensure_ascii=False, indent=1, sort_keys=True)
    os.replace(ESTADO + ".tmp", ESTADO)


def ahora_madrid():
    from zoneinfo import ZoneInfo
    return dt.datetime.now(ZoneInfo(ZONA))


def fecha_objetivo(ahora=None):
    """Desde las 14:00 se prepara el día siguiente; antes, el mismo día (por si GitHub lanza la tarea con retraso)."""
    ahora = ahora or ahora_madrid()
    d = ahora.date() + dt.timedelta(days=1 if ahora.hour >= 14 else 0)
    return d.isoformat()


def cmd_validar(_):
    rep = personajes.reparto()
    errores = 0
    for pid, pj in rep.items():
        for e in personajes.validar(pid, pj):
            print("PERSONAJE", e)
            errores += 1
    for h in historias.todas():
        err, av = historias.validar(h, rep)
        estado = "OK" if not err else "ERROR"
        print("%s %s · %d palabras · %s" % (h.get("id"), estado, len(historias.texto_total(h).split()), h.get("titulo")))
        for e in err:
            print("   ✗", e)
        for a in av:
            print("   ·", a)
        errores += len(err)
    return 1 if errores else 0


def cmd_estado(_):
    est = cargar_estado()
    rep = personajes.reparto()
    validas = [h for h in historias.todas() if not historias.validar(h, rep)[0]]
    libres = [h for h in validas if h["id"] not in est["usadas"] and h["id"] not in est["descartadas"]]
    print(json.dumps({"historias_validas": len(validas), "sin_usar": len(libres), "dias_de_reserva": len(libres) // POR_DIA,
                      "ultima_entrega": max(est["entregas"]) if est["entregas"] else None}, ensure_ascii=False))
    return 0


def cmd_historia(a):
    h = historias.cargar(os.path.join(RAIZ, "datos", "historias", a.id + ".json"))
    salida = a.salida or os.path.join("out", a.id)
    if a.previa:
        p = director.preparar(h)
        print(editor.hoja_planos(p, os.path.join(salida + "_planos.jpg")))
        return 0
    inf = editor.producir(h, salida)
    dic = calidad.evaluar(h, inf, salida, historias.todas(), reparto=personajes.reparto())
    with open(os.path.join(salida, "calidad.json"), "w", encoding="utf-8") as f:
        json.dump(dic, f, ensure_ascii=False, indent=1)
    print(json.dumps({"id": h["id"], "nota": dic["nota"], "decision": dic["decision"], "desglose": dic["desglose"],
                      "avisos": dic["avisos"], "duracion": inf["duracion"], "tiempos_s": inf["tiempos_s"]}, ensure_ascii=False))
    return 0 if dic["aprobado"] else 2


def cmd_dia(a):
    fecha = a.fecha or fecha_objetivo()
    salida = a.salida or os.path.join(RAIZ, "entregas", fecha)
    trabajo = os.path.join(RAIZ, "out", fecha)
    est = cargar_estado()
    rep = personajes.reparto()
    todas = historias.todas()
    excluir = set(est["usadas"]) | set(est["descartadas"])
    candidatas = historias.elegir(a.n + 3, excluir, todas, rep)
    shas = [u.get("sha256") for u in est["usadas"].values()]
    resultados = []
    for h in candidatas:
        if len(resultados) >= a.n:
            break
        carpeta = os.path.join(trabajo, h["id"])
        try:
            inf = editor.producir(h, carpeta)
            dic = calidad.evaluar(h, inf, carpeta, todas, shas, rep)
            with open(os.path.join(carpeta, "calidad.json"), "w", encoding="utf-8") as f:
                json.dump(dic, f, ensure_ascii=False, indent=1)
        except Exception as e:   # un fallo de una historia no para el día
            est["errores"].append({"fecha": fecha, "id": h["id"], "error": repr(e)[:300]})
            traceback.print_exc()
            continue
        print("%s · %.1f · %s · %s" % (h["id"], dic["nota"], dic["decision"], inf["tiempos_s"]), flush=True)
        if dic["aprobado"]:
            resultados.append((h, inf, dic, carpeta))
        else:
            est["descartadas"][h["id"]] = {"fecha": fecha, "nota": dic["nota"], "motivo": dic["decision"], "avisos": dic["avisos"]}
    if resultados:
        entrega.paquete(fecha, resultados, salida)
        for h, inf, dic, _ in resultados:
            est["usadas"][h["id"]] = {"fecha": fecha, "nota": dic["nota"], "sha256": dic["sha256"]}
        est["entregas"][fecha] = [h["id"] for h, *_ in resultados]
    est["errores"] = est["errores"][-50:]
    guardar_estado(est)
    libres = [h for h in todas if h["id"] not in est["usadas"] and h["id"] not in est["descartadas"]
              and not historias.validar(h, rep)[0]]
    resumen = {"fecha": fecha, "entregados": len(resultados), "pedidos": a.n, "salida": salida,
               "reserva_historias": len(libres), "dias_de_reserva": len(libres) // POR_DIA}
    print(json.dumps(resumen, ensure_ascii=False))
    with open(os.path.join(RAIZ, "out", "resumen.json"), "w", encoding="utf-8") as f:
        json.dump(resumen, f, ensure_ascii=False)
    return 0 if len(resultados) >= a.n else (2 if resultados else 1)


def cmd_rehacer(a):
    """Vuelve a montar las mismas historias de una entrega (p. ej. tras mejorar el motor) y rehace el paquete."""
    est = cargar_estado()
    ids = est["entregas"].get(a.fecha)
    if not ids:
        print("No hay entrega registrada para %s" % a.fecha)
        return 1
    salida = a.salida or os.path.join(RAIZ, "entregas", a.fecha)
    trabajo = os.path.join(RAIZ, "out", a.fecha + "-rehecha")
    rep = personajes.reparto()
    todas = historias.todas()
    previos = [u.get("sha256") for k, u in est["usadas"].items() if k not in ids]
    resultados = []
    for hid in ids:
        h = next(x for x in todas if x["id"] == hid)
        carpeta = os.path.join(trabajo, hid)
        inf = editor.producir(h, carpeta)
        dic = calidad.evaluar(h, inf, carpeta, todas, previos, rep)
        print("%s · %.1f · %s" % (hid, dic["nota"], dic["decision"]), flush=True)
        if not dic["aprobado"]:
            print("No se rehace la entrega: %s no pasa la calidad con el motor actual" % hid)
            return 2
        resultados.append((h, inf, dic, carpeta))
    entrega.paquete(a.fecha, resultados, salida)
    for h, inf, dic, _ in resultados:
        est["usadas"][h["id"]] = {"fecha": a.fecha, "nota": dic["nota"], "sha256": dic["sha256"], "rehecha": True}
    guardar_estado(est)
    resumen = {"fecha": a.fecha, "rehechos": len(resultados), "salida": salida}
    print(json.dumps(resumen, ensure_ascii=False))
    with open(os.path.join(RAIZ, "out", "resumen.json"), "w", encoding="utf-8") as f:
        json.dump(resumen, f, ensure_ascii=False)
    return 0


def main(argv=None):
    ap = argparse.ArgumentParser(prog="arvis_roblox.produccion")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("validar")
    sub.add_parser("estado")
    sub.add_parser("fecha-objetivo")
    p = sub.add_parser("historia")
    p.add_argument("id")
    p.add_argument("--salida")
    p.add_argument("--previa", action="store_true")
    p = sub.add_parser("dia")
    p.add_argument("--fecha")
    p.add_argument("--n", type=int, default=POR_DIA)
    p.add_argument("--salida")
    p = sub.add_parser("rehacer")
    p.add_argument("--fecha", required=True)
    p.add_argument("--salida")
    a = ap.parse_args(argv)
    os.makedirs(os.path.join(RAIZ, "out"), exist_ok=True)
    if a.cmd == "fecha-objetivo":
        print(fecha_objetivo())
        return 0
    return {"validar": cmd_validar, "estado": cmd_estado, "historia": cmd_historia, "dia": cmd_dia,
            "rehacer": cmd_rehacer}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())

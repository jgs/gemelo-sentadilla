"""Mantiene sincronizadas las tablas de los documentos que se derivan de otras fuentes.

Uso (desde la raíz del repositorio): python scripts/memoria/sincronizar_docs.py

- 02_Requisitos.md: columna «Estado» de cada ficha (anexo 10.1 de la guía), a partir del estado de la matriz
  de verificación de 09_Verificacion.md.
- 09_Verificacion.md: columnas «Método» y «Lugar» de la matriz, a partir de la ficha de cada requisito en 02_Requisitos.md.
- 03_Diseno.md: matriz requisitos → componentes (apartado 7), a partir de 02_Requisitos.md.
- 05_Interfaces.md: catálogo de tags con los campos de la ficha del anexo 10.2, a partir de config/tags.json.

Es idempotente: se puede ejecutar tantas veces como se quiera. Las tablas generadas van entre marcas
<!-- generado:… --> y no se editan a mano.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
DOCS = RAIZ / "docs"

COMPONENTES = {
    "DS-PUB": "Conjunto de datos público", "HW-PC": "Servidor del gemelo", "HW-CAM": "Cámara IP (fase 2)",
    "SW-EDGE": "Conector edge", "SW-SIM": "Simulador del activo", "SW-CAL": "Calibración y validación",
    "SW-BUS": "Bus MQTT", "SW-ING": "Ingesta", "SW-LAGO": "Lago de datos", "SW-DB": "Historian TimescaleDB",
    "SW-MOD": "Servicio de modelos", "SW-UI": "Panel y Grafana", "SW-OPS": "Orquestación y procedimientos",
}
LUGAR = {"Dev": "Desarrollo", "Val": "Validación", "Lab": "Laboratorio", "Op": "Operación"}
# Estados del anexo 10.1: Propuesto, Aprobado, Verificado o Retirado. Un requisito parcial o de fase 2 sigue
# aprobado hasta que se verifique del todo.
ESTADO_FICHA = {"Cumple": "Verificado", "Parcial": "Aprobado", "Fase 2": "Aprobado",
                "Pendiente": "Aprobado", "No cumple": "Aprobado", "No implementado": "Propuesto"}


def celdas(linea: str) -> list[str]:
    return [c.strip() for c in linea.strip().strip("|").split("|")]


def fila(c: list[str]) -> str:
    return "| " + " | ".join(c) + " |"


def leer_matriz() -> dict[str, dict[str, str]]:
    """Estado y método de cada requisito en la matriz de 09_Verificacion.md."""
    res = {}
    for l in (DOCS / "09_Verificacion.md").read_text(encoding="utf-8").splitlines():
        if l.startswith("| REQ-"):
            c = celdas(l)
            res[c[0]] = {"estado": c[-1]}
    return res


def leer_requisitos() -> dict[str, list[str]]:
    res = {}
    for l in (DOCS / "02_Requisitos.md").read_text(encoding="utf-8").splitlines():
        if l.startswith("| REQ-"):
            c = celdas(l)
            res[c[0]] = c
    return res


def sincronizar_02(matriz: dict[str, dict[str, str]]) -> None:
    p = DOCS / "02_Requisitos.md"
    salida = []
    for l in p.read_text(encoding="utf-8").splitlines():
        if l.startswith("| ID | Requisito |"):
            c = celdas(l)
            if c[-1] != "Estado":
                c.append("Estado")
            l = fila(c)
        elif l.startswith("| --- |") and salida and salida[-1].startswith("| ID | Requisito |"):
            l = fila(["---"] * len(celdas(salida[-1])))
        elif l.startswith("| REQ-"):
            c = celdas(l)
            base = c[:7]
            if "Retirado:" in base[1]:
                estado = "Retirado"
            else:
                m = matriz.get(base[0], {}).get("estado", "Pendiente")
                m = re.sub(r"\*", "", m)
                estado = next((v for k, v in ESTADO_FICHA.items() if m.startswith(k)), "Aprobado")
            l = fila(base + [estado])
        salida.append(l)
    texto = "\n".join(salida) + "\n"
    texto = texto.replace(
        "un requisito por fila; valores pendientes marcados como `TBD`.",
        "un requisito por fila; valores pendientes marcados como `TBD`. Cada fila es una ficha con los campos del "
        "anexo 10.1 de la guía (identificador, enunciado, prioridad, origen, método y lugar de verificación, "
        "componente y estado: Propuesto, Aprobado, Verificado o Retirado, tomado de la matriz de verificación).",
        1) if "anexo 10.1 de la guía" not in texto else texto
    p.write_text(texto, encoding="utf-8")


def sincronizar_09(reqs: dict[str, list[str]]) -> None:
    p = DOCS / "09_Verificacion.md"
    salida = []
    for l in p.read_text(encoding="utf-8").splitlines():
        if l.startswith("| Requisito | Método |"):
            c = celdas(l)
            if "Lugar" not in c:
                c.insert(2, "Lugar")
            l = fila(c)
        elif l.startswith("| --- |") and salida and salida[-1].startswith("| Requisito | Método |"):
            l = fila(["---"] * len(celdas(salida[-1])))
        elif l.startswith("| REQ-"):
            c = celdas(l)
            lugar = LUGAR.get(reqs.get(c[0], ["", "", "", "", "", "—"])[5], "—") if c[0] in reqs else "—"
            if len(c) == 4:
                c.insert(2, lugar)
            else:
                c[2] = lugar
            if c[0] in reqs and reqs[c[0]][4] not in ("—", ""):
                c[1] = reqs[c[0]][4]
            l = fila(c)
        salida.append(l)
    p.write_text("\n".join(salida) + "\n", encoding="utf-8")


def reemplazar_bloque(texto: str, nombre: str, contenido: str, ancla: str | None = None) -> str:
    ini, fin = f"<!-- generado:{nombre} -->", f"<!-- /generado:{nombre} -->"
    bloque = f"{ini}\n{contenido.strip()}\n{fin}"
    if ini in texto:
        return re.sub(re.escape(ini) + r".*?" + re.escape(fin), lambda _: bloque, texto, flags=re.S)
    if ancla and ancla in texto:
        return texto.replace(ancla, bloque + "\n\n" + ancla, 1)
    return texto.rstrip() + "\n\n" + bloque + "\n"


def sincronizar_03(reqs: dict[str, list[str]]) -> None:
    p = DOCS / "03_Diseno.md"
    por = {k: [] for k in COMPONENTES}
    vigentes = 0
    for rid, c in sorted(reqs.items()):
        if "Retirado:" in c[1]:
            continue
        vigentes += 1
        for k in COMPONENTES:
            if k in c[6]:
                por[k].append(rid + (" (F2)" if c[1].startswith("Fase 2.") else ""))
    t = ["| Componente | Elemento | Requisitos asignados | N.º |", "| --- | --- | --- | --- |"]
    for k, nombre in COMPONENTES.items():
        r = por[k]
        txt = ", ".join(r) if r else "— (fuente de datos: el adaptador comprueba su SHA-256 antes de usarla)"
        t.append(f"| {k} | {nombre} | {txt} | {len(r)} |")
    texto = p.read_text(encoding="utf-8")
    texto = re.sub(r"Cada uno de los \d+ requisitos vigentes", f"Cada uno de los {vigentes} requisitos vigentes", texto)
    if "<!-- generado:matriz -->" not in texto:
        # Primera vez: sustituye la tabla que había bajo el apartado 7.
        texto = re.sub(r"\| Componente \| Elemento \| Requisitos asignados \| N\.º \|\n(\|.*\|\n)+",
                       "<!-- generado:matriz -->\n<!-- /generado:matriz -->\n", texto)
    p.write_text(reemplazar_bloque(texto, "matriz", "\n".join(t)), encoding="utf-8")


def tema_de(nombre: str) -> str:
    """Tema MQTT en el que viaja cada tag (dirección de origen de la ficha del anexo 10.2)."""
    gd = {"recommendation": "recommendation", "alert": "alert"}
    if nombre.startswith("GD."):
        parte = nombre.split(".")[2]
        return f"gd/est1/{gd.get(parte, 'advice')}"
    if nombre.startswith("ATL1.") or nombre == "BAR1.set.load":
        return "gd/est1/input"
    if nombre.startswith("CAM1."):
        return "gd/est1/heartbeat"
    return f"gd/est1/{nombre.split('.')[1]}"


def sincronizar_05() -> None:
    p = DOCS / "05_Interfaces.md"
    d = json.loads((RAIZ / "config" / "tags.json").read_text(encoding="utf-8"))
    origen_txt = {"visión": "Conector edge", "simulador": "Simulador o panel", "panel": "Panel (manual)"}
    filas = ["| Nombre | Elemento | Tipo y unidad | Rango físico | Origen | Periodo / disparo | Sentido | Calidad y coherencia | Servicios que la usan |",
             "| --- | --- | --- | --- | --- | --- | --- | --- | --- |"]
    for t in d["tags"]:
        tipo = t["tipo"] + (f", {t['unidad']}" if t.get("unidad") not in (None, "-") else "")
        if t.get("min") is not None:
            rango = f"{t['min']} a {t['max']}".replace(".", ",")
        elif t.get("valores"):
            rango = " / ".join(str(v) for v in t["valores"])
        else:
            rango = "Texto"
        origen = t["origen"]
        for k, v in origen_txt.items():
            if origen.startswith(k):
                origen = v
        origen += f", tema `{tema_de(t['t'])}`"
        if t["t"].startswith("GD."):
            qk = "Heredados de sus entradas"
        elif "panel" in t["origen"]:
            qk = "Q: validación en la API; K: 30/40"
        elif t["t"].startswith("BAR1.rep") or t["t"].startswith("BAR1.set.vloss"):
            qk = "Q: 1; K: 20, 30/40, 50"
        else:
            qk = "Q: 1; K: 30/40"
        filas.append(fila([f"`{t['t']}`", t["elemento"], tipo, rango, origen, t["disparo"], t["sentido"], qk,
                           ", ".join(t.get("consumidores", []))]))
    contenido = ("## Anexo B. Catálogo de tags\n\n"
                 f"Fichas de las {len(d['tags'])} señales según la plantilla del anexo 10.2 de la guía, generadas a "
                 "partir de `config/tags.json` (fuente única: el código las lee de ahí y la prueba "
                 "`tests/test_config.py` comprueba que cada tag pertenece a un elemento de la maqueta). Reglas de calidad y "
                 "coherencia: **Q = 1** si el sensor deja de entregar muestras más de 1 s o baja de 20 por segundo; "
                 "**K = 20** marcador o posición perdidos en más del 10 % de la repetición; **K = 30/40** valor más de "
                 "un 10 % por encima o por debajo del rango físico; **K = 50** repetición incoherente (recorrido "
                 "incompleto o duración imposible). Los tags `GD.` los escribe el gemelo (lista blanca) y heredan la "
                 "calidad de sus entradas: con una entrada Q ≠ 0 o K ≠ 0 no se recomienda subir carga (REQ-0042). "
                 "Sentido «lectura»: del activo o del usuario al gemelo.\n\n"
                 + "\n".join(filas))
    texto = p.read_text(encoding="utf-8")
    p.write_text(reemplazar_bloque(texto, "catalogo-tags", contenido), encoding="utf-8")


def main() -> None:
    matriz = leer_matriz()
    sincronizar_02(matriz)
    reqs = leer_requisitos()
    sincronizar_09(reqs)
    sincronizar_03(reqs)
    sincronizar_05()
    print(f"Sincronizados: {len(reqs)} requisitos, {len(matriz)} filas de matriz.")


if __name__ == "__main__":
    main()

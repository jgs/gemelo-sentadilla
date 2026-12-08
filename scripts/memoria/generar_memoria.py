"""Genera la memoria única en PDF a partir de los documentos de `docs/`.

Uso (desde la raíz del repositorio):

    python scripts/memoria/generar_memoria.py --mermaid ruta/a/mermaid.min.js --salida entrega/Memoria.pdf

Necesita pandoc, poppler-utils (pdfinfo, pdftotext) y Node con Playwright y Chromium. mermaid.min.js se obtiene con `npm pack mermaid@11`
(no se versiona: pesa ~3 MB). Los capítulos, la portada, la numeración de figuras y tablas, el índice con
número de página, el glosario y la bibliografía se generan aquí; los .md de `docs/` son la única fuente.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import re
import subprocess
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
DOCS = RAIZ / "docs"
AQUI = Path(__file__).resolve().parent

# (fichero, título del capítulo, entregable de la tabla 7.1 de la guía)
CAPITULOS = [
    ("01_CONOPS.md", "Concepto de operación (CONOPS)", "Concepto de operación"),
    ("02_Requisitos.md", "Especificación de requisitos", "Especificación de requisitos"),
    ("03_Diseno.md", "Documento de diseño", "Documento de diseño"),
    ("04_Servicios_e_IHM.md", "Servicios e interfaz con las personas", "Documento de diseño (servicios e IHM)"),
    ("05_Interfaces.md", "Especificación de interfaces", "Especificación de interfaces"),
    ("06_Maqueta.md", "Maqueta digital", "Maqueta digital"),
    ("07_Fichas_de_modelo.md", "Fichas de modelo", "Fichas de modelo"),
    ("07_Validacion.md", "Informe de validación de modelos", "Fichas de modelo (calibración y validación)"),
    ("08_Despliegue_y_operacion.md", "Despliegue y operación", "Código y despliegue"),
    ("09_Verificacion.md", "Verificación y validación", "Matriz de verificación e informe de pruebas"),
    ("10_Sostenimiento.md", "Plan de sostenimiento", "Plan de sostenimiento"),
]
ANEXOS = [
    ("00_Reproducir_el_gemelo.md", "Reproducir el gemelo en otro ordenador", "Código y despliegue (procedimiento)"),
]

BIBLIOGRAFIA = [
    "Jukic, I., Prnjak, K., Helms, E. R., y McGuigan, M. R. (2024). Modeling the repetitions-in-reserve-velocity "
    "relationship: a valid method for resistance training monitoring and prescription, and fatigue management. "
    "<i>Physiological Reports</i>, 12(5), e15955. https://doi.org/10.14814/phy2.15955. Datos: https://osf.io/5ejcp/",
    "Kritzinger, W., Karner, M., Traar, G., Henjes, J., y Sihn, W. (2018). Digital Twin in manufacturing: A "
    "categorical literature review and classification. <i>IFAC-PapersOnLine</i>, 51(11), 1016–1022.",
    "Khronos Group (2017). <i>glTF 2.0 Specification</i>. https://registry.khronos.org/glTF/",
    "OASIS (2019). <i>MQTT Version 5.0</i>. OASIS Standard. https://docs.oasis-open.org/mqtt/mqtt/v5.0/mqtt-v5.0.html",
    "Pareja-Blanco, F., et al. (2017). Effects of velocity loss during resistance training on athletic performance, "
    "strength gains and muscle adaptations. <i>Scandinavian Journal of Medicine &amp; Science in Sports</i>, 27(7), "
    "724–735.",
    "Sánchez-Medina, L., Pallarés, J. G., Pérez, C. E., Morán-Navarro, R., y González-Badillo, J. J. (2017). "
    "Estimation of relative load from bar velocity in the full back squat exercise. <i>Sports Medicine "
    "International Open</i>, 1(2), E80–E88.",
    "Universidad Internacional de Empresa (UIE). <i>Guía para la construcción de un gemelo digital</i>. "
    "Asignatura de Gemelos Digitales.",
]


def md_a_html(texto: str) -> str:
    r = subprocess.run(
        ["pandoc", "-f", "gfm+pipe_tables", "-t", "html5", "--no-highlight"],
        input=texto, capture_output=True, text=True, check=True,
    )
    return r.stdout


def preparar(md: str) -> str:
    """Quita el título y el bloque de cabecera del .md: la portada del capítulo los pone la memoria."""
    lineas = md.splitlines()
    if lineas and lineas[0].startswith("# "):
        lineas = lineas[1:]
    # Las cabeceras de nivel 1 que hay dentro de bloques de código no son títulos; el resto baja un nivel.
    salida, en_codigo = [], False
    for l in lineas:
        if l.lstrip().startswith("```"):
            en_codigo = not en_codigo
        if not en_codigo and re.match(r"^#{1,5} ", l):
            l = "#" + l
        salida.append(l)
    return "\n".join(salida)


def glosario() -> str:
    """Une el anexo A del CONOPS y los acrónimos del diseño en una sola tabla ordenada."""
    filas: dict[str, str] = {}
    for fichero, seccion in (("01_CONOPS.md", "## Anexo A. Glosario"), ("03_Diseno.md", "## 8. Notas y acrónimos")):
        texto = (DOCS / fichero).read_text(encoding="utf-8")
        if seccion not in texto:
            continue
        bloque = texto.split(seccion, 1)[1].split("\n## ", 1)[0]
        for l in bloque.splitlines():
            c = [x.strip() for x in l.strip().strip("|").split("|")]
            if len(c) == 2 and c[0] not in ("Término", "---") and not c[0].startswith("---"):
                filas.setdefault(c[0], c[1])
    extra = {
        "D, T, A, I": "Métodos de verificación: demostración, test, análisis e inspección.",
        "MAE": "Error absoluto medio.",
        "TBD": "Valor pendiente de definir.",
        "OV-1": "Vista operativa de alto nivel: escenario, actores y sistemas.",
        "CONOPS": "Concepto de operación.",
        "Lago de datos": "Repositorio con toda la información recibida, sin procesar, para su explotación posterior.",
        "Historian": "Base de datos de series temporales de las señales del sistema.",
    }
    for k, v in extra.items():
        filas.setdefault(k, v)
    cuerpo = "".join(
        f"<tr><td><b>{html.escape(k)}</b></td><td>{html.escape(v)}</td></tr>"
        for k, v in sorted(filas.items(), key=lambda kv: kv[0].lower())
    )
    return f"<table class='glosario'><thead><tr><th>Término</th><th>Definición</th></tr></thead><tbody>{cuerpo}</tbody></table>"


def commit() -> str:
    try:
        return subprocess.run(["git", "-C", str(RAIZ), "rev-parse", "--short", "HEAD"],
                              capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return "sin git"


def construir_html(mermaid_js: str, paginas: dict[str, int] | None, destino_portada: Path | None = None) -> str:
    css = (AQUI / "estilo.css").read_text(encoding="utf-8")
    hoy = dt.date.today()
    meses = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre",
             "octubre", "noviembre", "diciembre"]
    fecha = f"{hoy.day} de {meses[hoy.month - 1]} de {hoy.year}"

    partes, indice, correspondencia = [], [], []
    todos = [(f, t, e, str(i + 1)) for i, (f, t, e) in enumerate(CAPITULOS)]
    todos += [(f, t, e, chr(ord("A") + i)) for i, (f, t, e) in enumerate(ANEXOS)]
    extra_cap = [("glosario", "Glosario y acrónimos"), ("bibliografia", "Bibliografía")]

    for fichero, titulo, entregable, num in todos:
        ancla = f"cap{num}"
        es_anexo = not num.isdigit()
        etiqueta = f"Anexo {num}" if es_anexo else f"{num}"
        cuerpo = md_a_html(preparar((DOCS / fichero).read_text(encoding="utf-8")))
        partes.append(
            f"<section class='capitulo' id='{ancla}' data-num='{num}'>"
            f"<h1><span class='num'>{etiqueta}</span> {html.escape(titulo)}</h1>"
            f"<p class='fuente-doc'>Fuente en el repositorio: <code>docs/{fichero}</code></p>{cuerpo}</section>"
        )
        indice.append((ancla, etiqueta, titulo))
        correspondencia.append((entregable, etiqueta, titulo, fichero))

    partes.append(f"<section class='capitulo' id='glosario' data-num='G'><h1>Glosario y acrónimos</h1>{glosario()}</section>")
    biblio = "".join(f"<li>{b}</li>" for b in BIBLIOGRAFIA)
    partes.append(f"<section class='capitulo' id='bibliografia' data-num='B'><h1>Bibliografía</h1>"
                  f"<p>Formato APA 7. Las referencias citadas en cada capítulo remiten a esta lista.</p>"
                  f"<ol class='biblio'>{biblio}</ol></section>")
    for a, t in extra_cap:
        indice.append((a, "", t))

    def pag(a: str) -> str:
        return str(paginas.get(a, "")) if paginas else "000"

    filas_ind = "".join(
        f"<li><a href='#{a}'><span class='e'>{e}</span> {html.escape(t)}</a><span class='p' data-ancla='{a}'>{pag(a)}</span></li>"
        for a, e, t in indice
    )
    filas_corr = "".join(
        f"<tr><td>{html.escape(ent)}</td><td>{html.escape(et)} · {html.escape(t)}</td><td><code>docs/{f}</code></td></tr>"
        for ent, et, t, f in correspondencia
    )
    filas_corr += ("<tr><td>Código y despliegue</td><td>Repositorio</td><td><code>src/</code>, "
                   "<code>docker-compose.yml</code>, <code>scripts/</code>, <code>tests/</code></td></tr>"
                   "<tr><td>Presentación y demostración</td><td>Diapositivas y demostración en vivo</td>"
                   "<td><code>docs/12_Guion_de_demostracion.md</code></td></tr>")

    portada = f"""
<section class='portada'>
  <p class='asig'>Asignatura de Gemelos Digitales · UIE</p>
  <h1 class='titulo'>Gemelo digital del sistema atleta–barra en sentadilla</h1>
  <p class='sub'>Memoria técnica del proyecto: entregables del capítulo 7 de la guía</p>
  {"<img class='portada-img' src='portada.png' alt=''>" if (destino_portada and destino_portada.exists()) else ""}
  <table class='meta'>
    <tr><td>Autor</td><td>Anxo Fandiño García</td></tr>
    <tr><td>Modalidad</td><td>Trabajo individual</td></tr>
    <tr><td>Fecha</td><td>{fecha}</td></tr>
    <tr><td>Versión</td><td>Repositorio <code>gemelo-sentadilla</code>, commit <code>{commit()}</code></td></tr>
    <tr><td>Activo</td><td>46 atletas del conjunto público de Jukic et al. (2024), reproducidos por un simulador</td></tr>
  </table>
</section>
<section class='indice'>
  <h1>Índice</h1>
  <ol class='toc'>{filas_ind}</ol>
  <h2>Correspondencia con los entregables (tabla 7.1 de la guía)</h2>
  <table><thead><tr><th>Entregable</th><th>Capítulo</th><th>Fuente</th></tr></thead><tbody>{filas_corr}</tbody></table>
  <p class='nota'>Este documento se genera con <code>scripts/memoria/generar_memoria.py</code> a partir de los ficheros de
  <code>docs/</code>, que son la fuente versionada. Las figuras y tablas se numeran por capítulo.</p>
</section>"""

    js = (AQUI / "numerar.js").read_text(encoding="utf-8")
    return f"""<!DOCTYPE html><html lang='es'><head><meta charset='utf-8'><title>Memoria · Gemelo atleta–barra</title>
<style>{css}</style></head><body>{portada}{''.join(partes)}
<script>{mermaid_js}</script><script>{js}</script></body></html>"""


def paginas_de(pdf: Path, anclas: list[tuple[str, str]]) -> dict[str, int]:
    """Busca en qué página empieza cada capítulo leyendo el texto del PDF (marcas invisibles ⟦ancla⟧)."""
    res: dict[str, int] = {}
    n = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True).stdout).group(1))
    for p in range(1, n + 1):
        t = subprocess.run(["pdftotext", "-f", str(p), "-l", str(p), str(pdf), "-"], capture_output=True, text=True).stdout
        for a, _ in anclas:
            if a not in res and f"[[{a}]]" in t:
                res[a] = p
    return res


def imprimir(html_txt: str, destino: Path) -> None:
    """Imprime con Chromium a través de Playwright para Node (imprimir.js)."""
    tmp = destino.with_suffix(".html")
    tmp.write_text(html_txt, encoding="utf-8")
    subprocess.run(["node", str(AQUI / "imprimir.js"), str(tmp.resolve()), str(destino.resolve())], check=True)
    tmp.unlink()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mermaid", required=True, type=Path)
    ap.add_argument("--portada", type=Path, help="imagen de portada (PNG)")
    ap.add_argument("--salida", default=RAIZ / "entrega" / "Memoria_Gemelo_Sentadilla.pdf", type=Path)
    a = ap.parse_args()
    a.salida.parent.mkdir(parents=True, exist_ok=True)
    mjs = a.mermaid.read_text(encoding="utf-8")
    # Imagen de portada opcional (por ejemplo, una captura de la vista del gemelo).
    portada = a.portada or (RAIZ / "assets" / "portada.png")
    destino_img = a.salida.parent / "portada.png"
    if portada.exists():
        destino_img.write_bytes(portada.read_bytes())
    # Primera pasada: marca cada capítulo para localizar su página; segunda: índice con páginas.
    primera = construir_html(mjs, None, destino_img).replace(
        "<section class='capitulo' id='", "<section class='capitulo' data-marca='1' id='")
    imprimir(primera, a.salida)
    anclas = [(f"cap{i + 1}", "") for i in range(len(CAPITULOS))] + \
             [(f"cap{chr(ord('A') + i)}", "") for i in range(len(ANEXOS))] + [("glosario", ""), ("bibliografia", "")]
    pags = paginas_de(a.salida, anclas)
    imprimir(construir_html(mjs, pags, destino_img), a.salida)
    if destino_img.exists() and portada.exists():
        destino_img.unlink()
    print(f"{a.salida} · páginas de capítulo: {pags}")
    return 0


if __name__ == "__main__":
    sys.exit(main())

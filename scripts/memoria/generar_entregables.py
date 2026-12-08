"""Genera un PDF por entregable de la tabla 7.1 de la guía a partir de los documentos de `docs/`.

Uso (desde la raíz del repositorio):

    python scripts/memoria/generar_entregables.py --mermaid ruta/a/mermaid.min.js --salida CARPETA

Necesita pandoc, poppler-utils (pdfinfo, pdftotext) y Node con Playwright y Chromium. mermaid.min.js se obtiene
con `npm pack mermaid@11` (no se versiona: pesa ~3 MB). Los .md de `docs/` son la única fuente: aquí solo se
añaden la portada, el índice paginado, la numeración de figuras y tablas, las referencias y el pie de página.
"""
from __future__ import annotations

import argparse
import datetime as dt
import html
import re
import subprocess
import sys
from dataclasses import dataclass, field
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[2]
DOCS = RAIZ / "docs"
AQUI = Path(__file__).resolve().parent
AUTOR = "Anxo Fandiño García"
PROYECTO = "Gemelo digital del sistema atleta–barra en sentadilla"


@dataclass
class Entregable:
    num: str            # número en la tabla 7.1 de la guía
    fichero: str        # nombre del PDF
    titulo: str
    contenido_minimo: str
    extension: str
    fuentes: list[str]  # .md de docs/: el primero es el cuerpo; el resto, anexos
    anexos_titulo: list[str] = field(default_factory=list)


ENTREGABLES = [
    Entregable("0", "00_Indice_de_la_entrega.pdf", "Índice de la entrega y criterios de calidad",
               "Correspondencia con la tabla 7.1 y comprobación de las cinco condiciones del apartado 7.2.",
               "2-3 páginas", ["13_Indice_de_entrega.md"]),
    Entregable("1", "01_CONOPS.pdf", "Concepto de operación (CONOPS)",
               "Propósito, contexto, objetivos priorizados y limitaciones, OV-1, actores, tabla de capacidades, glosario.",
               "6-10 páginas", ["01_CONOPS.md"]),
    Entregable("2", "02_Especificacion_de_requisitos.pdf", "Especificación de requisitos",
               "Requisitos identificados, priorizados y con método de verificación; trazabilidad al CONOPS.",
               "20-40 requisitos", ["02_Requisitos.md"]),
    Entregable("3", "03_Documento_de_diseno.pdf", "Documento de diseño",
               "Decisiones de diseño, descomposición hardware y software, interfaces internas y externas, flujos de "
               "ejecución, tecnologías elegidas.", "8-15 páginas",
               ["03_Diseno.md", "04_Servicios_e_IHM.md"], ["Servicios e interfaz con las personas (paso 7)"]),
    Entregable("4", "04_Especificacion_de_interfaces.pdf", "Especificación de interfaces (IDS)",
               "Una por sistema externo: catálogo de señales, mensajes, protocolo, seguridad, ejemplos.",
               "5-10 páginas por interfaz", ["05_Interfaces.md"]),
    Entregable("5", "05_Maqueta_digital.pdf", "Maqueta digital",
               "Estructura jerárquica con identificadores, modelo 3D en formato estándar, vinculación con tags, "
               "configuración as-built.", "Ficheros + 2 páginas", ["06_Maqueta.md"]),
    Entregable("6", "06_Fichas_de_modelo.pdf", "Fichas de modelo",
               "Una por modelo: propósito, entradas, salidas, lógica, parámetros, rangos, calibración y validación "
               "con métrica.", "1-2 páginas por modelo",
               ["07_Fichas_de_modelo.md", "07_Validacion.md"], ["Informe de calibración y validación"]),
    Entregable("7", "07_Codigo_y_despliegue.pdf", "Código y despliegue",
               "Repositorio con los servicios en contenedores, fichero de orquestación, procedimiento de arranque, "
               "parada, copia de seguridad y restauración.", "Repositorio",
               ["08_Despliegue_y_operacion.md", "00_Reproducir_el_gemelo.md"],
               ["Procedimiento para reproducir el gemelo en otra máquina"]),
    Entregable("8", "08_Matriz_de_verificacion_e_informe_de_pruebas.pdf",
               "Matriz de verificación e informe de pruebas",
               "Método, lugar y resultado por requisito; resultados de validación de modelos.", "3-6 páginas",
               ["09_Verificacion.md"]),
    Entregable("9", "09_Plan_de_sostenimiento.pdf", "Plan de sostenimiento",
               "Administración de usuarios y roles, gestión de incidencias, política de actualizaciones, "
               "revalidación de modelos.", "1-2 páginas", ["10_Sostenimiento.md"]),
    Entregable("10", "10_Guion_de_la_presentacion_y_demostracion.pdf", "Presentación y demostración: guion",
               "Demostración en vivo de extremo a extremo con el activo real (o su simulador).", "15 minutos",
               ["12_Guion_de_demostracion.md", "11_Guion_de_contraste.md"], ["Guion de contraste con usuarios"]),
]

# Bibliografía común (APA 7). Cada documento lista solo las entradas que cita (clave buscada en su texto).
BIBLIOGRAFIA = [
    ("Jukic", "Jukic, I., Prnjak, K., Helms, E. R., y McGuigan, M. R. (2024). Modeling the repetitions-in-reserve-"
     "velocity relationship: a valid method for resistance training monitoring and prescription, and fatigue "
     "management. <i>Physiological Reports</i>, 12(5), e15955. https://doi.org/10.14814/phy2.15955. "
     "Datos: https://osf.io/5ejcp/"),
    ("Kritzinger", "Kritzinger, W., Karner, M., Traar, G., Henjes, J., y Sihn, W. (2018). Digital Twin in "
     "manufacturing: A categorical literature review and classification. <i>IFAC-PapersOnLine</i>, 51(11), 1016–1022."),
    ("glTF", "Khronos Group (2017). <i>glTF 2.0 Specification</i>. https://registry.khronos.org/glTF/"),
    ("MQTT", "OASIS (2019). <i>MQTT Version 5.0</i>. OASIS Standard. "
     "https://docs.oasis-open.org/mqtt/mqtt/v5.0/mqtt-v5.0.html"),
    ("ISO 8601", "ISO (2019). <i>ISO 8601-1:2019. Date and time: Representations for information interchange</i>. "
     "Organización Internacional de Normalización."),
    ("Pareja-Blanco", "Pareja-Blanco, F., et al. (2017). Effects of velocity loss during resistance training on "
     "athletic performance, strength gains and muscle adaptations. <i>Scandinavian Journal of Medicine &amp; Science "
     "in Sports</i>, 27(7), 724–735."),
    ("Sánchez-Medina", "Sánchez-Medina, L., Pallarés, J. G., Pérez, C. E., Morán-Navarro, R., y González-Badillo, "
     "J. J. (2017). Estimation of relative load from bar velocity in the full back squat exercise. <i>Sports "
     "Medicine International Open</i>, 1(2), E80–E88."),
    ("*", "Universidad Intercontinental de la Empresa (UIE) (2026). <i>Guía para la construcción de un gemelo digital</i>. "
     "Asignatura de Gemelos Digitales."),
]

MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre",
         "noviembre", "diciembre"]


def md_a_html(texto: str) -> str:
    return subprocess.run(["pandoc", "-f", "gfm", "-t", "html5", "--no-highlight"],
                          input=texto, capture_output=True, text=True, check=True).stdout


def cabecera(md: str) -> tuple[dict[str, str], str]:
    """Separa el título y la línea «Documento X · versión Y · fecha» del cuerpo del .md."""
    meta: dict[str, str] = {}
    lineas = md.splitlines()
    cuerpo_desde = 0
    for i, l in enumerate(lineas[:8]):
        if i == 0 and l.startswith("# "):
            meta["titulo_md"] = l[2:].strip()
            cuerpo_desde = 1
            continue
        m = re.match(r"^Documento (\S+) · versión ([\d.]+) · (.+?)( · autor: .*)?$", l.strip())
        if m:
            meta.update(codigo=m.group(1), version=m.group(2), fecha=m.group(3))
            cuerpo_desde = i + 1
        elif l.strip() == f"**{PROYECTO}**":
            cuerpo_desde = i + 1
    return meta, "\n".join(lineas[cuerpo_desde:])


def bajar(md: str, niveles: int) -> str:
    salida, en_codigo = [], False
    for l in md.splitlines():
        if l.lstrip().startswith("```"):
            en_codigo = not en_codigo
        if not en_codigo and re.match(r"^#{1,5} ", l):
            l = "#" * niveles + l
        salida.append(l)
    return "\n".join(salida)


def commit() -> str:
    try:
        return subprocess.run(["git", "-C", str(RAIZ), "rev-parse", "--short", "HEAD"],
                              capture_output=True, text=True, check=True).stdout.strip()
    except Exception:
        return "sin git"


def construir_html(e: Entregable, mjs: str, paginas: dict[str, int] | None) -> tuple[str, list[str]]:
    css = (AQUI / "estilo.css").read_text(encoding="utf-8")
    js = (AQUI / "numerar.js").read_text(encoding="utf-8")
    hoy = dt.date.today()
    fecha = f"{hoy.day} de {MESES[hoy.month - 1]} de {hoy.year}"

    meta, cuerpo_md = cabecera((DOCS / e.fuentes[0]).read_text(encoding="utf-8"))
    texto_total = cuerpo_md
    partes = [md_a_html(cuerpo_md)]
    for i, (f, t) in enumerate(zip(e.fuentes[1:], e.anexos_titulo)):
        m2, c2 = cabecera((DOCS / f).read_text(encoding="utf-8"))
        letra = chr(ord("A") + i)
        ref = f" ({m2['codigo']} v{m2['version']})" if "codigo" in m2 else ""
        texto_total += c2
        partes.append(f"<section class='anexo-doc'><h2>Anexo {letra}. {html.escape(t)}</h2>"
                      f"<p class='fuente-doc'>Documento fuente: <code>docs/{f}</code>{html.escape(ref)}</p>"
                      f"{md_a_html(bajar(c2, 1))}</section>")

    citas = [b for k, b in BIBLIOGRAFIA if k == "*" or k in texto_total]
    partes.append("<section class='referencias'><h2>Referencias</h2><ol class='biblio'>"
                  + "".join(f"<li>{b}</li>" for b in sorted(citas)) + "</ol>"
                  "<p class='nota'>Glosario y acrónimos del proyecto: anexo A del CONOPS (entregable 1).</p></section>")

    codigo = meta.get("codigo", "")
    version = meta.get("version", "")
    filas_meta = [
        ("Proyecto", PROYECTO),
        ("Entregable", f"{e.num} de la tabla 7.1 de la guía · {e.titulo}" if e.num != "0"
         else "Índice de los entregables de la tabla 7.1 y criterios del apartado 7.2"),
        ("Documento", f"{codigo} · versión {version}" if codigo else "—"),
        ("Autor", f"{AUTOR} (trabajo individual)"),
        ("Fecha de edición", fecha),
        ("Fuente versionada", " · ".join(f"<code>docs/{f}</code>" for f in e.fuentes)
         + f" · commit <code>{commit()}</code>"),
        ("Contenido mínimo (guía)", html.escape(e.contenido_minimo)),
        ("Extensión orientativa", html.escape(e.extension)),
    ]
    tabla_meta = "".join(f"<tr><td>{k}</td><td>{v}</td></tr>" for k, v in filas_meta)
    rotulo = f"Entregable {e.num}" if e.num != "0" else "Índice de la entrega"
    portada = (f"<section class='portada'><p class='asig'>Asignatura de Gemelos Digitales · UIE · {rotulo}</p>"
               f"<h1 class='titulo'>{html.escape(e.titulo)}</h1><p class='sub'>{PROYECTO}</p>"
               f"<p class='sub autor'><strong>{AUTOR}</strong></p>"
               f"<table class='meta'>{tabla_meta}</table>"
               f"<h2 class='indice-t'>Índice</h2><ol class='toc' id='toc' data-paginas='{'1' if paginas else ''}'></ol>"
               f"</section>")
    pag_js = "window.__paginas = " + (str(paginas).replace("'", '"') if paginas else "null") + ";"
    doc = (f"<!DOCTYPE html><html lang='es'><head><meta charset='utf-8'><title>{html.escape(e.titulo)}</title>"
           f"<style>{css}</style></head><body data-codigo='{codigo}'>{portada}"
           f"<main class='doc'>{''.join(partes)}</main><script>{pag_js}</script>"
           f"<script>{mjs}</script><script>{js}</script></body></html>")
    return doc, [codigo, version]


def paginas_de(pdf: Path) -> dict[str, int]:
    """Página en que empieza cada apartado, buscando las marcas invisibles [[sN]] en el texto del PDF."""
    info = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True).stdout
    n = int(re.search(r"Pages:\s+(\d+)", info).group(1))
    res: dict[str, int] = {}
    for p in range(1, n + 1):
        t = subprocess.run(["pdftotext", "-f", str(p), "-l", str(p), str(pdf), "-"],
                           capture_output=True, text=True).stdout
        for m in re.finditer(r"\[\[(s\d+)\]\]", t):
            res.setdefault(m.group(1), p)
    return res


def imprimir(html_txt: str, destino: Path, pie: str) -> None:
    tmp = destino.with_suffix(".html")
    tmp.write_text(html_txt, encoding="utf-8")
    subprocess.run(["node", str(AQUI / "imprimir.js"), str(tmp.resolve()), str(destino.resolve()), pie], check=True)
    tmp.unlink()


def num_paginas(pdf: Path) -> int:
    info = subprocess.run(["pdfinfo", str(pdf)], capture_output=True, text=True).stdout
    return int(re.search(r"Pages:\s+(\d+)", info).group(1))


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mermaid", required=True, type=Path)
    ap.add_argument("--salida", default=RAIZ / "entrega", type=Path)
    ap.add_argument("--solo", help="número de entregable (por ejemplo 3) para generar solo ese")
    a = ap.parse_args()
    a.salida.mkdir(parents=True, exist_ok=True)
    mjs = a.mermaid.read_text(encoding="utf-8")
    for e in ENTREGABLES:
        if a.solo and e.num != a.solo:
            continue
        destino = a.salida / e.fichero
        h, (codigo, version) = construir_html(e, mjs, None)
        pie = (f"{codigo} v{version} · {e.titulo}" if codigo else e.titulo) + f" · {AUTOR}"
        imprimir(h, destino, pie)
        pags = paginas_de(destino)
        h, _ = construir_html(e, mjs, pags)
        imprimir(h, destino, pie)
        print(f"{e.fichero}: {num_paginas(destino)} páginas (orientativo: {e.extension})")
    return 0


if __name__ == "__main__":
    sys.exit(main())

#!/usr/bin/env bash
# Prepara los ficheros de la entrega en una carpeta:
#   Memoria_Gemelo_Sentadilla.pdf   informe único generado desde docs/
#   gemelo-sentadilla_repositorio.zip   el repositorio en la versión entregada (git archive: sin el
#                                       conjunto de datos, que no tiene licencia, ni ficheros locales)
#   Gemelo_Sentadilla_Trabajo_completo.zip   todo lo anterior, más diapositivas, capturas y LEEME
#
# Uso: scripts/memoria/empaquetar_entrega.sh CARPETA_SALIDA MERMAID_JS [CARPETA_EXTRA]
#   CARPETA_EXTRA (opcional): diapositivas en PDF, capturas, vídeo... se copian tal cual al zip completo.
set -euo pipefail
SALIDA="$(realpath -m "$1")"; MERMAID="$2"; EXTRA="${3:-}"
RAIZ="$(git -C "$(dirname "$0")" rev-parse --show-toplevel)"
cd "$RAIZ"
[ -z "$(git status --porcelain)" ] || { echo "Hay cambios sin confirmar: la entrega debe salir de un commit." >&2; exit 1; }
COMMIT="$(git rev-parse --short HEAD)"
mkdir -p "$SALIDA"
TMP="$(mktemp -d)"; trap 'rm -rf "$TMP"' EXIT

PORTADA=()
[ -n "$EXTRA" ] && [ -f "$EXTRA/capturas/vista_gemelo_A08.png" ] && PORTADA=(--portada "$EXTRA/capturas/vista_gemelo_A08.png")
python3 scripts/memoria/generar_memoria.py --mermaid "$MERMAID" "${PORTADA[@]}" --salida "$SALIDA/Memoria_Gemelo_Sentadilla.pdf"

git archive --format=zip --prefix=gemelo-sentadilla/ -o "$SALIDA/gemelo-sentadilla_repositorio.zip" HEAD

C="$TMP/Gemelo_Sentadilla_Trabajo_completo"; mkdir -p "$C"
cp "$SALIDA/Memoria_Gemelo_Sentadilla.pdf" "$SALIDA/gemelo-sentadilla_repositorio.zip" "$C/"
[ -n "$EXTRA" ] && cp -r "$EXTRA"/. "$C/"
cat > "$C/LEEME.txt" <<EOF
Gemelo digital del sistema atleta-barra en sentadilla
Anxo Fandiño García · Gemelos Digitales (UIE) · trabajo individual

Contenido
- Memoria_Gemelo_Sentadilla.pdf: memoria técnica con todos los entregables del capítulo 7 de la guía
  (CONOPS, requisitos, diseño, interfaces, maqueta, fichas de modelo y validación, despliegue,
  verificación y sostenimiento), con índice, glosario y bibliografía.
- gemelo-sentadilla_repositorio.zip: código, orquestación, pruebas y documentos fuente (commit $COMMIT).
- Diapositivas, capturas y vídeo de respaldo de la demostración, si están en esta carpeta.

Cómo reproducirlo
1. Descomprimir el repositorio e instalar Docker.
2. Descargar Dataset.xlsx del conjunto público (OSF 5ejcp) a data/publico/ (ver data/publico/LEEME.md).
   No se incluye porque no tiene licencia explícita de redistribución.
3. docker compose up -d --build y abrir http://localhost:8000 (usuario administrador).
   Procedimiento completo: docs/00_Reproducir_el_gemelo.md.
EOF
rm -f "$SALIDA/Gemelo_Sentadilla_Trabajo_completo.zip"
(cd "$TMP" && zip -qr "$SALIDA/Gemelo_Sentadilla_Trabajo_completo.zip" Gemelo_Sentadilla_Trabajo_completo)
echo "Entrega del commit $COMMIT en $SALIDA:"; ls -la "$SALIDA"

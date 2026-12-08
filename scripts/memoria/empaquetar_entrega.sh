#!/usr/bin/env bash
# Prepara los ficheros de la entrega en una carpeta:
#   Documentos/   un PDF por entregable de la tabla 7.1 de la guía, generados desde docs/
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

rm -rf "$SALIDA/Documentos"
python3 scripts/memoria/generar_entregables.py --mermaid "$MERMAID" --salida "$SALIDA/Documentos"
mkdir -p "$SALIDA/Maqueta_digital"
cp config/maqueta.json config/tags.json assets/estacion.glb "$SALIDA/Maqueta_digital/"

git archive --format=zip --prefix=gemelo-sentadilla/ -o "$SALIDA/gemelo-sentadilla_repositorio.zip" HEAD

C="$TMP/Gemelo_Sentadilla_Trabajo_completo"; mkdir -p "$C"
cp -r "$SALIDA/Documentos" "$SALIDA/Maqueta_digital" "$C/"
cp "$SALIDA/gemelo-sentadilla_repositorio.zip" "$C/"
[ -n "$EXTRA" ] && cp -r "$EXTRA"/. "$C/"
cat > "$C/LEEME.txt" <<EOF
Gemelo digital del sistema atleta-barra en sentadilla
Anxo Fandiño García · Gemelos Digitales (UIE) · trabajo individual

ACCESO AL PANEL (http://localhost:8000): usuario administrador, contraseña administrador

REPOSITORIO: https://github.com/jgs/gemelo-sentadilla
VERSIÓN ENTREGADA: etiqueta v1.0-entrega (commit $COMMIT), https://github.com/jgs/gemelo-sentadilla/tree/v1.0-entrega
Historial de cambios: https://github.com/jgs/gemelo-sentadilla/commits/v1.0-entrega

Contenido
- Documentos/: un PDF por entregable de la tabla 7.1 de la guía (00 es el índice de la entrega y la
  comprobación de las cinco condiciones del apartado 7.2).
- Maqueta_digital/: estructura jerárquica (maqueta.json), catálogo de tags (tags.json) y modelo 3D glTF 2.0
  (estacion.glb).
- gemelo-sentadilla_repositorio.zip: código, orquestación, pruebas y documentos fuente (commit $COMMIT).
- Diapositivas, capturas y vídeo de respaldo de la demostración, si están en esta carpeta.

Cómo reproducirlo
1. Descomprimir el repositorio e instalar Docker.
2. Descargar Dataset.xlsx del conjunto público (OSF 5ejcp) a data/publico/ (ver data/publico/LEEME.md).
   No se incluye porque no tiene licencia explícita de redistribución.
3. Con Docker Desktop abierto: docker compose up -d --build
4. Abrir http://localhost:8000 con
      usuario:    administrador
      contraseña: administrador
   (otros roles: operador/operador y observador/observador).
   Grafana: http://localhost:3000 entra como visor; administrador admin / gemelo.
5. Lanzar un atleta: docker compose run --build --rm replay --athlete A08 --day 2 --speed 20
   Procedimiento completo: docs/00_Reproducir_el_gemelo.md.
EOF
rm -f "$SALIDA/Gemelo_Sentadilla_Trabajo_completo.zip"
(cd "$TMP" && zip -qr "$SALIDA/Gemelo_Sentadilla_Trabajo_completo.zip" Gemelo_Sentadilla_Trabajo_completo)
echo "Entrega del commit $COMMIT en $SALIDA:"; ls -la "$SALIDA"

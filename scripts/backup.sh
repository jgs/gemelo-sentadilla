#!/usr/bin/env bash
# Copia de seguridad del historian y del lago (REQ-0054). Uso: scripts/backup.sh
# Falla (código distinto de 0) si falta un componente obligatorio o si alguna parte de la copia sale vacía o rota.
set -euo pipefail
cd "$(dirname "$0")/.."
for d in data/raw data/models; do
  [ -d "$d" ] && [ -n "$(ls -A "$d")" ] || { echo "ERROR: falta $d o está vacío; no se hace una copia incompleta" >&2; exit 1; }
done
stamp=$(date -u +%Y%m%dT%H%M%SZ)
dest="data/backups/$stamp"
mkdir -p "$dest"
trap 'echo "ERROR: copia incompleta en $dest" >&2' ERR
docker compose exec -T timescaledb pg_dump -U gemelo -d gemelo -Fc > "$dest/gemelo.dump"
[ -s "$dest/gemelo.dump" ] || { echo "ERROR: el volcado de TimescaleDB está vacío" >&2; exit 1; }
extra=()
[ -d data/logs ] && extra+=(data/logs)
[ -d data/pendiente ] && extra+=(data/pendiente)
tar -czf "$dest/lago_y_modelos.tgz" data/raw data/models "${extra[@]}"
# Comprobación: el archivo se puede leer y contiene el lago y los modelos.
contenido=$(tar -tzf "$dest/lago_y_modelos.tgz")
for d in data/raw data/models; do
  grep -q "^$d/" <<<"$contenido" || { echo "ERROR: $d no está en la copia" >&2; exit 1; }
done
(cd "$dest" && sha256sum gemelo.dump lago_y_modelos.tgz > SHA256SUMS)
echo "Copia en $dest"

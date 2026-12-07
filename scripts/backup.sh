#!/usr/bin/env bash
# Copia de seguridad del historian y del lago (REQ-0054). Uso: scripts/backup.sh
set -euo pipefail
cd "$(dirname "$0")/.."
stamp=$(date -u +%Y%m%dT%H%M%SZ)
dest="data/backups/$stamp"
mkdir -p "$dest"
docker compose exec -T timescaledb pg_dump -U gemelo -d gemelo -Fc > "$dest/gemelo.dump"
tar -czf "$dest/lago_y_modelos.tgz" data/raw data/models $([ -d data/logs ] && echo data/logs) $([ -d data/pendiente ] && echo data/pendiente) 2>/dev/null || tar -czf "$dest/lago_y_modelos.tgz" data/raw
(cd "$dest" && sha256sum gemelo.dump lago_y_modelos.tgz > SHA256SUMS)
echo "Copia en $dest"

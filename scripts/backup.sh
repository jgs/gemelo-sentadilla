#!/usr/bin/env bash
# Copia de seguridad del historian y del lago (REQ-0054). Uso: scripts/backup.sh
set -euo pipefail
cd "$(dirname "$0")/.."
stamp=$(date -u +%Y%m%dT%H%M%SZ)
dest="data/backups/$stamp"
mkdir -p "$dest"
docker compose exec -T timescaledb pg_dump -U gemelo -d gemelo -Fc > "$dest/gemelo.dump"
tar -czf "$dest/lago_y_modelos.tgz" data/raw data/models 2>/dev/null || tar -czf "$dest/lago_y_modelos.tgz" data/raw
sha256sum "$dest"/* > "$dest/SHA256SUMS"
echo "Copia en $dest"

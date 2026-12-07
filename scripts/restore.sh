#!/usr/bin/env bash
# Restaura una copia hecha con backup.sh. Uso: scripts/restore.sh data/backups/<fecha>
set -euo pipefail
cd "$(dirname "$0")/.."
src="${1:?indica la carpeta de la copia}"
(cd "$src" && sha256sum -c SHA256SUMS)
docker compose exec -T timescaledb pg_restore -U gemelo -d gemelo --clean --if-exists < "$src/gemelo.dump"
tar -xzf "$src/lago_y_modelos.tgz"
echo "Restaurado desde $src"

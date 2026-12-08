#!/usr/bin/env bash
# Certificados TLS del despliegue de producción (docker-compose.prod.yml): una CA propia y un certificado de
# servidor para el broker, el panel y Grafana. Uso: scripts/generar_certificados.sh [nombre-del-equipo]
# Deja infra/certs/{ca.crt,ca.key,servidor.crt,servidor.key}; los clientes solo necesitan ca.crt.
set -euo pipefail
cd "$(dirname "$0")/.."
host="${1:-$(hostname)}"
dir=infra/certs
mkdir -p "$dir"
if [ ! -f "$dir/ca.key" ]; then
  openssl req -x509 -newkey rsa:3072 -nodes -days 825 -subj "/CN=CA del gemelo atleta-barra" \
    -keyout "$dir/ca.key" -out "$dir/ca.crt" 2>/dev/null
fi
openssl req -newkey rsa:3072 -nodes -subj "/CN=$host" -keyout "$dir/servidor.key" -out "$dir/servidor.csr" 2>/dev/null
printf 'subjectAltName=DNS:%s,DNS:localhost,DNS:mosquitto,DNS:models,DNS:grafana,IP:127.0.0.1\nextendedKeyUsage=serverAuth\n' \
  "$host" > "$dir/ext.cnf"
openssl x509 -req -in "$dir/servidor.csr" -CA "$dir/ca.crt" -CAkey "$dir/ca.key" -CAcreateserial -days 825 \
  -extfile "$dir/ext.cnf" -out "$dir/servidor.crt" 2>/dev/null
rm -f "$dir/servidor.csr" "$dir/ext.cnf" "$dir/ca.srl"
chmod 0644 "$dir/ca.crt" "$dir/servidor.crt" "$dir/servidor.key"  # los contenedores leen con otro usuario
chmod 0600 "$dir/ca.key"
echo "Certificados en $dir (servidor: $host, localhost, mosquitto, models, grafana)"

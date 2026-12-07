#!/bin/sh
# Genera el fichero de contraseñas del broker a partir de las variables de entorno y arranca Mosquitto.
set -e
mkdir -p /mosquitto/config
cp /mosquitto/config-ro/mosquitto.conf /mosquitto/config-ro/acl /mosquitto/config/
: > /mosquitto/config/passwd
for role in operador observador administrador; do
  var="MQTT_PASSWORD_$(echo "$role" | tr a-z A-Z)"
  eval pw=\${$var:-$role}
  mosquitto_passwd -b /mosquitto/config/passwd "$role" "$pw"
done
chmod 0700 /mosquitto/config/passwd
chmod 0700 /mosquitto/config/acl
chown mosquitto:mosquitto /mosquitto/config/passwd /mosquitto/config/acl 2>/dev/null || true
exec mosquitto -c /mosquitto/config/mosquitto.conf

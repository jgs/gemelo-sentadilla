#!/bin/sh
# Genera el fichero de contraseñas del broker a partir de las variables de entorno y arranca Mosquitto.
set -e
mkdir -p /mosquitto/config
for f in mosquitto.conf acl; do tr -d '\r' < "/mosquitto/config-ro/$f" > "/mosquitto/config/$f"; done  # sin CRLF de Windows
if [ "${MQTT_TLS:-0}" = "1" ]; then  # producción: solo TLS en 8883; 1883 queda en localhost para la comprobación de salud
  sed -i 's/^listener 1883$/listener 1883 127.0.0.1/' /mosquitto/config/mosquitto.conf
  tr -d '\r' < /mosquitto/config-ro/tls.conf >> /mosquitto/config/mosquitto.conf
fi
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

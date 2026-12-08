"""Acceso al bus MQTT compartido por todos los servicios."""

from __future__ import annotations

import json
import logging
import os
from collections.abc import Callable
from typing import Any

import paho.mqtt.client as mqtt

log = logging.getLogger(__name__)


def settings() -> dict[str, Any]:
    return {
        "host": os.environ.get("MQTT_HOST", "localhost"),
        "port": int(os.environ.get("MQTT_PORT", "1883")),
        "user": os.environ.get("MQTT_USER") or None,
        "password": os.environ.get("MQTT_PASSWORD") or None,
        # Producción (docker-compose.prod.yml): TLS con la CA propia del despliegue (scripts/generar_certificados.sh)
        "tls_ca": os.environ.get("MQTT_TLS_CA") or None,
    }


class Bus:
    """Cliente MQTT con reconexión automática y mensajes JSON."""

    def __init__(self, client_id: str, on_message: Callable[[str, dict[str, Any]], None] | None = None,
                 subscriptions: list[str] | None = None, persistent: bool = False) -> None:
        """``persistent``: sesión que el broker conserva mientras el cliente está desconectado (clean_session=False),
        de modo que los mensajes que llegan durante un reinicio se le entregan al volver (REQ-0023)."""
        cfg = settings()
        self.client = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=client_id, clean_session=not persistent)
        if cfg["user"]:
            self.client.username_pw_set(cfg["user"], cfg["password"])
        if cfg["tls_ca"]:
            self.client.tls_set(ca_certs=cfg["tls_ca"])  # verifica el certificado y el nombre del broker
        self.client.reconnect_delay_set(min_delay=1, max_delay=10)
        self._subs = subscriptions or []
        self._handler = on_message
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        self.client.on_disconnect = lambda *a, **k: log.warning("Desconectado del broker; reintentando")
        self.client.connect_async(cfg["host"], cfg["port"], keepalive=30)
        self.client.loop_start()

    @property
    def connected(self) -> bool:
        return self.client.is_connected()

    def _on_connect(self, client, userdata, flags, reason, properties=None) -> None:  # noqa: ANN001
        log.info("Conectado al broker (%s)", reason)
        for topic in self._subs:
            client.subscribe(topic, qos=1)

    def _on_message(self, client, userdata, msg) -> None:  # noqa: ANN001
        if self._handler is None:
            return
        try:
            payload = json.loads(msg.payload.decode("utf-8"))
        except (UnicodeDecodeError, json.JSONDecodeError):
            log.error("Mensaje no JSON en %s", msg.topic)
            return
        try:
            self._handler(msg.topic, payload)
        except Exception:  # un mensaje malo no debe tumbar el servicio
            log.exception("Error procesando mensaje de %s", msg.topic)

    def publish(self, topic: str, payload: dict[str, Any], qos: int = 1, retain: bool = False) -> None:
        self.client.publish(topic, json.dumps(payload, ensure_ascii=False), qos=qos, retain=retain)

    def close(self) -> None:
        self.client.loop_stop()
        self.client.disconnect()

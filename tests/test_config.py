"""Coherencia entre la maqueta digital, el catálogo de tags y la geometría (guía 4.5 y 4.6)."""

import json
import struct

from gemelo.tags import catalog, config_dir


def nodes(n):
    yield n
    for h in n.get("hijos", []):
        yield from nodes(h)


def test_every_tag_belongs_to_an_element_of_the_maqueta_and_vice_versa():
    maq = json.loads((config_dir() / "maqueta.json").read_text(encoding="utf-8"))
    ids = {n["id"] for n in nodes(maq["raiz"])}
    in_maq = {t for n in nodes(maq["raiz"]) for t in n.get("tags", [])}
    cat = catalog()
    assert in_maq <= set(cat), in_maq - set(cat)
    for t, d in cat.items():
        assert d.elemento in ids, (t, d.elemento)
    by_element = {n["id"]: set(n.get("tags", [])) for n in nodes(maq["raiz"])}
    missing = [t for t, d in cat.items() if t not in by_element[d.elemento]]
    assert not missing, missing  # y cada tag del catálogo aparece en la lista de su elemento


def test_glb_has_a_node_per_bar_and_disc():
    glb = (config_dir().parent / "assets" / "estacion.glb").read_bytes()
    magic, version, total = struct.unpack("<III", glb[:12])
    assert magic == 0x46546C67 and version == 2 and total == len(glb)
    n = struct.unpack("<I", glb[12:16])[0]
    names = {x["name"] for x in json.loads(glb[20:20 + n])["nodes"]}
    maq = json.loads((config_dir() / "maqueta.json").read_text(encoding="utf-8"))
    geo = {n["geometria"]["nodo"] for n in nodes(maq["raiz"]) if "geometria" in n}
    assert geo <= names, geo - names


def test_bus_uses_tls_only_when_configured(monkeypatch):
    from gemelo import bus

    monkeypatch.delenv("MQTT_TLS_CA", raising=False)
    assert bus.settings()["tls_ca"] is None  # laboratorio: sin TLS, como hasta ahora
    monkeypatch.setenv("MQTT_TLS_CA", "/certs/ca.crt")
    monkeypatch.setenv("MQTT_PORT", "8883")
    assert bus.settings()["tls_ca"] == "/certs/ca.crt" and bus.settings()["port"] == 8883

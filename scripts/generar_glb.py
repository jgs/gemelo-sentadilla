"""Genera assets/estacion.glb: geometría de la barra y de los discos a partir de config/maqueta.json.

Sin dependencias: escribe glTF 2.0 binario a mano. Cada equipo de la maqueta es un nodo con el mismo
identificador (BAR1, D25, D20…), de modo que la geometría y la estructura comparten nombres (guía, 4.6).

    python scripts/generar_glb.py
"""

from __future__ import annotations

import json
import math
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COLORS = {"D25": (0.8, 0.1, 0.1), "D20": (0.1, 0.3, 0.8), "D15": (0.9, 0.8, 0.1), "D10": (0.1, 0.6, 0.2),
          "D5": (0.9, 0.9, 0.9), "D2_5": (0.15, 0.15, 0.15), "D1_25": (0.6, 0.6, 0.6), "BAR1": (0.75, 0.75, 0.78)}


def cylinder(radius: float, length: float, seg: int = 32) -> tuple[list[float], list[float], list[int]]:
    """Cilindro con eje X centrado en el origen: posiciones, normales e índices."""
    pos, nor, idx = [], [], []
    h = length / 2
    for x, n in ((-h, -1.0), (h, 1.0)):  # tapas
        c = len(pos) // 3
        pos += [x, 0, 0]; nor += [n, 0, 0]
        for i in range(seg):
            a = 2 * math.pi * i / seg
            pos += [x, radius * math.cos(a), radius * math.sin(a)]; nor += [n, 0, 0]
        for i in range(seg):
            j = (i + 1) % seg
            idx += [c, c + 1 + i, c + 1 + j] if n > 0 else [c, c + 1 + j, c + 1 + i]
    s = len(pos) // 3  # lateral
    for i in range(seg):
        a = 2 * math.pi * i / seg
        cy, cz = math.cos(a), math.sin(a)
        pos += [-h, radius * cy, radius * cz, h, radius * cy, radius * cz]; nor += [0, cy, cz, 0, cy, cz]
    for i in range(seg):
        j = (i + 1) % seg
        a, b, c, d = s + 2 * i, s + 2 * i + 1, s + 2 * j, s + 2 * j + 1
        idx += [a, c, b, b, c, d]
    return pos, nor, idx


def main() -> None:
    maq = json.loads((ROOT / "config" / "maqueta.json").read_text(encoding="utf-8"))
    nodes_def = []
    bar = next(n for n in maq["raiz"]["hijos"] if n["id"] == "EST1.BAR1")
    nodes_def.append(("BAR1", 0.014, bar["atributos"]["longitud_m"], [0.0, 0.0, 0.0]))
    discs = next(n for n in maq["raiz"]["hijos"] if n["id"] == "EST1.DSC")["hijos"]
    x = 0.45  # primer disco junto al collarín
    for d in discs:  # de mayor a menor, un disco por lado
        nid = d["id"].split(".")[-1]
        r = d["atributos"]["diametro_mm"] / 2000
        w = 0.02 + 0.0015 * d["atributos"]["masa_nominal_kg"]
        for side in (-1, 1):
            nodes_def.append((nid if side > 0 else nid + "_izq", r, w, [side * (x + w / 2), 0.0, 0.0]))
        x += w + 0.002

    buf = bytearray()
    accessors, views, meshes, nodes, materials = [], [], [], [], []
    mat_index: dict[str, int] = {}
    for name, r, length, t in nodes_def:
        base = name.replace("_izq", "")
        if base not in mat_index:
            mat_index[base] = len(materials)
            materials.append({"name": base, "pbrMetallicRoughness": {"baseColorFactor": [*COLORS.get(base, (0.5, 0.5, 0.5)), 1],
                                                                     "metallicFactor": 0.3, "roughnessFactor": 0.6}})
        pos, nor, idx = cylinder(r, length)
        acc = []
        for data, fmt, target, typ, ctype in ((pos, "f", 34962, "VEC3", 5126), (nor, "f", 34962, "VEC3", 5126),
                                              (idx, "I", 34963, "SCALAR", 5125)):
            while len(buf) % 4:
                buf.append(0)
            off = len(buf)
            buf += struct.pack(f"<{len(data)}{fmt}", *data)
            views.append({"buffer": 0, "byteOffset": off, "byteLength": len(buf) - off, "target": target})
            a = {"bufferView": len(views) - 1, "componentType": ctype, "count": len(data) // (3 if typ == "VEC3" else 1),
                 "type": typ}
            if data is pos:
                a["min"] = [min(pos[i::3]) for i in range(3)]
                a["max"] = [max(pos[i::3]) for i in range(3)]
            accessors.append(a)
            acc.append(len(accessors) - 1)
        meshes.append({"name": name, "primitives": [{"attributes": {"POSITION": acc[0], "NORMAL": acc[1]},
                                                     "indices": acc[2], "material": mat_index[base]}]})
        nodes.append({"name": name, "mesh": len(meshes) - 1, "translation": t})
    gltf = {"asset": {"version": "2.0", "generator": "gemelo-sentadilla/scripts/generar_glb.py"},
            "scene": 0, "scenes": [{"name": "EST1", "nodes": list(range(len(nodes)))}], "nodes": nodes,
            "meshes": meshes, "materials": materials, "accessors": accessors, "bufferViews": views,
            "buffers": [{"byteLength": len(buf)}]}
    js = json.dumps(gltf, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    while len(buf) % 4:
        buf.append(0)
    out = ROOT / "assets" / "estacion.glb"
    out.parent.mkdir(exist_ok=True)
    total = 12 + 8 + len(js) + 8 + len(buf)
    out.write_bytes(struct.pack("<III", 0x46546C67, 2, total) + struct.pack("<II", len(js), 0x4E4F534A) + js
                    + struct.pack("<II", len(buf), 0x004E4942) + bytes(buf))
    print(f"{out} · {len(nodes)} nodos · {total / 1024:.0f} kB")


if __name__ == "__main__":
    main()

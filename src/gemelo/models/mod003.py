"""MOD-003 · Diagnóstico por reglas ligado a modos de fallo (FMECA simplificado).

Cada regla relaciona un modo de fallo con las señales que lo delatan. Severidad: ``aviso`` (sale del rango
nominal) o ``alarma`` (sale del rango seguro o el dato no es fiable).

| Modo           | Señal                              | Aviso                     | Alarma                 |
| -------------- | ---------------------------------- | ------------------------- | ---------------------- |
| REP_LENTA      | BAR1.rep.vmean                     | < MVT + 0,11 m/s          | < MVT + 0,06 m/s       |
| VL_EXCESIVA    | BAR1.set.vloss                     | > 20 %                    | > 30 %                 |
| DESVIO         | BAR1.rep.xdev                      | > media + 3 cm            | > media + 6 cm         |
| DOLOR          | ATL1.set.pain                      | —                         | = 1                    |
| DATO_NO_VALIDO | Q y K de cualquier tag             | —                         | Q ≠ 0 o K ≠ 0          |

v0.3: el margen de la alarma de REP_LENTA (0,06 m/s sobre la MVT) se eligió con los 23 atletas de desarrollo
(``scripts/validar_mod003.py --elegir``); con la alarma en la MVT solo saltaba en la mitad de las repeticiones a
una o ninguna del fallo. El aviso sigue 0,05 m/s por encima de la alarma.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

MODEL_ID = "MOD-003"
VERSION = "0.3"

VL_WARN, VL_ALARM = 20.0, 30.0
SLOW_MARGIN = 0.05  # banda de aviso por encima del umbral de alarma
ALARM_MARGIN = 0.06  # alarma por debajo de MVT + 0,06 m/s (elegido en los atletas de desarrollo)
XDEV_WARN, XDEV_ALARM = 0.03, 0.06


@dataclass
class Finding:
    mode: str
    severity: str  # aviso | alarma
    message: str
    evidence: dict

    def to_dict(self) -> dict:
        return asdict(self)


CAUSES = {1: "sensor sin muestras", 10: "sin inicializar", 20: "marcador perdido", 30: "valor por encima del rango",
          40: "valor por debajo del rango", 50: "medida incoherente", 60: "entrada manual sin confirmar"}


def cause(q: int, k: int) -> str:
    """Causa legible de un dato no fiable a partir de sus códigos Q y K (catálogo de tags)."""
    return CAUSES.get(k) if k else CAUSES[1] if q else "dato correcto"


def check_rep(tags: dict[str, dict], mvt: float, xdev_mean: float | None = None) -> list[Finding]:
    out: list[Finding] = []
    bad = [t for t, tg in tags.items() if tg.get("q", 0) != 0 or tg.get("k", 0) != 0]
    if bad:
        why = cause(tags[bad[0]].get("q", 0), tags[bad[0]].get("k", 0))
        out.append(Finding("DATO_NO_VALIDO", "alarma", f"Repetición con dato no fiable ({why}); no se usa para aprender ni recomendar",
                           {t: {"q": tags[t]["q"], "k": tags[t]["k"]} for t in bad}))
        return out
    v = tags.get("BAR1.rep.vmean", {}).get("v")
    if v is not None:
        alarm = mvt + ALARM_MARGIN
        if v < alarm:
            out.append(Finding("REP_LENTA", "alarma", f"Repetición a {v:.2f} m/s: muy cerca del fallo (alarma por debajo de {alarm:.2f}; umbral mínimo {mvt:.2f})".replace(".", ","),
                               {"vmean": v, "mvt": mvt, "alarma": alarm}))
        elif v < alarm + SLOW_MARGIN:
            out.append(Finding("REP_LENTA", "aviso", f"Repetición a {v:.2f} m/s: acercándose al fallo (aviso por debajo de {alarm + SLOW_MARGIN:.2f})".replace(".", ","),
                               {"vmean": v, "mvt": mvt, "aviso": alarm + SLOW_MARGIN}))
    x = tags.get("BAR1.rep.xdev", {}).get("v")
    if x is not None and xdev_mean is not None:
        if x > xdev_mean + XDEV_ALARM:
            out.append(Finding("DESVIO", "alarma", f"Desvío horizontal de {100 * x:.0f} cm, muy por encima de lo habitual",
                               {"xdev": x, "media": xdev_mean}))
        elif x > xdev_mean + XDEV_WARN:
            out.append(Finding("DESVIO", "aviso", f"Desvío horizontal de {100 * x:.0f} cm, por encima de lo habitual",
                               {"xdev": x, "media": xdev_mean}))
    return out


def check_set(vloss: dict | None, pain: int | None, bad_reps: list[int] | None = None) -> list[Finding]:
    """``bad_reps``: números de las repeticiones de la serie con dato no fiable, para decir cuáles en el aviso."""
    out: list[Finding] = []
    if pain:
        out.append(Finding("DOLOR", "alarma", "El atleta ha marcado dolor: no se recomienda subir carga", {"pain": pain}))
    if vloss is not None:
        if vloss.get("q", 0) != 0 or vloss.get("k", 0) != 0:
            which = (" en la repetición " if len(bad_reps or []) == 1 else " en las repeticiones ") + ", ".join(map(str, bad_reps)) if bad_reps else ""
            out.append(Finding("DATO_NO_VALIDO", "alarma",
                               f"Serie con datos no fiables{which} ({cause(vloss['q'], vloss['k'])}): no se usa para subir carga",
                               {"q": vloss["q"], "k": vloss["k"], "reps": bad_reps or []}))
        elif vloss["v"] > VL_ALARM:
            out.append(Finding("VL_EXCESIVA", "alarma", f"Pérdida de velocidad del {vloss['v']:.0f} %", {"vloss": vloss["v"]}))
        elif vloss["v"] > VL_WARN:
            out.append(Finding("VL_EXCESIVA", "aviso", f"Pérdida de velocidad del {vloss['v']:.0f} %", {"vloss": vloss["v"]}))
    return out

"""MOD-003 · Diagnóstico por reglas ligado a modos de fallo (FMECA simplificado).

Cada regla relaciona un modo de fallo con las señales que lo delatan. Severidad: ``aviso`` (sale del rango
nominal) o ``alarma`` (sale del rango seguro o el dato no es fiable).

| Modo           | Señal                              | Aviso                     | Alarma                 |
| -------------- | ---------------------------------- | ------------------------- | ---------------------- |
| REP_LENTA      | BAR1.rep.vmean                     | < MVT + 0,05 m/s          | < MVT                  |
| VL_EXCESIVA    | BAR1.set.vloss                     | > 20 %                    | > 30 %                 |
| DESVIO         | BAR1.rep.xdev                      | > media + 3 cm            | > media + 6 cm         |
| DOLOR          | ATL1.set.pain                      | —                         | = 1                    |
| DATO_NO_VALIDO | Q y K de cualquier tag             | —                         | Q ≠ 0 o K ≠ 0          |
"""

from __future__ import annotations

from dataclasses import asdict, dataclass

MODEL_ID = "MOD-003"
VERSION = "0.1"

VL_WARN, VL_ALARM = 20.0, 30.0
SLOW_MARGIN = 0.05
XDEV_WARN, XDEV_ALARM = 0.03, 0.06


@dataclass
class Finding:
    mode: str
    severity: str  # aviso | alarma
    message: str
    evidence: dict

    def to_dict(self) -> dict:
        return asdict(self)


def check_rep(tags: dict[str, dict], mvt: float, xdev_mean: float | None = None) -> list[Finding]:
    out: list[Finding] = []
    bad = [t for t, tg in tags.items() if tg.get("q", 0) != 0 or tg.get("k", 0) != 0]
    if bad:
        out.append(Finding("DATO_NO_VALIDO", "alarma", "Repetición con dato no fiable; no se usa para aprender ni recomendar",
                           {t: {"q": tags[t]["q"], "k": tags[t]["k"]} for t in bad}))
        return out
    v = tags.get("BAR1.rep.vmean", {}).get("v")
    if v is not None:
        if v < mvt:
            out.append(Finding("REP_LENTA", "alarma", f"Repetición a {v:.2f} m/s, por debajo del umbral mínimo ({mvt:.2f})".replace(".", ","),
                               {"vmean": v, "mvt": mvt}))
        elif v < mvt + SLOW_MARGIN:
            out.append(Finding("REP_LENTA", "aviso", f"Repetición a {v:.2f} m/s, cerca del umbral mínimo ({mvt:.2f})".replace(".", ","),
                               {"vmean": v, "mvt": mvt}))
    x = tags.get("BAR1.rep.xdev", {}).get("v")
    if x is not None and xdev_mean is not None:
        if x > xdev_mean + XDEV_ALARM:
            out.append(Finding("DESVIO", "alarma", f"Desvío horizontal de {100 * x:.0f} cm, muy por encima de lo habitual",
                               {"xdev": x, "media": xdev_mean}))
        elif x > xdev_mean + XDEV_WARN:
            out.append(Finding("DESVIO", "aviso", f"Desvío horizontal de {100 * x:.0f} cm, por encima de lo habitual",
                               {"xdev": x, "media": xdev_mean}))
    return out


def check_set(vloss: dict | None, pain: int | None) -> list[Finding]:
    out: list[Finding] = []
    if pain:
        out.append(Finding("DOLOR", "alarma", "El atleta ha marcado dolor: no se recomienda subir carga", {"pain": pain}))
    if vloss is not None:
        if vloss.get("q", 0) != 0 or vloss.get("k", 0) != 0:
            out.append(Finding("DATO_NO_VALIDO", "alarma", "Serie con datos no fiables", {"q": vloss["q"], "k": vloss["k"]}))
        elif vloss["v"] > VL_ALARM:
            out.append(Finding("VL_EXCESIVA", "alarma", f"Pérdida de velocidad del {vloss['v']:.0f} %", {"vloss": vloss["v"]}))
        elif vloss["v"] > VL_WARN:
            out.append(Finding("VL_EXCESIVA", "aviso", f"Pérdida de velocidad del {vloss['v']:.0f} %", {"vloss": vloss["v"]}))
    return out

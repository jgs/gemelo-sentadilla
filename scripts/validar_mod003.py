"""Validación independiente de la regla REP_LENTA de MOD-003 con el día 2 del conjunto público.

    python scripts/validar_mod003.py --elegir   # 1) elige el margen de la alarma SOLO con los atletas de desarrollo
    python scripts/validar_mod003.py            # 2) evalúa la regla de mod003.py (y la v0.2) en los de prueba

Necesita data/publico/Dataset.xlsx.

Protocolo (el mismo que ``gemelo.calibrate``): la MVT de cada atleta sale de su día 1 (``data/models/athletes``);
las reglas se evalúan, repetición a repetición y tal como las aplica el gemelo, sobre su día 2, que no se usó
para calibrar. Las métricas declaradas se dan en los 23 atletas de prueba; los de desarrollo se muestran aparte.

Métricas:

- Sensibilidad: repeticiones con RIR real ≤ 1 en las que salta la alarma (velocidad < MVT).
- Falsas alarmas: repeticiones con RIR real ≥ 3 en las que salta la alarma.
- Antelación: en cada serie, RIR real de la primera repetición con aviso o alarma, es decir, cuántas
  repeticiones más pudo hacer el atleta después del primer aviso (0 = avisa en la última repetición completada).

Elección del margen (v0.3): se prueba la alarma en MVT + d, con d de 0 a 0,12 m/s, solo en los atletas de
desarrollo. Criterio fijado antes de mirar los de prueba: la d más pequeña que cumple los dos objetivos
(sensibilidad ≥ 80 % y falsas alarmas ≤ 10 %) y, entre las que cumplen, la de mayor holgura en el peor de los dos.

Escribe ``data/models/validation_mod003.json``.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from gemelo import dataset  # noqa: E402
from gemelo.models import mod003  # noqa: E402

MODELS = ROOT / "data" / "models"


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (100 * (c - h), 100 * (c + h))


def severity(v: float, mvt: float, alarm_margin: float | None = None) -> str | None:
    """Severidad de REP_LENTA. Sin ``alarm_margin``, la de ``mod003.py``; con él, la regla con ese margen."""
    if alarm_margin is None:
        f = mod003.check_rep({"BAR1.rep.vmean": {"v": v, "q": 0, "k": 0}}, mvt)
        return next((x.severity for x in f if x.mode == "REP_LENTA"), None)
    return "alarma" if v < mvt + alarm_margin else "aviso" if v < mvt + alarm_margin + mod003.SLOW_MARGIN else None


def evaluate(athletes: list[str], days: dict, alarm_margin: float | None = None) -> dict:
    reps, sets = [], []
    for a in athletes:
        mvt = json.loads((MODELS / "athletes" / f"{a}.json").read_text(encoding="utf-8"))["mod002"]["mvt"]
        for s in days[a][2].sets:
            sev = [severity(r.mv, mvt, alarm_margin) for r in s.reps]
            for r, sv in zip(s.reps, sev):
                reps.append((r.rir, sv))
            first_any = next((r.rir for r, sv in zip(s.reps, sev) if sv), None)
            first_alarm = next((r.rir for r, sv in zip(s.reps, sev) if sv == "alarma"), None)
            sets.append({"athlete": a, "pct": s.pct, "n": s.n_reps, "lead_any": first_any, "lead_alarm": first_alarm})

    def rate(cond, hit):
        sel = [sv for rir, sv in reps if cond(rir)]
        k = sum(1 for sv in sel if hit(sv))
        lo, hi = wilson(k, len(sel))
        return {"k": k, "n": len(sel), "pct": 100 * k / len(sel), "ic95": [lo, hi]}

    out = {
        "n_athletes": len(athletes), "n_sets": len(sets), "n_reps": len(reps),
        "alarm_sens_rir_le1": rate(lambda r: r <= 1, lambda sv: sv == "alarma"),
        "alarm_fa_rir_ge3": rate(lambda r: r >= 3, lambda sv: sv == "alarma"),
        "any_sens_rir_le1": rate(lambda r: r <= 1, lambda sv: sv is not None),
        "any_fa_rir_ge3": rate(lambda r: r >= 3, lambda sv: sv is not None),
        "alarm_at_rir0": rate(lambda r: r == 0, lambda sv: sv == "alarma"),
    }
    for key in ("lead_any", "lead_alarm"):
        leads = [s[key] for s in sets if s[key] is not None]
        out[key] = {
            "sets_with_alert": len(leads), "sets_without": len(sets) - len(leads),
            "mean": float(np.mean(leads)) if leads else None, "median": float(np.median(leads)) if leads else None,
            "ge1_pct": 100 * sum(1 for x in leads if x >= 1) / len(sets),
            "ge4_pct": 100 * sum(1 for x in leads if x >= 4) / len(sets),
            "hist": {str(k): leads.count(k) for k in sorted(set(leads))},
        }
    by_load = {}
    for pct in (0.9, 0.8, 0.7):
        sub = [s for s in sets if abs(s["pct"] - pct) < 0.03]
        la = [s["lead_any"] for s in sub if s["lead_any"] is not None]
        lal = [s["lead_alarm"] for s in sub if s["lead_alarm"] is not None]
        by_load[f"{round(pct * 100)}"] = {"sets": len(sub), "with_alert": len(la), "lead_any_median": float(np.median(la)) if la else None,
                                          "with_alarm": len(lal), "lead_alarm_median": float(np.median(lal)) if lal else None}
    out["by_load"] = by_load
    out["sets"] = sets
    return out


GRID = [round(0.01 * i, 2) for i in range(13)]


def choose(dev: list[str], days: dict) -> tuple[float, list[dict]]:
    rows = []
    for d in GRID:
        r = evaluate(dev, days, d)
        rows.append({"margin": d, "sens": r["alarm_sens_rir_le1"]["pct"], "fa": r["alarm_fa_rir_ge3"]["pct"]})
    ok = [r for r in rows if r["sens"] >= 80 and r["fa"] <= 10]
    best = max(ok, key=lambda r: min(r["sens"] - 80, 10 - r["fa"]))
    return best["margin"], rows


def main() -> None:
    days = dataset.by_athlete(dataset.load())
    val = json.loads((MODELS / "validation.json").read_text(encoding="utf-8"))
    if "--elegir" in sys.argv:  # solo atletas de desarrollo
        margin, rows = choose(val["dev_athletes"], days)
        for r in rows:
            print(f"  MVT + {r['margin']:.2f}: sensibilidad {r['sens']:.1f} %, falsas alarmas {r['fa']:.1f} %")
        print(f"Elegido: alarma por debajo de MVT + {margin:.2f} m/s (en mod003.ALARM_MARGIN = {mod003.ALARM_MARGIN})")
        return
    margin, rows = choose(val["dev_athletes"], days)
    assert abs(margin - mod003.ALARM_MARGIN) < 1e-9, "mod003.ALARM_MARGIN no es el elegido en desarrollo"
    res = {"dataset_sha256": dataset.SHA256, "version": mod003.VERSION,
           "rule": {"alarma": f"vmean < MVT + {mod003.ALARM_MARGIN} m/s",
                    "aviso": f"vmean < MVT + {mod003.ALARM_MARGIN + mod003.SLOW_MARGIN:.2f} m/s"},
           "target": {"sens_pct": 80, "fa_pct": 10}, "dev_grid": rows,
           "test": evaluate(val["test_athletes"], days), "dev": evaluate(val["dev_athletes"], days),
           "v0_2": {"rule": {"alarma": "vmean < MVT", "aviso": "vmean < MVT + 0,05 m/s"},
                    "test": evaluate(val["test_athletes"], days, 0.0), "dev": evaluate(val["dev_athletes"], days, 0.0)}}
    (MODELS / "validation_mod003.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    for name, r in (("test v0.3", res["test"]), ("dev v0.3", res["dev"]),
                    ("test v0.2", res["v0_2"]["test"]), ("dev v0.2", res["v0_2"]["dev"])):
        print(f"\n== {name}: {r['n_athletes']} atletas, {r['n_sets']} series, {r['n_reps']} repeticiones")
        for k in ("alarm_sens_rir_le1", "alarm_fa_rir_ge3", "any_sens_rir_le1", "any_fa_rir_ge3", "alarm_at_rir0"):
            m = r[k]
            print(f"  {k:20s} {m['k']}/{m['n']} = {m['pct']:.1f} % (IC95 {m['ic95'][0]:.0f}–{m['ic95'][1]:.0f})")
        for k in ("lead_any", "lead_alarm"):
            print(f"  {k}: {r[k]}")
        print(f"  por carga: {r['by_load']}")


if __name__ == "__main__":
    main()

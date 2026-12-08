"""Validación independiente de la regla REP_LENTA de MOD-003 con el día 2 del conjunto público.

    python scripts/validar_mod003.py            # necesita data/publico/Dataset.xlsx

Protocolo (el mismo que ``gemelo.calibrate``): la MVT de cada atleta sale de su día 1 (``data/models/athletes``);
las reglas se evalúan, repetición a repetición y tal como las aplica el gemelo, sobre su día 2, que no se usó
para calibrar. Las métricas declaradas se dan en los 23 atletas de prueba; los de desarrollo se muestran aparte.

Métricas:

- Sensibilidad: repeticiones con RIR real ≤ 1 en las que salta la alarma (velocidad < MVT).
- Falsas alarmas: repeticiones con RIR real ≥ 3 en las que salta la alarma.
- Antelación: en cada serie, RIR real de la primera repetición con aviso o alarma, es decir, cuántas
  repeticiones más pudo hacer el atleta después del primer aviso (0 = avisa en la última repetición completada).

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


def severity(v: float, mvt: float) -> str | None:
    f = mod003.check_rep({"BAR1.rep.vmean": {"v": v, "q": 0, "k": 0}}, mvt)
    return next((x.severity for x in f if x.mode == "REP_LENTA"), None)


def evaluate(athletes: list[str], days: dict) -> dict:
    reps, sets = [], []
    for a in athletes:
        mvt = json.loads((MODELS / "athletes" / f"{a}.json").read_text(encoding="utf-8"))["mod002"]["mvt"]
        for s in days[a][2].sets:
            sev = [severity(r.mv, mvt) for r in s.reps]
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


def main() -> None:
    days = dataset.by_athlete(dataset.load())
    val = json.loads((MODELS / "validation.json").read_text(encoding="utf-8"))
    res = {"dataset_sha256": dataset.SHA256, "rule": {"aviso": "vmean < MVT + 0,05 m/s", "alarma": "vmean < MVT"},
           "target": {"sens_pct": 80, "fa_pct": 10},
           "test": evaluate(val["test_athletes"], days), "dev": evaluate(val["dev_athletes"], days)}
    (MODELS / "validation_mod003.json").write_text(json.dumps(res, indent=2, ensure_ascii=False), encoding="utf-8")
    for name in ("test", "dev"):
        r = res[name]
        print(f"\n== {name}: {r['n_athletes']} atletas, {r['n_sets']} series, {r['n_reps']} repeticiones")
        for k in ("alarm_sens_rir_le1", "alarm_fa_rir_ge3", "any_sens_rir_le1", "any_fa_rir_ge3", "alarm_at_rir0"):
            m = r[k]
            print(f"  {k:20s} {m['k']}/{m['n']} = {m['pct']:.1f} % (IC95 {m['ic95'][0]:.0f}–{m['ic95'][1]:.0f})")
        for k in ("lead_any", "lead_alarm"):
            print(f"  {k}: {r[k]}")
        print(f"  por carga: {r['by_load']}")


if __name__ == "__main__":
    main()

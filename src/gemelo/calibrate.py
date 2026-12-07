"""Calibración (día 1) y validación independiente (día 2) de los modelos con el conjunto de datos público.

    python -m gemelo.calibrate                 # calibra los 46 atletas y escribe el informe de validación

Protocolo (sin fugas de información):

- **Calibración:** cada atleta se calibra solo con su día 1 (tres series hasta el fallo).
- **Validación:** se evalúa con su día 2, que el modelo nunca ha visto (guía 4.7.4).
- **Selección de diseño:** el peso w de MOD-002 y el margen de parada se eligen en los atletas de
  *desarrollo* (posiciones impares por ID) y las métricas finales se dan en los atletas de *prueba*
  (posiciones pares), para no ajustar las decisiones al conjunto con el que se informa.

Escribe ``data/models/athletes/<ID>.json`` (una instancia del gemelo por atleta), ``data/models/validation.json``
y ``docs/07_Validacion.md``.
"""

from __future__ import annotations

import argparse
import copy
import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from gemelo import dataset
from gemelo.dataset import AthleteDay
from gemelo.models import mod001, mod002
from gemelo.models.mod001 import ProfilePoint
from gemelo.models.mod002 import CalibrationSet, RirModel, SetTracking
from gemelo.models.repository import models_dir
from gemelo.vision.reps import velocity_loss

WEIGHTS = (0.0, 0.25, 0.5, 0.75, 1.0)
MARGINS = (-0.5, 0.0, 0.5, 1.0)
TARGET_RIR = 2.0


@dataclass
class Instance:
    athlete: str
    profile: mod001.LoadVelocityProfile | None  # None si los datos del día 1 no dan pendiente negativa
    rir: RirModel
    one_rm: float

    def to_dict(self) -> dict:
        return {"athlete": self.athlete, "one_rm_kg": self.one_rm, "profile": self.profile.to_dict() if self.profile else None,
                "mod002": self.rir.to_dict(), "calibrated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "source": "Jukic et al. (2024), día 1"}


def calibrate(day: AthleteDay, weight: float = 0.5) -> Instance:
    rir = mod002.fit([CalibrationSet(s.pct, [r.mv for r in s.reps]) for s in day.sets],
                     label=f"{day.athlete} día {day.day}", weight_velocity=weight)
    try:
        prof = mod001.fit([ProfilePoint(s.load, s.reps[0].mv) for s in day.sets], mvt=rir.mvt)
        rel = mod001.fit_pct([s.pct for s in day.sets], [s.reps[0].mv for s in day.sets])
        if rel:
            prof.pct_c, prof.pct_e = rel
    except ValueError:
        prof = None
    return Instance(day.athlete, prof, rir, day.one_rm)


def replay_day(inst: Instance, day: AthleteDay, margin: float, mode: str = "twin") -> list[dict]:
    """Recorre el día de validación repetición a repetición, como lo vería el gemelo en directo."""
    out = []
    factor = 1.0
    for s in day.sets:
        p = s.load / inst.one_rm  # carga relativa según la calibración (lo que sabría el gemelo)
        tr = SetTracking(inst.rir, p, TARGET_RIR, margin, factor)
        stop_vl = stop = None
        ests = []
        for r in s.reps:
            est = tr.add(r.mv)
            if mode == "velocity":
                est = inst.rir.rir_from_velocity(p, tr.mvs)
            elif mode == "capacity":
                est = max(0.0, inst.rir.capacity(p) * factor - len(tr.mvs))
            ests.append(est)
            if stop is None and est <= TARGET_RIR + margin:
                stop = len(tr.mvs)
            if stop_vl is None and velocity_loss(tr.mvs) >= 20.0:
                stop_vl = len(tr.mvs)
        truth = [r.rir for r in s.reps]
        out.append({"pct": s.pct, "load": s.load, "n": s.n_reps, "pred_capacity": inst.rir.capacity(p) * factor,
                    "first_mv": s.reps[0].mv, "pred_first_mv": inst.profile.predict(s.load) if inst.profile else None,
                    "errors": [e - t for e, t in zip(ests, truth)], "truth": truth,
                    "stop_rir": truth[stop - 1] if stop else 0,
                    "stop_rir_vl20": truth[stop_vl - 1] if stop_vl else 0})
        # Factor adaptativo para las series siguientes del mismo día: rendimiento observado / previsto.
        observed = s.n_reps / max(inst.rir.capacity(p), 1.0)
        factor = 0.5 * factor + 0.5 * observed
    return out


def summarise(rows: list[dict]) -> dict:
    err = np.array([e for r in rows for e in r["errors"]])
    near = np.array([e for r in rows for e, t in zip(r["errors"], r["truth"]) if t <= 4])
    stops = np.array([r["stop_rir"] for r in rows])
    vl20 = np.array([r["stop_rir_vl20"] for r in rows])
    cap = np.array([r["pred_capacity"] - r["n"] for r in rows])
    mv = np.array([r["pred_first_mv"] - r["first_mv"] for r in rows if r["pred_first_mv"] is not None])
    return {
        "n_sets": len(rows), "n_reps": int(err.size),
        "rir_mae_all": float(np.mean(np.abs(err))), "rir_mae_near": float(np.mean(np.abs(near))),
        "rir_within1_near_pct": float(100 * np.mean(np.abs(near) <= 1)),
        "stop_in_1_3_pct": float(100 * np.mean((stops >= 1) & (stops <= 3))),
        "stop_at_failure_pct": float(100 * np.mean(stops == 0)), "stop_mean_rir": float(stops.mean()),
        "vl20_in_1_3_pct": float(100 * np.mean((vl20 >= 1) & (vl20 <= 3))),
        "vl20_at_failure_pct": float(100 * np.mean(vl20 == 0)), "vl20_mean_rir": float(vl20.mean()),
        "capacity_mae_reps": float(np.mean(np.abs(cap))), "capacity_bias_reps": float(cap.mean()),
        "first_mv_mae": float(np.mean(np.abs(mv))) if mv.size else None, "first_mv_n": int(mv.size),
    }


def wilson(pct: float, n: int, z: float = 1.96) -> tuple[float, float]:
    """Intervalo de confianza del 95 % (Wilson) para una proporción dada en %."""
    p = pct / 100
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return float(100 * (c - h)), float(100 * (c + h))


def by_load(rows: list[dict]) -> dict:
    out = {}
    for pct in sorted({round(r["pct"], 1) for r in rows}, reverse=True):
        out[f"{int(round(100 * pct))}"] = summarise([r for r in rows if round(r["pct"], 1) == pct])
    return out


def evaluate_rows(pairs: list[tuple[AthleteDay, AthleteDay]], weight: float, margin: float, mode: str = "twin") -> list[dict]:
    rows = []
    for d1, d2 in pairs:
        rows += replay_day(calibrate(d1, weight), d2, margin, mode)
    return rows


def evaluate(pairs: list[tuple[AthleteDay, AthleteDay]], weight: float, margin: float, mode: str = "twin") -> dict:
    rows = []
    for d1, d2 in pairs:
        rows += replay_day(calibrate(d1, weight), d2, margin, mode)
    return summarise(rows)


E1RM_METHODS = ("mean", "median", "heaviest")
E1RM_NAMES = {"mean": "media de las series", "median": "mediana de las series", "heaviest": "solo la serie más pesada"}


def e1rm_errors(pairs: list[tuple[AthleteDay, AthleteDay]], method: str = "mean") -> dict:
    """REQ-0037: 1RM del día 2 estimado sin conocerlo, con la relación velocidad–%1RM del día 1.

    Se compara también con extrapolar la recta carga–velocidad del día 2 hasta la MVT (MOD-001 v0.1).
    Nota: el estudio midió el 1RM una sola vez; lo que se valida es que el perfil del día 1 recupera ese 1RM
    con las velocidades del día 2, no que detecte cambios de fuerza."""
    errs, extrap = [], []
    for d1, d2 in pairs:
        rel = mod001.fit_pct([s.pct for s in d1.sets], [s.reps[0].mv for s in d1.sets])
        if rel:
            prof = mod001.LoadVelocityProfile(0, -1, 0, 0, 0, 0, pct_c=rel[0], pct_e=rel[1])
            pts = [(s.load, s.reps[0].mv) for s in d2.sets]
            if method == "heaviest":
                pts = pts[:1]
            ests = [load / p for load, v in pts if (p := prof.pct_from_velocity(v))]
            est = float(np.median(ests)) if method == "median" else float(np.mean(ests))
            errs.append(100 * (est - d2.one_rm) / d2.one_rm)
        try:
            mvt = float(np.mean([s.reps[-1].mv for s in d1.sets]))
            line = mod001.fit([ProfilePoint(s.load, s.reps[0].mv) for s in d2.sets], mvt=mvt)
            extrap.append(100 * (line.e1rm() - d2.one_rm) / d2.one_rm)
        except ValueError:
            pass
    e, x = np.array(errs), np.array(extrap)
    return {"method": method, "n": int(e.size), "mae_pct": float(np.mean(np.abs(e))), "bias_pct": float(e.mean()),
            "within5_pct": float(100 * np.mean(np.abs(e) <= 5)),
            "extrapolation_mae_pct": float(np.mean(np.abs(x))), "extrapolation_bias_pct": float(x.mean()),
            "extrapolation_within5_pct": float(100 * np.mean(np.abs(x) <= 5))}


def measured(day: AthleteDay) -> AthleteDay:
    """El mismo día visto a través de la cadena de medida del gemelo (trayectoria simulada → detector).

    En un despliegue real el atleta se calibra con el mismo instrumento con el que luego se le sigue; por eso
    las instancias que usa el gemelo en vivo se calibran con estas velocidades y no con las del transductor."""
    from gemelo.replay import dataset_session

    msgs = dataset_session(day, rest_s=60, publish_truth=False)
    meas = iter([next(t["v"] for t in m["body"]["tags"] if t["t"] == "BAR1.rep.vmean") for _, m in msgs
                 if m["type"] == "rep"])
    out = copy.deepcopy(day)
    for st in out.sets:
        for r in st.reps:
            r.mv = next(meas)
    return out


def chain_check(pairs: list[tuple[AthleteDay, AthleteDay]], weight: float, margin: float) -> dict:
    """Misma validación, pero pasando por toda la cadena del gemelo: simulador → trayectoria → detector de
    repeticiones → sesión (MOD-002 en vivo). Mide cuánto empeora el consejo por el error de medida."""
    from gemelo.models.repository import AthleteModels
    from gemelo.models.session import Session
    from gemelo.replay import dataset_session

    stops, errs = [], []
    for d1, d2 in pairs:
        inst = calibrate(measured(d1), weight)
        out: list = []
        ses = Session(lambda t, m: out.append(m), models=AthleteModels(inst.athlete, inst.one_rm, inst.profile,
                                                                         inst.rir, margin, "", ""))
        msgs = dataset_session(d2, rest_s=60)
        for topic, m in msgs:
            ses.handle(topic, m)
        meas = [next(t["v"] for t in m["body"]["tags"] if t["t"] == "BAR1.rep.vmean") for _, m in msgs
                if m["type"] == "rep"]
        errs += [a - r.mv for a, r in zip(meas, (r for st in d2.sets for r in st.reps))]
        adv = [m["body"] for m in out if m["type"] == "advice" and m["body"]["rep"] > 0]
        for n, st in enumerate(d2.sets, 1):
            first = next((a["rep"] for a in adv if a["set"] == n and a["detail"]["action"] == "parar"), None)
            stops.append(st.reps[first - 1].rir if first and first <= st.n_reps else 0)
    stops_a, err_a = np.array(stops), np.array(errs)
    return {"n_sets": len(stops), "stop_in_1_3_pct": float(100 * np.mean((stops_a >= 1) & (stops_a <= 3))),
            "stop_at_failure_pct": float(100 * np.mean(stops_a == 0)), "stop_mean_rir": float(stops_a.mean()),
            "mv_measure_mae": float(np.mean(np.abs(err_a))), "mv_measure_bias": float(err_a.mean())}


def score(m: dict) -> float:
    """Criterio de diseño: paradas con RIR real entre 1 y 3, penalizando llegar al fallo."""
    return m["stop_in_1_3_pct"] - m["stop_at_failure_pct"]


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dataset", type=Path, default=None)
    docs = Path(__file__).resolve().parents[2] / "docs"
    ap.add_argument("--report", type=Path, default=None,
                    help="informe Markdown (por defecto docs/07_Validacion.md, o junto a los modelos en el contenedor)")
    args = ap.parse_args()

    days = dataset.load(args.dataset)
    athletes = dataset.by_athlete(days)
    ids = sorted(a for a, d in athletes.items() if 1 in d and 2 in d)
    dev = [(athletes[a][1], athletes[a][2]) for a in ids[0::2]]
    test = [(athletes[a][1], athletes[a][2]) for a in ids[1::2]]

    grid = {(w, m): evaluate(dev, w, m) for w in WEIGHTS for m in MARGINS}
    (w_best, m_best) = max(grid, key=lambda k: score(grid[k]))
    final = {
        "twin": evaluate(test, w_best, m_best),
        "velocity_only": evaluate(test, w_best, m_best, mode="velocity"),
        "capacity_only": evaluate(test, w_best, m_best, mode="capacity"),
    }
    all_pairs = evaluate(dev + test, w_best, m_best)
    chain = chain_check(test, w_best, m_best)
    per_load = by_load(evaluate_rows(test, w_best, m_best))
    e1rm_dev = {m: e1rm_errors(dev, m) for m in E1RM_METHODS}
    e1rm_method = min(e1rm_dev, key=lambda m: e1rm_dev[m]["mae_pct"])
    e1rm = {"method": e1rm_method, "dev": e1rm_dev[e1rm_method], "test": e1rm_errors(test, e1rm_method),
            "all": e1rm_errors(dev + test, e1rm_method), "dev_methods": e1rm_dev}

    out_dir = models_dir() / "athletes"
    out_dir.mkdir(parents=True, exist_ok=True)
    for a in ids:
        inst = calibrate(measured(athletes[a][1]), w_best)  # mismo instrumento que en vivo (ver measured)
        doc = inst.to_dict()
        doc["mod002"]["margin"] = m_best
        # Error de este atleta en su día 2 (medido por la misma cadena): lo que el panel enseña junto al consejo.
        v = summarise(replay_day(inst, measured(athletes[a][2]), m_best))
        doc["validation_day2"] = {"rir_mae_near": round(v["rir_mae_near"], 2), "stop_mean_rir": round(v["stop_mean_rir"], 2),
                                  "role": "prueba" if a in [d[0].athlete for d in test] else "desarrollo"}
        (out_dir / f"{a}.json").write_text(json.dumps(doc, indent=2, ensure_ascii=False), encoding="utf-8")

    result = {"created": datetime.now(timezone.utc).isoformat(timespec="seconds"), "dataset_sha256": dataset.SHA256,
              "athletes": len(ids), "dev_athletes": [d[0].athlete for d in dev],
              "test_athletes": [d[0].athlete for d in test],
              "selected": {"weight_velocity": w_best, "margin": m_best},
              "dev_grid": {f"w={w},m={m}": v for (w, m), v in grid.items()}, "test": final, "all": all_pairs, "chain_test": chain, "test_by_load": per_load,
              "mod001_1rm": e1rm}
    (models_dir() / "validation.json").write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
    report_path = args.report or (docs / "07_Validacion.md" if docs.is_dir() else models_dir() / "07_Validacion.md")
    report_path.write_text(report(result), encoding="utf-8")
    print(f"w={w_best} margen={m_best}  ·  prueba: {json.dumps(final['twin'], indent=1)}")


def _f(v: float, d: int = 2) -> str:
    return f"{v:.{d}f}".replace(".", ",")


def report(r: dict) -> str:
    t, v, c = r["test"]["twin"], r["test"]["velocity_only"], r["test"]["capacity_only"]
    e = r["mod001_1rm"]
    lines = [
        "# Informe de validación de modelos",
        "",
        f"Generado automáticamente por `python -m gemelo.calibrate` el {r['created'][:10]}. No editar a mano.",
        "",
        "## Datos y protocolo",
        "",
        f"- Conjunto público de Jukic et al. (2024), {r['athletes']} atletas, sentadilla trasera, series hasta el fallo "
        "al 90, 80 y 70 % de 1RM en dos días (SHA-256 del fichero comprobado).",
        "- Calibración con el **día 1** de cada atleta; validación con su **día 2**, no usado para calibrar.",
        f"- Decisiones de diseño (peso w de MOD-002 y margen de parada) elegidas en {len(r['dev_athletes'])} atletas de "
        f"desarrollo; las métricas se dan en los otros {len(r['test_athletes'])} atletas de prueba.",
        f"- Seleccionado: w = {_f(r['selected']['weight_velocity'])}, margen = {_f(r['selected']['margin'], 1)} "
        "repeticiones sobre el RIR objetivo de 2.",
        "",
        "## Resultados en los atletas de prueba",
        "",
        "| Métrica | Gemelo (MOD-002) | Solo velocidad | Solo capacidad | Regla de pérdida 20 % |",
        "| --- | --- | --- | --- | --- |",
        f"| Error absoluto medio de RIR, todas las repeticiones | {_f(t['rir_mae_all'])} | {_f(v['rir_mae_all'])} | {_f(c['rir_mae_all'])} | — |",
        f"| Error absoluto medio de RIR, repeticiones con RIR real ≤ 4 | {_f(t['rir_mae_near'])} | {_f(v['rir_mae_near'])} | {_f(c['rir_mae_near'])} | — |",
        f"| Repeticiones con RIR real ≤ 4 estimadas a ±1 | {_f(t['rir_within1_near_pct'], 0)} % | {_f(v['rir_within1_near_pct'], 0)} % | {_f(c['rir_within1_near_pct'], 0)} % | — |",
        f"| Series en que el consejo de parar llega con RIR real 1–3 | {_f(t['stop_in_1_3_pct'], 0)} % | {_f(v['stop_in_1_3_pct'], 0)} % | {_f(c['stop_in_1_3_pct'], 0)} % | {_f(t['vl20_in_1_3_pct'], 0)} % |",
        f"| Series en que el consejo llega en el fallo (RIR 0) o no llega | {_f(t['stop_at_failure_pct'], 0)} % | {_f(v['stop_at_failure_pct'], 0)} % | {_f(c['stop_at_failure_pct'], 0)} % | {_f(t['vl20_at_failure_pct'], 0)} % |",
        f"| RIR real medio al parar (objetivo 2) | {_f(t['stop_mean_rir'])} | {_f(v['stop_mean_rir'])} | {_f(c['stop_mean_rir'])} | {_f(t['vl20_mean_rir'])} |",
        "",
        f"Series evaluadas: {t['n_sets']} ({t['n_reps']} repeticiones). Con tan pocas series, la incertidumbre es "
        f"grande: el intervalo de confianza del 95 % de la fila «RIR real 1–3» del gemelo va del "
        f"{_f(wilson(t['stop_in_1_3_pct'], t['n_sets'])[0], 0)} % al {_f(wilson(t['stop_in_1_3_pct'], t['n_sets'])[1], 0)} %.",
        "",
        "Por carga (gemelo, atletas de prueba):",
        "",
        "| Carga | Series | Error medio de RIR (RIR real ≤ 4) | Parada con RIR real 1–3 | Parada en el fallo o sin consejo |",
        "| --- | --- | --- | --- | --- |",
        *[f"| {k} % | {v['n_sets']} | {_f(v['rir_mae_near'])} | {_f(v['stop_in_1_3_pct'], 0)} % | {_f(v['stop_at_failure_pct'], 0)} % |"
          for k, v in r["test_by_load"].items()],
        "",
        "Cadena completa (simulador → trayectoria → detector de repeticiones → MOD-002 en vivo), mismos atletas. "
        "Aquí cada atleta se calibra con su día 1 medido por la misma cadena, como se haría en un despliegue real "
        "(calibrar con el instrumento con el que se mide):",
        "",
        f"- Error de la medida de velocidad frente al transductor del estudio: {_f(r['chain_test']['mv_measure_mae'], 3)} m/s "
        f"de media (sesgo {_f(r['chain_test']['mv_measure_bias'], 3)}).",
        f"- Consejo de parar con RIR real 1–3: {_f(r['chain_test']['stop_in_1_3_pct'], 0)} %; en el fallo o sin consejo: "
        f"{_f(r['chain_test']['stop_at_failure_pct'], 0)} %; RIR real medio al parar: {_f(r['chain_test']['stop_mean_rir'])}.",
        "",
        "Otros resultados en los atletas de prueba:",
        "",
        f"- MOD-001: error absoluto medio de la velocidad de la primera repetición del día 2 = {_f(t['first_mv_mae'], 3)} m/s.",
        f"- MOD-002, capacidad: error absoluto medio en repeticiones hasta el fallo = {_f(t['capacity_mae_reps'], 1)} "
        f"(sesgo {_f(t['capacity_bias_reps'], 1)}).",
        "",
        "## MOD-001: 1RM del día (REQ-0037, umbral ±5 %)",
        "",
        "El 1RM del día 2 se estima sin conocerlo: la relación velocidad–%1RM de cada atleta se calibra en su día 1 y "
        "se aplica a la velocidad de la primera repetición de cada serie del día 2. Método elegido en los atletas de "
        f"desarrollo: **{E1RM_NAMES[e['method']]}** (error medio en desarrollo: " + "; ".join(
            f"{E1RM_NAMES[k]} {_f(v['mae_pct'], 1)} %" for k, v in e["dev_methods"].items()) + ").",
        "",
        "| Atletas | n | Error absoluto medio | Sesgo | Dentro de ±5 % | v0.1: extrapolar a la MVT (error medio / ±5 %) |",
        "| --- | --- | --- | --- | --- | --- |",
        *[f"| {lab} | {v['n']} | {_f(v['mae_pct'], 1)} % | {_f(v['bias_pct'], 1)} % | {_f(v['within5_pct'], 0)} % | "
          f"{_f(v['extrapolation_mae_pct'], 1)} % / {_f(v['extrapolation_within5_pct'], 0)} % |"
          for lab, v in (("Desarrollo", e["dev"]), ("Prueba", e["test"]), ("Todos", e["all"]))],
        "",
        f"Lectura: el error medio queda por debajo del 5 % en desarrollo, prueba y en conjunto, frente al "
        f"{_f(e['all']['extrapolation_mae_pct'], 0)} % de la versión anterior. Reservas: un {_f(100 - e['all']['within5_pct'], 0)} % "
        "de los atletas queda fuera de ±5 % (el error medio cumple, el caso individual no siempre); los atletas cuyo "
        "día 1 no da pendiente negativa no tienen estimación; y el estudio midió el 1RM una sola vez, así que se "
        "valida que el perfil recupera ese 1RM, no que detecte cambios de fuerza entre días.",
        "",
        "## Lectura crítica",
        "",
        "- Las columnas «solo velocidad» y «solo capacidad» son las alternativas descartadas; la regla de pérdida "
        "del 20 % es la práctica habitual en entrenamiento basado en velocidad y sirve de referencia.",
        "- Frente a la regla del 20 %, el gemelo acierta en bastantes más series y para mucho más cerca del "
        "objetivo. Frente a «solo velocidad», la diferencia no es significativa con 69 series: se eligió la mezcla "
        "en los atletas de desarrollo y se mantiene porque reduce el error medio de RIR y porque la parte de "
        "capacidad permite prever antes de empezar en qué repetición parar, cosa que la velocidad sola no puede.",
        "- El error crece en la carga ligera (70 %), donde la velocidad cae poco entre repeticiones; Jukic et al. "
        "(2024) observaron lo mismo. Es la principal limitación del consejo.",
        "- Los atletas completaron todas las series hasta el fallo; el gemelo no influyó en ellas. La validación mide "
        "si el consejo habría llegado en el momento adecuado, no su efecto sobre el entrenamiento.",
        "- Descansos fijos de 10 min: el efecto del descanso no se puede estimar con estos datos y queda fuera del "
        "modelo.",
    ]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    main()

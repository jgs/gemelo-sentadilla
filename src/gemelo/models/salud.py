"""Salud de MOD-002: el gemelo vigila el error de su propio modelo mientras funciona (REQ-0067).

Cuando se conoce el RIR real de una serie (en la fase 1 lo publica el simulador en ``gd/est1/truth``; en uso
real, cuando el atleta lleva la serie hasta el fallo y las repeticiones en reserva se conocen a posteriori),
se compara con el RIR que el gemelo estimó en vivo, repetición a repetición. La métrica es la misma de la
validación: error absoluto medio con RIR real ≤ 4 (REQ-0032, límite 2).

Se acumula por atleta en una ventana de las últimas ``WINDOW`` series. Si el error supera el límite, el monitor
abre una incidencia «MOD-002 fuera de tolerancia»: es la señal para revalidar o recalibrar ese atleta según
el plan de sostenimiento (docs/10, §2). Si vuelve por debajo, se registra la recuperación.

El RIR real nunca entra en la estimación: solo se usa aquí, después de la serie, para vigilar el modelo.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

WINDOW = 3  # series
NEAR_RIR = 4  # como rir_mae_near en la validación
LIMIT = 2.0  # REQ-0032


@dataclass
class SetError:
    set: int
    n: int
    mae: float
    bias: float  # estimado − real (positivo: el gemelo cree que quedan más)


@dataclass
class ModelHealth:
    athlete: str | None = None
    window: deque = field(default_factory=lambda: deque(maxlen=WINDOW))
    out_of_tolerance: bool = False

    def reset(self, athlete: str | None) -> None:
        self.athlete = athlete
        self.window.clear()
        self.out_of_tolerance = False

    def on_truth(self, athlete: str | None, set_n: int, advice: list[dict], rir: list[int]) -> tuple[SetError | None, str | None]:
        """Añade una serie. Devuelve su error y, si cambia el estado, «fuera» o «dentro» (para la incidencia)."""
        if athlete != self.athlete:
            self.reset(athlete)
        pairs = [(a["rir_estimate"], rir[a["rep"] - 1]) for a in advice
                 if a.get("rep", 0) >= 1 and a["rep"] <= len(rir) and rir[a["rep"] - 1] <= NEAR_RIR]
        if not pairs:
            return None, None
        err = SetError(set_n, len(pairs), sum(abs(e - r) for e, r in pairs) / len(pairs),
                       sum(e - r for e, r in pairs) / len(pairs))
        self.window.append(err)
        mae = self.mae()
        change = None
        if mae is not None and mae > LIMIT and not self.out_of_tolerance:
            self.out_of_tolerance, change = True, "fuera"
        elif mae is not None and mae <= LIMIT and self.out_of_tolerance:
            self.out_of_tolerance, change = False, "dentro"
        return err, change

    def mae(self) -> float | None:
        n = sum(e.n for e in self.window)
        return sum(e.mae * e.n for e in self.window) / n if n else None

    def bias(self) -> float | None:
        n = sum(e.n for e in self.window)
        return sum(e.bias * e.n for e in self.window) / n if n else None

    def snapshot(self) -> dict:
        mae, bias = self.mae(), self.bias()
        return {"model": "MOD-002", "athlete": self.athlete, "metric": f"error absoluto medio de RIR (RIR real ≤ {NEAR_RIR})",
                "limit": LIMIT, "window_sets": WINDOW, "sets": [e.__dict__ for e in self.window],
                "mae": None if mae is None else round(mae, 2), "bias": None if bias is None else round(bias, 2),
                "status": "sin datos" if mae is None else ("fuera de tolerancia" if self.out_of_tolerance else "en tolerancia")}

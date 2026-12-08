"""Generador de trayectorias sintéticas de sentadilla.

Se usa para las pruebas automáticas del detector y para el modo demostración del simulador antes de tener
sesiones reales. Todo dato sintético se marca como tal (``"synthetic": true``) y nunca se usa para calibrar
ni validar modelos.
"""

from __future__ import annotations

import math
import random

from gemelo.vision.reps import Sample


def squat_set(
    vmeans: list[float],
    rom: float = 0.55,
    fps: float = 60.0,
    eccentric_s: float = 1.1,
    pause_s: float = 1.0,
    noise_m: float = 0.002,
    drift_x: float = 0.0,
    lost_prob: float = 0.0,
    t0: float = 0.0,
    seed: int = 0,
    truth: list[float] | None = None,
    exact: bool = False,
    occlude: tuple[int, ...] = (),
    occlude_prob: float = 0.4,
) -> list[Sample]:
    """Trayectoria de una serie: una repetición por cada velocidad media concéntrica pedida.

    La subida sigue un perfil sinusoidal de velocidad, de modo que la velocidad media es exactamente
    ``vmean`` y la pico es ``vmean * pi / 2``. Como la subida dura un número entero de fotogramas, la
    velocidad realmente simulada difiere ligeramente de la pedida; si se pasa ``truth`` (lista vacía), se
    rellena con la velocidad media real de cada repetición. Con ``exact=True`` se ajusta ligeramente el
    recorrido de cada subida (menos de un fotograma de diferencia) para que la velocidad media simulada sea
    exactamente la pedida (lo usa el simulador del conjunto público).

    ``occlude`` (números de repetición, desde 1) simula que algo tapa el marcador durante esas repeticiones: se
    pierde una fracción ``occlude_prob`` de sus fotogramas. Es el modo de fallo «marcador perdido» (K = 20) que
    se provoca en la demostración con ``gemelo.replay --fallo``.
    """
    rng = random.Random(seed)
    dt = 1.0 / fps
    samples: list[Sample] = []
    t = t0
    top = 1.4  # altura de la barra de pie, m

    current = 0  # repetición en curso (0 = de pie entre repeticiones)

    def emit(y: float, x: float) -> None:
        nonlocal t
        p_lost = occlude_prob if current in occlude else lost_prob
        if rng.random() < p_lost:
            samples.append(Sample(t, None, None))
        else:
            samples.append(Sample(t, x + rng.gauss(0, noise_m), y + rng.gauss(0, noise_m)))
        t += dt

    def hold(seconds: float, y: float, x: float) -> None:
        for _ in range(int(seconds * fps)):
            emit(y, x)

    hold(pause_s, top, 0.0)
    for n_rep, vmean in enumerate(vmeans, start=1):
        current = n_rep
        n_con = max(2, int(round(rom / vmean * fps)))
        r = vmean * n_con * dt if exact else rom  # recorrido de esta repetición
        if truth is not None:
            truth.append(r / (n_con * dt))
        n_ecc = int(eccentric_s * fps)
        for i in range(n_ecc):
            phase = (1 - math.cos(math.pi * (i + 1) / n_ecc)) / 2
            emit(top - r * phase, drift_x * phase)
        hold(0.1, top - r, drift_x)
        for i in range(n_con):
            phase = (1 - math.cos(math.pi * (i + 1) / n_con)) / 2
            emit(top - r + r * phase, drift_x * (1 - phase))
        current = 0
        hold(pause_s, top, 0.0)
    return samples

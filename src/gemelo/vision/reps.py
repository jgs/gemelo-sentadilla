"""Detección de repeticiones y series a partir de la trayectoria de la barra.

Funciona en línea (muestra a muestra), de modo que el conector puede publicar cada repetición en cuanto
termina. Es independiente de la fuente: la trayectoria puede venir de la visión, de un fichero o de un test.

Convenciones: ``y`` es la altura de la barra en metros (positiva hacia arriba) y ``x`` el desplazamiento
horizontal en metros, ambos en el plano sagital visto por la cámara.
"""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass, field

from gemelo.tags import K_INCOHERENT, K_MARKER_LOST, K_OK


@dataclass
class Sample:
    t: float  # segundos (reloj monotónico del conector)
    x: float | None
    y: float | None

    @property
    def valid(self) -> bool:
        return self.x is not None and self.y is not None


@dataclass
class Rep:
    index: int
    t_start: float  # inicio de la fase concéntrica (fondo)
    t_end: float
    vmean: float
    vpeak: float
    rom: float
    duration: float
    xdev: float
    lost_fraction: float
    k: int = K_OK


@dataclass
class DetectorConfig:
    descent_min: float = 0.15  # m que debe bajar la barra para considerar que empieza una repetición
    rom_min_valid: float = 0.25  # m; por debajo, la repetición se marca como incoherente (K=50)
    rom_min_emit: float = 0.10  # m; por debajo, no se considera repetición
    v_on: float = 0.05  # m/s para declarar que empieza la subida
    v_off: float = 0.03  # m/s para declarar el final de la subida
    off_samples: int = 3  # muestras consecutivas bajo v_off para cerrar la repetición
    velocity_window: int = 5  # muestras para estimar la velocidad por regresión lineal
    max_lost_fraction: float = 0.10  # guía: K=20 si el marcador se pierde en > 10 % de los fotogramas
    max_duration: float = 6.0  # s; una subida más larga es incoherente
    smooth_s: float = 0.15  # s de ventana para la velocidad suavizada al cerrar la repetición
    v_edge: float = 0.05  # m/s que marcan el inicio y el fin de la fase concéntrica


def _slope(ts: list[float], ys: list[float]) -> float:
    n = len(ts)
    if n < 2:
        return 0.0
    mt = sum(ts) / n
    my = sum(ys) / n
    num = sum((a - mt) * (b - my) for a, b in zip(ts, ys))
    den = sum((a - mt) ** 2 for a in ts)
    return num / den if den > 0 else 0.0


class RepDetector:
    """Máquina de estados TOP → DESCENT → ASCENT → TOP."""

    def __init__(self, cfg: DetectorConfig | None = None) -> None:
        self.cfg = cfg or DetectorConfig()
        self.state = "TOP"
        self.count = 0
        self._win: deque[Sample] = deque(maxlen=self.cfg.velocity_window)
        self._reset_rep()
        self.top_y: float | None = None

    def _reset_rep(self) -> None:
        self.rep_samples: list[Sample] = []
        self.min_y = float("inf")
        self.t_min = 0.0
        self.vpeak = 0.0
        self.off_run = 0
        self.t_off: float | None = None
        self.y_off: float | None = None

    def velocity(self) -> float:
        pts = [s for s in self._win if s.valid]
        return _slope([s.t for s in pts], [s.y for s in pts])  # type: ignore[misc]

    def update(self, s: Sample) -> Rep | None:
        cfg = self.cfg
        if self.state != "TOP":
            self.rep_samples.append(s)
        if not s.valid:
            return None
        self._win.append(s)
        v = self.velocity()
        y = s.y
        assert y is not None

        if self.state == "TOP":
            if self.top_y is None or y > self.top_y:
                self.top_y = y
            if y < self.top_y - cfg.descent_min:
                self.state = "DESCENT"
                self._reset_rep()
                self.rep_samples.append(s)
                self.min_y, self.t_min = y, s.t
            return None

        if self.state == "DESCENT":
            if y < self.min_y:
                self.min_y, self.t_min = y, s.t
            if v > cfg.v_on and y > self.min_y + 0.02:
                self.state = "ASCENT"
            return None

        # ASCENT
        self.vpeak = max(self.vpeak, v)
        if v < cfg.v_off:
            if self.off_run == 0:
                self.t_off, self.y_off = s.t, y
            self.off_run += 1
        else:
            self.off_run = 0
        if y < self.min_y - 0.05:  # volvió a bajar mucho: se reinicia la búsqueda del fondo
            self.state = "DESCENT"
            self.min_y, self.t_min = y, s.t
            self.vpeak = 0.0
            return None
        if self.off_run >= cfg.off_samples:
            return self._close()
        return None

    def _close(self) -> Rep | None:
        cfg = self.cfg
        assert self.t_off is not None and self.y_off is not None
        self.state = "TOP"
        self.top_y = self.y_off
        # Límites de la fase concéntrica: la velocidad suavizada (regresión centrada de ``smooth_s``) supera
        # ``v_edge``. Un umbral pequeño en lugar de cero evita que el ruido en el fondo o arriba alargue la
        # subida; el sesgo resultante es < 0,02 m/s y se corrige al calibrar contra la referencia.
        seg = [s for s in self.rep_samples if s.valid and s.t >= self.t_min]
        if len(seg) < 3:
            return None
        dt = (seg[-1].t - seg[0].t) / max(len(seg) - 1, 1)
        h = max(1, int(round(cfg.smooth_s / dt / 2)))
        vel = []
        for i in range(len(seg)):
            w = seg[max(0, i - h): i + h + 1]
            vel.append(_slope([p.t for p in w], [p.y for p in w]))  # type: ignore[misc]
        ip = max(range(len(vel)), key=vel.__getitem__)
        i0 = ip
        while i0 > 0 and vel[i0 - 1] > cfg.v_edge:
            i0 -= 1
        i1 = ip
        while i1 < len(seg) - 1 and vel[i1 + 1] > cfg.v_edge:
            i1 += 1
        # Interpolación lineal del cruce del umbral entre fotogramas, para no cuantizar la duración
        # (a 30 fps un fotograma es un 3–4 % de una subida típica).
        def cross(a: int, b: int) -> tuple[float, float]:
            va, vb = vel[a], vel[b]
            f = 0.0 if vb == va else min(1.0, max(0.0, (cfg.v_edge - va) / (vb - va)))
            ya, yb = seg[a].y, seg[b].y
            return seg[a].t + f * (seg[b].t - seg[a].t), ya + f * (yb - ya)  # type: ignore[operator]

        t_start, y_start = cross(i0 - 1, i0) if i0 > 0 else (seg[i0].t, seg[i0].y)
        t_end, y_end = cross(i1 + 1, i1) if i1 < len(seg) - 1 else (seg[i1].t, seg[i1].y)
        rom = y_end - y_start  # type: ignore[operator]
        duration = t_end - t_start
        if rom < cfg.rom_min_emit or duration <= 0:
            return None
        all_rep = self.rep_samples
        lost = sum(1 for s in all_rep if not s.valid) / max(len(all_rep), 1)
        xs = [s.x for s in all_rep if s.valid]
        xdev = (max(xs) - min(xs)) if xs else 0.0
        k = K_OK
        if lost > cfg.max_lost_fraction:
            k = K_MARKER_LOST
        elif rom < cfg.rom_min_valid or duration > cfg.max_duration or not seg:
            k = K_INCOHERENT
        self.count += 1
        return Rep(
            index=self.count,
            t_start=t_start,
            t_end=t_end,
            vmean=rom / duration,
            vpeak=self.vpeak,
            rom=rom,
            duration=duration,
            xdev=xdev,
            lost_fraction=lost,
            k=k,
        )


def velocity_loss(vmeans: list[float]) -> float:
    """Pérdida de velocidad de la serie en %: (repetición más rápida − última) / más rápida."""
    if len(vmeans) < 2:
        return 0.0
    best = max(vmeans)
    return max(0.0, (best - vmeans[-1]) / best * 100.0)


@dataclass
class SetTracker:
    """Agrupa repeticiones en series: una serie termina tras ``gap_s`` segundos sin repeticiones."""

    gap_s: float = 10.0
    set_index: int = 0
    reps: list[Rep] = field(default_factory=list)
    last_end: float | None = None

    def add_rep(self, rep: Rep) -> bool:
        """Añade una repetición; devuelve True si con ella empieza una serie nueva."""
        new_set = not self.reps
        if new_set:
            self.set_index += 1
        self.reps.append(rep)
        self.last_end = rep.t_end
        return new_set

    def check_end(self, now: float) -> list[Rep] | None:
        """Si la serie en curso ha terminado, la devuelve y se vacía."""
        if self.reps and self.last_end is not None and now - self.last_end > self.gap_s:
            done, self.reps = self.reps, []
            return done
        return None

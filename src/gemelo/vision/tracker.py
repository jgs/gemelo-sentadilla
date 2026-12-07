"""Seguimiento del marcador de color en el disco y conversión de píxeles a metros."""

from __future__ import annotations

from dataclasses import dataclass

import cv2
import numpy as np


@dataclass
class TrackerConfig:
    hsv_low: tuple[int, int, int] = (40, 80, 80)  # verde fluorescente (config/maqueta.json, EST1.MRK1)
    hsv_high: tuple[int, int, int] = (85, 255, 255)
    min_area_px: int = 30
    px_per_m: float | None = None  # si es None, se calibra con el disco de 450 mm
    plate_diameter_m: float = 0.45


class MarkerTracker:
    def __init__(self, cfg: TrackerConfig | None = None) -> None:
        self.cfg = cfg or TrackerConfig()
        self.px_per_m = self.cfg.px_per_m
        self._last: tuple[float, float] | None = None

    def locate(self, frame_bgr: np.ndarray) -> tuple[float, float] | None:
        """Centro del marcador en píxeles, o None si no se encuentra."""
        hsv = cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2HSV)
        mask = cv2.inRange(hsv, np.array(self.cfg.hsv_low), np.array(self.cfg.hsv_high))
        mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, np.ones((3, 3), np.uint8))
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        if not contours:
            return None
        # Si hay varios candidatos, el más grande; con empate, el más cercano a la posición anterior.
        best = max(contours, key=cv2.contourArea)
        if cv2.contourArea(best) < self.cfg.min_area_px:
            return None
        m = cv2.moments(best)
        if m["m00"] == 0:
            return None
        c = (m["m10"] / m["m00"], m["m01"] / m["m00"])
        self._last = c
        return c

    def calibrate_from_plate(self, frame_bgr: np.ndarray) -> float | None:
        """Escala px/m a partir del disco más grande visible (450 mm). Devuelve None si no lo encuentra."""
        gray = cv2.medianBlur(cv2.cvtColor(frame_bgr, cv2.COLOR_BGR2GRAY), 5)
        h = gray.shape[0]
        circles = cv2.HoughCircles(gray, cv2.HOUGH_GRADIENT, dp=1.2, minDist=h // 4, param1=100, param2=40,
                                   minRadius=h // 12, maxRadius=h // 2)
        if circles is None:
            return None
        r = float(max(circles[0], key=lambda c: c[2])[2])
        self.px_per_m = 2 * r / self.cfg.plate_diameter_m
        return self.px_per_m

    def to_metres(self, c: tuple[float, float], frame_height: int) -> tuple[float, float]:
        if not self.px_per_m:
            raise RuntimeError("Escala sin calibrar (K=10)")
        return c[0] / self.px_per_m, (frame_height - c[1]) / self.px_per_m

"""Datos sintéticos con la misma estructura que el conjunto público (la CI no tiene el fichero real)."""

import random

import pytest

from gemelo.dataset import AthleteDay, RepObs, SetObs

# Atleta ficticio: MV = 0,95 − 0,75·p + (0,09 − 0,06·p)·RIR; repeticiones hasta el fallo por carga relativa.
A0, A1, B0, B1 = 0.95, -0.75, 0.09, -0.06
CAPACITY = {0.9: 4, 0.8: 9, 0.7: 14}


def synthetic_day(athlete="A99", day=1, one_rm=150.0, noise=0.015, seed=0, extra=0) -> AthleteDay:
    rng = random.Random(seed)
    d = AthleteDay(athlete, day, "M", 85.0, one_rm)
    for order, (p, n) in enumerate(CAPACITY.items(), start=1):
        n += extra
        s = SetObs(order, round(one_rm * p / 2.5) * 2.5, p)
        for i in range(1, n + 1):
            rir = n - i
            mv = A0 + A1 * p + (B0 + B1 * p) * rir + rng.gauss(0, noise)
            s.reps.append(RepObs(i, mv, mv * 1.6, rir))
        d.sets.append(s)
    return d


@pytest.fixture
def day1():
    return synthetic_day(day=1, seed=1)


@pytest.fixture
def day2():
    return synthetic_day(day=2, seed=2)

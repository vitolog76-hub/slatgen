"""Geometria 2D delle lamelle: contorno chiuso nel piano profilo (z, y).

Nella versione attuale il contorno è una semplice lista di vertici; nei passi
successivi sarà gestito con shapely per la compensazione del kerf.
"""
from __future__ import annotations

from .models import Slat


def slat_contour(slat: Slat) -> list[tuple[float, float]]:
    """Contorno chiuso di una lamella: fronte ondulato + retro piatto + testate.

    Il retro è la linea verticale a ``z = 0``; le testate sono i due segmenti
    verticali che chiudono la sagoma alle estremità.
    """
    fr = slat.front
    pts = list(fr)                       # fronte, dal bordo alto verso il basso
    pts.append((0.0, fr[-1][1]))         # retro basso
    pts.append((0.0, fr[0][1]))          # retro alto
    return pts


def transform_contour(points: list[tuple[float, float]], angle: float = 0.0,
                      mirror: bool = False) -> list[tuple[float, float]]:
    """Applica al contorno una specchiatura e/o una rotazione attorno al bbox.

    L'ordine è: specchiatura orizzontale (se ``mirror``), poi rotazione di
    ``angle`` (0° o 180°) attorno al centro del bbox. Il centro del bbox non
    cambia con queste trasformazioni, quindi il risultato resta ancorato alla
    stessa origine locale.
    """
    if not mirror and angle == 0:
        return points
    xs = [u for u, _ in points]
    ys = [v for _, v in points]
    cx = (min(xs) + max(xs)) / 2.0
    cy = (min(ys) + max(ys)) / 2.0

    def tf(u, v):
        if mirror:
            u = 2.0 * cx - u
        if angle == 180:
            u, v = 2.0 * cx - u, 2.0 * cy - v
        return u, v

    return [tf(u, v) for (u, v) in points]

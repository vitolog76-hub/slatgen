"""Campionamento della height-map e costruzione delle lamelle."""
from __future__ import annotations

import numpy as np

from .config import Params
from .models import Slat


def _detail_per_column(H: np.ndarray, window: int = 5) -> np.ndarray:
    """Misura del dettaglio per colonna: gradiente medio lungo X, smussato."""
    nx = H.shape[1]
    if nx < 3:
        return np.zeros(nx)
    g = np.abs(H[:, 2:] - H[:, :-2])            # differenza centrale lungo x
    detail = np.pad(g.mean(axis=0), 1, mode="edge")
    if window > 1 and nx > window:
        k = np.ones(window) / window
        detail = np.convolve(detail, k, mode="same")
    return detail


def _gap_profile(H: np.ndarray, p: Params) -> np.ndarray:
    """Gap per colonna: ``gap`` nei dettagli, ``gap_max`` nelle zone piatte."""
    d = _detail_per_column(H)
    d = d - d.min()
    span = d.max() - d.min()
    if span > 0:
        d = d / span
    return p.gap + (1.0 - d) * (p.gap_max - p.gap)


def sample_positions(H: np.ndarray, p: Params) -> np.ndarray:
    """Posizioni ``x`` dei centri delle lamelle (passo costante o adattivo)."""
    nx = H.shape[1]
    if not p.adaptive_gap:
        return np.arange(p.t / 2.0, p.width - p.t / 2.0 + 1e-9, p.t + p.gap)
    gaps = _gap_profile(H, p)
    xs = []
    x = p.t / 2.0
    limit = p.width - p.t / 2.0 + 1e-9
    while x < limit:
        xs.append(x)
        col = min(nx - 1, int(round(x / p.width * (nx - 1))))
        x += p.t + float(gaps[col])
    return np.array(xs)


def choose_axis(H: np.ndarray, policy: str) -> str:
    """Sceglie l'asse di taglio con un'euristica.

    ``min-slats``: minimizza il numero di lamelle (dimensione minore lungo
    l'asse di taglio). ``max-fidelity``: sceglie l'asse con minore variazione
    media, quindi meglio rappresentato a parità di passo.
    """
    ny, nx = H.shape
    if policy == "min-slats":
        return "x" if nx <= ny else "y"
    if policy == "max-fidelity":
        gx = float(np.abs(np.diff(H, axis=1)).mean())
        gy = float(np.abs(np.diff(H, axis=0)).mean())
        return "x" if gx <= gy else "y"
    raise ValueError(f"policy sconosciuta: {policy}")


def build_slats(H: np.ndarray, p: Params) -> tuple[list[Slat], np.ndarray]:
    """Campiona la height-map lungo X e costruisce le lamelle.

    Ogni lamella è campionata in ``x_i``: il fronte è la poligonale
    ``z(y) = minz + depth * H(x_i, y)`` con ``y`` dal basso verso l'alto. Il
    passo è costante (``t + gap``) oppure adattivo (gap variabile tra ``gap``
    e ``gap_max`` in base alla curvatura lungo X).

    Returns:
        ``(slats, xs)``: lista delle lamelle e posizioni ``x`` dei centri (mm).
    """
    ny, nx = H.shape
    xs = sample_positions(H, p)
    rows = np.unique(np.round(np.linspace(ny - 1, 0, min(ny, p.n_samples))).astype(int))
    ys = p.height * (1.0 - (rows + 0.5) / ny)     # dal basso verso l'alto

    slats: list[Slat] = []
    for k, x in enumerate(xs):
        col = int(round(x / p.width * (nx - 1)))
        z = p.minz + p.depth * H[rows, col]
        front = [(float(zz), float(yy)) for zz, yy in zip(z, ys)]
        slats.append(Slat(index=k, x=float(x), front=front, maxz=float(z.max())))
    return slats, xs

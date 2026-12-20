"""Anteprima grafica: vista frontale campionata e assonometria 3D."""
from __future__ import annotations

import os

import numpy as np

# Su alcuni macOS recenti `system_profiler SPFontsDataType` non restituisce
# più la chiave `_items`, facendo crashare la scansione dei font di sistema
# di matplotlib (KeyError). Ignorando i font di sistema si usano i DejaVu
# inclusi in matplotlib, sufficienti per le etichette dell'anteprima.
os.environ.setdefault("MPL_IGNORE_SYSTEM_FONTS", "1")

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from .models import Slat


def make_preview(H: np.ndarray, slats: list[Slat], cols, out_png: str) -> None:
    """Salva un PNG con la vista frontale campionata e l'assonometria."""
    fig = plt.figure(figsize=(15, 6.5))
    ax1 = fig.add_subplot(121)
    ax1.imshow(H[:, cols], cmap="gray", aspect="auto", origin="upper")
    ax1.set_title("Vista frontale: colonne campionate (effetto lamelle)")
    ax1.set_xlabel("n. lamella")
    ax1.set_ylabel("y (px)")
    ax2 = fig.add_subplot(122, projection="3d")
    for s in slats:
        fr = s.front[:: max(1, len(s.front) // 50)]
        ys = [q[1] for q in fr]
        zs = [q[0] for q in fr]
        ax2.plot(np.full(len(ys), s.x), ys, zs, color="saddlebrown", lw=0.7)
    ax2.set_xlabel("X (mm)")
    ax2.set_ylabel("Y (mm)")
    ax2.set_zlabel("Z (mm)")
    ax2.set_title("Assonometria (curve frontali)")
    ax2.view_init(elev=12, azim=-75)
    fig.tight_layout()
    fig.savefig(out_png, dpi=140)
    plt.close(fig)

"""Caricamento e generazione procedurale di height-map.

Una height-map è una matrice float64 in ``[0, 1]`` dove 0 = fondo (nero) e
1 = sporgenza massima (bianco). La riga 0 corrisponde al bordo alto.
"""
from __future__ import annotations

import numpy as np
from PIL import Image


def load_heightmap(path: str, max_cols: int = 1000) -> np.ndarray:
    """Carica un'immagine PNG/JPG e la converte in height-map normalizzata.

    Se la larghezza supera ``max_cols``, l'immagine viene ridimensionata
    proporzionalmente per limitare i tempi di calcolo.
    """
    im = Image.open(path).convert("L")
    w, h = im.size
    if w > max_cols:
        im = im.resize((max_cols, int(round(h * max_cols / w))), Image.LANCZOS)
    return np.asarray(im, dtype=np.float64) / 255.0


def save_heightmap(H: np.ndarray, path: str) -> None:
    """Scrive una height-map su file PNG in scala di grigi."""
    arr = (np.clip(H, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)
    Image.fromarray(arr, mode="L").save(path)


def _render(pattern: str, w: int, h: int, **kw) -> np.ndarray:
    """Calcola la height-map grezza su una griglia ``w x h`` (origine in alto)."""
    u = (np.arange(w, dtype=np.float64) + 0.5) / w      # ascissa normalizzata [0,1]
    v = (np.arange(h, dtype=np.float64) + 0.5) / h      # ordinata normalizzata [0,1]
    U, V = np.meshgrid(u, v)                             # U, V di forma (h, w)

    if pattern == "circles":
        cx, cy = kw.get("center", (0.5, 0.5))
        rings = float(kw.get("rings", 6.0))
        decay = float(kw.get("decay", 1.0))
        d = np.sqrt((U - cx) ** 2 + (V - cy) ** 2)
        # Raggio normalizzato: 0 al centro, 1 all'angolo più lontano.
        rmax = float(np.sqrt(max(cx, 1.0 - cx) ** 2 + max(cy, 1.0 - cy) ** 2))
        u = d / max(rmax, 1e-12)
        H = 0.5 + 0.5 * np.cos(2.0 * np.pi * rings * u)
        if decay > 0:
            H *= np.clip((1.0 - u) ** decay, 0.0, 1.0)
        return np.clip(H, 0.0, 1.0)

    if pattern == "waves":
        fx = float(kw.get("fx", 3.0))
        fy = float(kw.get("fy", 2.0))
        phase = float(kw.get("phase", 0.0))
        H = (0.5 + 0.5 * np.sin(2.0 * np.pi * fx * U + phase)) * \
            (0.5 + 0.5 * np.sin(2.0 * np.pi * fy * V + phase))
        return np.clip(H, 0.0, 1.0)

    if pattern == "fibonacci":
        # Spirale aurea (sequenza di Fibonacci): spirale logaritmica con
        # crescita FISSA di phi = 1.618 per quarto di giro (phi^4 per giro).
        # `turns` decide solo quanti giri disegnare (r1 = r0 * phi^(4*turns)).
        # La sagoma si costruisce a meno di scala (occhio nell'origine) e poi
        # viene traslata e scalata perché il suo ingombro resti dentro il
        # pannello, centrato sul punto richiesto.
        cx, cy = kw.get("center", (0.5, 0.5))
        turns = max(float(kw.get("turns", 3.5)), 0.1)
        band = float(kw.get("spiral_width", 0.35))
        decay = float(kw.get("decay", 0.0))
        total = 2.0 * np.pi * turns
        phi = 0.5 * (1.0 + np.sqrt(5.0))
        b = np.log(phi) / (np.pi / 2.0)          # r = r0 * exp(b * angolo)
        r0 = 1.0
        r1 = np.exp(b * total)                   # raggio dell'ultimo giro
        # La cresta è larga `band` di spira: il suo bordo esterno arriva a
        # r1 * exp(pi * b * band).
        r_end = r1 * np.exp(np.pi * b * band)

        # Ingombro della sagoma (curve di bordo, senza griglia).
        t_out = np.linspace(0.0, total + np.pi * band, 2048)
        r_out = np.exp(b * t_out)
        pts = [np.stack([r_out * np.cos(t_out + sgn * np.pi * band),
                         r_out * np.sin(t_out + sgn * np.pi * band)], axis=1)
               for sgn in (-1.0, 1.0)]
        th_end = np.linspace(total, total + 2.0 * np.pi * band, 256)
        pts.append(np.stack([r_end * np.cos(th_end), r_end * np.sin(th_end)], axis=1))
        pts = np.concatenate(pts)
        x_lo, x_hi = pts[:, 0].min(), pts[:, 0].max()
        y_lo, y_hi = pts[:, 1].min(), pts[:, 1].max()

        # Scala per stare nel pannello (margine 3%) e centra l'ingombro.
        pad = 0.03
        s = min(w * (1.0 - 2.0 * pad) / (x_hi - x_lo),
                h * (1.0 - 2.0 * pad) / (y_hi - y_lo))
        ex = cx * w - s * 0.5 * (x_lo + x_hi)    # occhio della spirale (px)
        ey = cy * h - s * 0.5 * (y_lo + y_hi)

        X = (U * w - ex) / s                     # coordinate isotrope (px)
        Y = (V * h - ey) / s
        r = np.maximum(np.sqrt(X * X + Y * Y), r0)
        theta = np.arctan2(Y, X)
        arm = np.log(r / r0) / b
        phase = (theta - arm) / (2.0 * np.pi)
        phase -= np.floor(phase + 0.5)           # avvolge a [-0.5, 0.5)
        half = band / 2.0
        d = np.abs(phase) / max(half, 1e-9)
        H = np.where(d < 1.0, 0.5 + 0.5 * np.cos(np.pi * np.clip(d, 0.0, 1.0)), 0.0)
        # La chiocciola ha esattamente `turns` giri: oltre il bordo esterno
        # della cresta è fondo piatto (niente giri infiniti tagliati).
        H = np.where(r <= r_end, H, 0.0)
        if decay > 0:
            H *= np.clip((1.0 - r / r1) ** decay, 0.0, 1.0)
        return np.clip(H, 0.0, 1.0)

    raise ValueError(f"pattern sconosciuto: {pattern}")


def _downsample(H_hi: np.ndarray, width: int, height: int) -> np.ndarray:
    """Riduce la risoluzione con filtro LANCZOS (anti-aliasing)."""
    arr = (np.clip(H_hi, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)
    img = Image.fromarray(arr, mode="L").resize((width, height), Image.LANCZOS)
    return np.asarray(img, dtype=np.float64) / 255.0


def generate(pattern: str = "circles", size=(900, 600), aa: int = 2, **kw) -> np.ndarray:
    """Genera una height-map procedurale anti-aliasata.

    Args:
        pattern: ``"circles"`` (cerchi concentrici), ``"waves"`` (onde) o
            ``"fibonacci"`` (chiocciola/spirale aurea).
        size: coppia ``(larghezza, altezza)`` in pixel.
        aa: fattore di supersampling anti-alias (>= 1).
        **kw: parametri del pattern (``rings``, ``decay``, ``center``,
            ``fx``, ``fy``, ``phase``, ``turns``, ``spiral_width``).
    """
    w, h = int(size[0]), int(size[1])
    aa = max(1, int(aa))
    H_hi = _render(pattern, w * aa, h * aa, **kw)
    return _downsample(H_hi, w, h)


def _convolve1d_edge(arr: np.ndarray, kernel: np.ndarray) -> np.ndarray:
    """Convoluzione 1D con estensione dei bordi (nessun scurimento ai margini)."""
    r = len(kernel) // 2
    padded = np.pad(arr, r, mode="edge")
    return np.convolve(padded, kernel, mode="valid")


def smooth_heightmap(H: np.ndarray, sigma: float) -> np.ndarray:
    """Sfoca la height-map con un filtro gaussiano separabile.

    Args:
        H: height-map float64 in ``[0, 1]``.
        sigma: raggio di sfocatura in pixel (``0`` = nessuna sfocatura).
            Più alto = rilievo più liscio e meno dettagliato.
    """
    if sigma <= 0:
        return H
    r = max(1, int(np.ceil(3.0 * sigma)))
    x = np.arange(-r, r + 1, dtype=np.float64)
    kernel = np.exp(-(x * x) / (2.0 * sigma * sigma))
    kernel /= kernel.sum()

    out = np.empty_like(H)
    for i in range(H.shape[0]):
        out[i] = _convolve1d_edge(H[i], kernel)
    out2 = np.empty_like(H)
    for j in range(H.shape[1]):
        out2[:, j] = _convolve1d_edge(out[:, j], kernel)
    return out2


def resize_heightmap(H: np.ndarray, width: int) -> np.ndarray:
    """Ridimensiona la height-map a ``width`` colonne (altezza proporzionale).

    ``width <= 0`` o pari alla larghezza attuale lascia la mappa invariata.
    Un valore maggiore aumenta la risoluzione spaziale (più dettaglio).
    """
    width = int(width)
    h, w = H.shape
    if width <= 0 or width == w:
        return H
    new_h = max(1, int(round(h * width / w)))
    arr = (np.clip(H, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8)
    img = Image.fromarray(arr, mode="L").resize((width, new_h), Image.LANCZOS)
    return np.asarray(img, dtype=np.float64) / 255.0


def quantize_heightmap(H: np.ndarray, levels: int) -> np.ndarray:
    """Quantizza la height-map a ``levels`` livelli di grigio equidistanti.

    ``levels <= 1`` lascia la mappa continua. Con ``levels = 16`` il rilievo
    diventa a 16 gradini di profondità (effetto "terrazze").
    """
    levels = int(levels)
    if levels <= 1:
        return H
    q = np.round(H * (levels - 1)) / (levels - 1)
    return np.clip(q, 0.0, 1.0)

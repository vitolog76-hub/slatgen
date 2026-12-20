"""Mesh triangolare dell'assemblaggio ed esportazione STL."""
from __future__ import annotations

import struct

import numpy as np

from .models import Slat


def build_mesh(slats: list[Slat], t: float) -> list[list[tuple[float, float, float]]]:
    """Costruisce i triangoli dell'assemblaggio (una scatola per segmento)."""
    tris = []
    for s in slats:
        x = s.x
        x0, x1 = x - t / 2.0, x + t / 2.0
        fr = s.front
        ys = [q[1] for q in fr]
        zs = [q[0] for q in fr]
        for k in range(len(fr) - 1):
            y0, y1, z0, z1 = ys[k], ys[k + 1], zs[k], zs[k + 1]
            tris += [
                [(x0, y0, z0), (x1, y0, z0), (x1, y1, z1)],
                [(x0, y0, z0), (x1, y1, z1), (x0, y1, z1)],        # fronte
                [(x0, y0, 0), (x0, y0, z0), (x0, y1, z1)],
                [(x0, y0, 0), (x0, y1, z1), (x0, y1, 0)],          # testata sx
                [(x1, y0, 0), (x1, y1, z1), (x1, y0, z0)],
                [(x1, y0, 0), (x1, y1, 0), (x1, y1, z1)],          # testata dx
            ]
        y0, y1, z0, z1 = ys[0], ys[-1], zs[0], zs[-1]
        tris += [
            [(x0, y0, 0), (x1, y0, 0), (x1, y1, 0)],
            [(x0, y0, 0), (x1, y1, 0), (x0, y1, 0)],               # retro
            [(x0, y0, 0), (x1, y0, 0), (x1, y0, z0)],
            [(x0, y0, 0), (x1, y0, z0), (x0, y0, z0)],             # fondo
            [(x0, y1, 0), (x1, y1, z1), (x1, y1, 0)],
            [(x0, y1, 0), (x0, y1, z1), (x1, y1, z1)],             # cima
        ]
    return tris


def write_stl(path: str, tris) -> None:
    """Scrive i triangoli in formato STL binario."""
    tris = np.asarray(tris, dtype=np.float32)
    with open(path, "wb") as f:
        f.write(b"slats assembly".ljust(80, b"\0"))
        f.write(struct.pack("<I", len(tris)))
        for tri in tris:
            n = np.cross(tri[1] - tri[0], tri[2] - tri[0])
            length = np.linalg.norm(n)
            if length > 0:
                n = n / length
            f.write(struct.pack("<12fH", *n, *tri[0], *tri[1], *tri[2], 0))


def _box_mesh(x0, y0, z0, sx, sy, sz) -> np.ndarray:
    """12 triangoli di un parallelepipedo allineato agli assi."""
    x1, y1, z1 = x0 + sx, y0 + sy, z0 + sz
    c = [(x0, y0, z0), (x1, y0, z0), (x1, y1, z0), (x0, y1, z0),
         (x0, y0, z1), (x1, y0, z1), (x1, y1, z1), (x0, y1, z1)]
    faces = [(0, 1, 2, 3), (4, 5, 6, 7), (0, 1, 5, 4),
             (2, 3, 7, 6), (1, 2, 6, 5), (0, 3, 7, 4)]
    tris = []
    for a, b, cc, d in faces:
        tris.append([c[a], c[b], c[cc]])
        tris.append([c[a], c[cc], c[d]])
    return np.asarray(tris, dtype=np.float64)


def _comb_mesh(xs, length: float, notch_depth: float, notch_width: float,
               back: float, thickness: float, y0: float) -> np.ndarray:
    """Mesh 3D di un pettine: fascia piatta contro il muro + denti verso i pezzi.

    Giace nel piano x-z (lunghezza lungo x, estruso lungo y di ``thickness``
    a partire da ``y0``). La fascia piena sta a z in ``[-back, 0]`` (parte
    piatta contro il muro), i denti stanno nelle fessure tra le lamelle a
    z in ``[0, notch_depth]``, e le notch (aperture alle posizioni delle
    lamelle) si aprono sul fronte z = notch_depth, verso i pezzi.
    """
    tris = []
    # fascia piatta posteriore: z ∈ [-back, 0]
    tris.append(_box_mesh(0.0, y0, -back, length, thickness, back))
    # denti tra le notch: z ∈ [0, notch_depth]
    w = notch_width
    left = 0.0
    for x in xs:
        nl = x - w / 2.0
        if nl > left:
            tris.append(_box_mesh(left, y0, 0.0, nl - left, thickness, notch_depth))
        left = x + w / 2.0
    if left < length:
        tris.append(_box_mesh(left, y0, 0.0, length - left, thickness, notch_depth))
    return np.concatenate(tris)


def build_scene(slats, tris, p: Params, dima: str = "all") -> list:
    """Mesh della scena completa: parete, lamelle e dime di montaggio.

    Le dime seguono la scelta ``dima``:
    - ``"base"``: solo la base fresata (in basso);
    - ``"sponde"``: le due sponde a pettine (in basso e in alto);
    - ``"all"``: base + due sponde;
    - ``"tacche"``: nessun pezzo fisico (la dima a tacche è solo un
      riferimento di marcatura).

    Disposizione lungo z (da dietro a davanti): parete, fascia piatta delle
    dime, denti/notch delle dime con le lamelle incastrate. Ritorna una lista
    di triple ``(nome, colore, triangoli)``.
    """
    width, height = p.width, p.height
    xs = [s.x for s in slats]
    m = p.margin
    t = p.t
    notch_w = t + p.dima_fit
    length = width + 2.0 * m
    back = p.dima_back
    wall_t = 20.0

    scene = [
        # parete dietro la fascia piatta delle dime (a z = -back)
        ("parete", "#b0a797",
         _box_mesh(-m, -m, -(back + wall_t), length, height + 2.0 * m, wall_t)),
        # lamelle (retro a z=0, fronte a z=f(y))
        ("lamelle", "#9a6b4f", np.asarray(tris, dtype=np.float64)),
    ]

    if dima in ("base", "all"):
        scene.append(("base", "#7a4e2d",
                      _comb_mesh(xs, length, p.dima_slot_len, notch_w,
                                 back, t, -t)))
    if dima in ("sponde", "all"):
        scene.append(("sponde", "#5f3f26", np.concatenate([
            _comb_mesh(xs, length, p.notch_h, notch_w, back, t, 0.0),
            _comb_mesh(xs, length, p.notch_h, notch_w, back, t,
                       height - t),
        ])))
    return scene


def write_scene_stl(path: str, scene: list) -> None:
    """Scrive tutta la scena (tutte le parti) in un unico STL binario."""
    parts = [np.asarray(tris, dtype=np.float32) for _, _, tris in scene]
    parts = [q for q in parts if q.size > 0]
    write_stl(path, np.concatenate(parts) if parts else np.zeros((0, 3, 3), dtype=np.float32))


def render_scene(scene: list, path: str, max_faces: int = 20000) -> None:
    """Render 3D ombreggiato della scena su PNG con tre viste.

    ``scene`` è una lista di triple ``(nome, colore, triangoli)``. Usa
    matplotlib (Agg) quindi funziona anche senza display; shading Lambertiano
    per elemento.
    """
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.colors as mcolors
    import matplotlib.pyplot as plt
    from mpl_toolkits.mplot3d.art3d import Poly3DCollection

    light = np.array([0.5, -0.4, 0.77])
    light = light / np.linalg.norm(light)

    collections = []
    for _, color, tris in scene:
        tris = np.asarray(tris, dtype=np.float64)
        if len(tris) > max_faces:
            tris = tris[:: max(1, len(tris) // max_faces)]
        v0, v1, v2 = tris[:, 0], tris[:, 1], tris[:, 2]
        n = np.cross(v1 - v0, v2 - v0)
        norm = np.linalg.norm(n, axis=1, keepdims=True)
        norm[norm == 0] = 1.0
        n = n / norm
        intensity = np.abs(n @ light)
        rgb = np.asarray(mcolors.to_rgb(color))
        fc = np.clip(rgb * (0.35 + 0.65 * intensity)[:, None], 0.0, 1.0)
        collections.append((tris, fc))

    allpts = np.concatenate([t.reshape(-1, 3) for t, _ in collections], axis=0)
    lo, hi = allpts.min(axis=0), allpts.max(axis=0)
    ext = hi - lo

    views = [
        ("Isometrica", 25, -45),
        ("Frontale", 0, 0),
        ("Profilo (profondità)", 0, 90),
    ]

    def draw(ax, elev, azim):
        for tris, fc in collections:
            ax.add_collection3d(
                Poly3DCollection(tris, facecolors=fc, edgecolors="none")
            )
        ax.set_xlim(lo[0], hi[0])
        ax.set_ylim(lo[1], hi[1])
        ax.set_zlim(lo[2], hi[2])
        ax.set_box_aspect(ext)
        ax.set_axis_off()
        ax.view_init(elev=elev, azim=azim)

    fig = plt.figure(figsize=(15, 5.5))
    for i, (title, elev, azim) in enumerate(views):
        ax = fig.add_subplot(1, 3, i + 1, projection="3d")
        draw(ax, elev, azim)
        ax.set_title(title, fontsize=11)
    fig.tight_layout()
    fig.savefig(path, dpi=130, bbox_inches="tight")
    plt.close(fig)

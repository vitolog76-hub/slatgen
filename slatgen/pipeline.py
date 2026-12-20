"""Pipeline completa: height-map -> lamelle -> output (usata da CLI e GUI)."""
from __future__ import annotations

from dataclasses import replace

import numpy as np

from .config import Params
from .dima import dima_contours, write_dima_base_dxf, write_dima_sponde_dxf
from .dxf_out import write_dima_dxf, write_dima_panel_dxf, write_slats_dxf
from .heightmap import quantize_heightmap, resize_heightmap, smooth_heightmap
from .mesh import build_mesh, build_scene, render_scene, write_scene_stl, write_stl
from .nesting import nest, nest_pieces
from .preview import make_preview
from .slats import build_slats, choose_axis


def run(params: Params, H: np.ndarray, out: str,
        axis: str = "x", axis_policy: str = "min-slats", dima: str = "tacche") -> dict:
    """Esegue la pipeline completa e scrive tutti gli output su disco.

    Args:
        params: parametri geometrici e di lavorazione.
        H: height-map float64 in ``[0, 1]`` (riga 0 = bordo alto).
        out: prefisso dei file di output.
        axis: ``"x"``, ``"y"`` o ``"auto"`` (con ``axis_policy``).
        dima: ``"tacche"``, ``"base"``, ``"sponde"`` o ``"all"``.

    Returns:
        Dict con ``axis`` (scelto), ``slats``, ``panels`` e ``outputs``
        (mappa nome file -> percorso).
    """
    if axis == "auto":
        axis = choose_axis(H, axis_policy)
    if axis == "y":
        H = H.T
        params = replace(params, width=params.height, height=params.width)

    if params.smooth > 0:
        H = smooth_heightmap(H, params.smooth)
    if params.resolution > 0:
        H = resize_heightmap(H, params.resolution)
    if params.levels > 1:
        H = quantize_heightmap(H, params.levels)

    slats, xs = build_slats(H, params)
    slats_panels = nest(slats, params)
    dima_panels = (
        nest_pieces(dima_contours(xs, params, dima), params)
        if dima in ("base", "sponde", "all") else []
    )

    outputs: dict[str, str] = {}
    # Pannelli unificati: prima le lamelle, poi le dime (numerazione continua).
    for panel in slats_panels:
        path = f"{out}{'' if panel.index == 1 else f'_{panel.index}'}.dxf"
        write_slats_dxf(path, panel.placements, params)
        outputs[f"pannello_{panel.index}.dxf"] = path
    for dp in dima_panels:
        idx = len(slats_panels) + dp["index"]
        path = f"{out}{'' if idx == 1 else f'_{idx}'}.dxf"
        write_dima_panel_dxf(path, dp["placements"], params)
        outputs[f"pannello_{idx}.dxf"] = path

    if dima in ("tacche", "all"):
        path = f"{out}_dima.dxf"
        write_dima_dxf(path, xs, params)
        outputs["dima_tacche.dxf"] = path
    if dima in ("base", "all"):
        path = f"{out}_base.dxf"
        write_dima_base_dxf(path, xs, params)
        outputs["dima_base.dxf"] = path
    if dima in ("sponde", "all"):
        path = f"{out}_sponde.dxf"
        write_dima_sponde_dxf(path, xs, params)
        outputs["dima_sponde.dxf"] = path

    cols = [int(round(x / params.width * (H.shape[1] - 1))) for x in xs]
    preview = f"{out}_preview.png"
    make_preview(H, slats, cols, preview)
    outputs["anteprima.png"] = preview

    tris = build_mesh(slats, params.t)
    scene = build_scene(slats, tris, params, dima)

    stl = f"{out}_assembly.stl"
    write_scene_stl(stl, scene)
    outputs["assemblaggio.stl"] = stl

    # STL per parte (usati dal viewer 3D ruotabile per colorare gli elementi)
    parts = []
    for name, color, part_tris in scene:
        part_path = f"{out}_scene_{name}.stl"
        write_stl(part_path, part_tris)
        parts.append((part_path, color))
    outputs["_scene_parts"] = parts

    render = f"{out}_render3d.png"
    render_scene(scene, render)
    outputs["render_3d.png"] = render

    return {"axis": axis, "slats": slats, "panels": slats_panels, "outputs": outputs}

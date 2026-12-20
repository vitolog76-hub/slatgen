"""Esportazione DXF delle sagome e della dima di montaggio."""
from __future__ import annotations

import ezdxf

from .config import Params
from .geometry import transform_contour
from .kerf import cut_contour
from .models import Placement


def write_slats_dxf(path: str, placed: list[Placement], p: Params) -> None:
    """Scrive il DXF con le lamelle nestate e la cornice del pannello."""
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    msp.add_lwpolyline(
        [(0, 0), (p.panel_w, 0), (p.panel_w, p.panel_h), (0, p.panel_h)],
        close=True, dxfattribs={"layer": "PANNELLO"},
    )
    for pl in placed:
        s = pl.slat
        pts = transform_contour(cut_contour(s, p), pl.angle, pl.mirror)
        pts = [(pl.ox + u, pl.oy + v) for (u, v) in pts]
        msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": "LAMELLE"})
        if p.kerf_compensate or pl.angle or pl.mirror:
            # Sagoma erosa/ruotata/specchiata: centra l'etichetta sul contorno.
            lx = (min(u for u, _ in pts) + max(u for u, _ in pts)) / 2.0
            ly = (min(v for _, v in pts) + max(v for _, v in pts)) / 2.0
        else:
            lx, ly = pl.ox + 2.0, pl.oy + 4.0
        msp.add_text(str(s.index + 1), dxfattribs={"height": 8, "layer": "ETICHETTE"}) \
            .set_placement((lx, ly))
    doc.saveas(path)


def write_dima_dxf(path: str, xs, p: Params) -> None:
    """Scrive il DXF della dima a tacche: linea di riferimento e tacche a passo p.

    L'altezza delle tacche è ``p.tacca_h`` (mai superiore a ``p.minz``).
    """
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    msp.add_line((0, 0), (p.width, 0))
    for i, x in enumerate(xs):
        msp.add_line((x, 0), (x, p.tacca_h), dxfattribs={"layer": "TACCHE"})
        msp.add_text(str(i + 1), dxfattribs={"height": 5}).set_placement((x + 1, p.tacca_h + 2))
    doc.saveas(path)


def write_dima_panel_dxf(path: str, placements: list, p: Params) -> None:
    """Scrive un pannello DXF con le dime fisiche nestate (un pannello)."""
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    msp.add_lwpolyline(
        [(0, 0), (p.panel_w, 0), (p.panel_w, p.panel_h), (0, p.panel_h)],
        close=True, dxfattribs={"layer": "PANNELLO"},
    )
    for pl in placements:
        pts = [(pl["ox"] + u, pl["oy"] + v)
               for u, v in pl["poly"].exterior.coords[:-1]]
        msp.add_lwpolyline(pts, close=True, dxfattribs={"layer": "DIME"})
        lx = min(u for u, _ in pts)
        ly = min(v for _, v in pts)
        msp.add_text(pl["label"], dxfattribs={"height": 6, "layer": "ETICHETTE"}) \
            .set_placement((lx + 2.0, ly + 2.0))
    doc.saveas(path)

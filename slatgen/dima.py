"""Dime di montaggio fisiche: base fresata con cave e sponde a pettine.

Convenzione (coerente col resto del tool): con ``kerf_compensate=True`` il DXF
contiene i percorsi centro-utensile; con ``False`` i contorni nominali e
l'offset è demandato al CAM.

Poiché una dima ha sia il contorno esterno sia le cave (fori), i due tipi di
contorno vengono compensati SEPARATAMENTE di ``kerf/2``:

- contorno esterno della striscia: eroso di ``kerf/2``;
- ogni cava/notch (foro aperto sul bordo frontale, esteso oltre il bordo di un
  ``overhang``): erosa di ``kerf/2``, così il taglio sulla linea produce una
  cava larga esattamente ``t + fit``.

- Base: tavola con cave profonde ``dima_slot_len``, una per lamella, a passo ``p``.
- Sponde: due pettini identici (inferiore e superiore) con notch profonde
  ``dima_notch_depth``; i denti riempiono gli spazi ``gap`` tra le lamelle.
"""
from __future__ import annotations

import ezdxf
from shapely import box
from shapely.affinity import translate
from shapely.geometry import Polygon
from shapely.ops import unary_union

from .config import Params


def dima_contours(xs, p: Params, dima: str) -> list:
    """Contorni 2D delle dime fisiche (base e sponde) per il nesting.

    Ritorna una lista di dict ``{"label", "poly" (shapely), "h"}``, una per
    ogni pezzo fisico da tagliare in base alla scelta ``dima``:
    ``"base"`` -> base, ``"sponde"`` -> due sponde, ``"all"`` -> tutto.
    """
    length = p.width + 2.0 * p.margin
    width = p.t + p.dima_fit
    overhang = p.kerf + 5.0
    out = []
    if dima in ("base", "all"):
        height = p.dima_slot_len + p.dima_back
        strip = box(0.0, 0.0, length, height)
        notches = [box(x - width / 2.0, -overhang, x + width / 2.0, p.dima_slot_len)
                   for x in xs]
        out.append({"label": "BASE", "poly": strip.difference(unary_union(notches)),
                    "h": height})
    if dima in ("sponde", "all"):
        height = p.notch_h + p.dima_back
        for name in ("SPONDA INF", "SPONDA SUP"):
            strip = box(0.0, 0.0, length, height)
            notches = [box(x - width / 2.0, -overhang, x + width / 2.0, p.notch_h)
                       for x in xs]
            out.append({"label": name,
                        "poly": strip.difference(unary_union(notches)), "h": height})
    return out


def _validate(p: Params) -> None:
    """Controlla che denti e cave siano fisicamente lavorabili con il kerf."""
    tooth = p.gap - p.dima_fit
    notch = p.t + p.dima_fit
    if tooth <= p.kerf:
        raise ValueError(
            f"dima: i denti del pettine (gap - fit = {tooth:.2f} mm) devono essere "
            f"maggiori del kerf ({p.kerf} mm); aumenta --gap o riduci --kerf."
        )
    if notch <= p.kerf:
        raise ValueError(
            f"dima: le cave (t + fit = {notch:.2f} mm) devono essere maggiori del "
            f"kerf ({p.kerf} mm); aumenta --t o riduci --kerf."
        )


def _offset(poly: Polygon, p: Params) -> Polygon:
    """Erode di ``kerf/2`` se richiesto (percorso centro-utensile)."""
    if not p.kerf_compensate:
        return poly
    out = poly.buffer(-p.kerf / 2.0)
    if out.is_empty or out.geom_type != "Polygon":
        raise ValueError(
            "dima: compensazione kerf impossibile (cava o striscia più sottile "
            "del kerf); verifica --t, --gap, --dima-fit rispetto a --kerf."
        )
    return out


def _write_polygon(msp, poly, layer: str) -> None:
    if poly.geom_type == "Polygon":
        shells = [poly.exterior.coords[:-1]]
    elif poly.geom_type == "MultiPolygon":
        shells = [g.exterior.coords[:-1] for g in poly.geoms]
    else:
        raise ValueError(f"geometria dima inattesa: {poly.geom_type}")
    for shell in shells:
        msp.add_lwpolyline(shell, close=True, dxfattribs={"layer": layer})


def _write_comb(msp, xs, p: Params, depth: float, height: float,
                strip_layer: str, cave_layer: str, dy: float = 0.0) -> None:
    """Scrive una striscia a pettine: contorno esterno + cave aperte sul bordo."""
    length = p.width + 2.0 * p.margin
    width = p.t + p.dima_fit
    overhang = p.kerf + 5.0

    strip = box(0.0, 0.0, length, height)
    notches = [box(x - width / 2.0, -overhang, x + width / 2.0, depth) for x in xs]
    strip = _offset(strip, p)
    notches = [_offset(n, p) for n in notches]

    _write_polygon(msp, translate(strip, 0.0, dy), strip_layer)
    for n in notches:
        _write_polygon(msp, translate(n, 0.0, dy), cave_layer)


def write_dima_base_dxf(path: str, xs, p: Params) -> None:
    """Scrive il DXF della base fresata con cave (un pezzo)."""
    _validate(p)
    height = p.dima_slot_len + p.dima_back
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    _write_comb(msp, xs, p, p.dima_slot_len, height, "BASE", "CAVE")
    msp.add_text("BASE CON CAVE (larghezza cava = t)", dxfattribs={"height": 8, "layer": "ETICHETTE"}) \
        .set_placement((0, height + 4))
    for i, x in enumerate(xs):
        msp.add_text(str(i + 1), dxfattribs={"height": 4, "layer": "ETICHETTE"}) \
            .set_placement((x, height + 4))
    doc.saveas(path)


def write_dima_sponde_dxf(path: str, xs, p: Params) -> None:
    """Scrive il DXF con le due sponde a pettine (identiche, una per estremità).

    L'altezza dei denti è ``p.notch_h`` (mai superiore a ``p.minz``).
    """
    _validate(p)
    height = p.notch_h + p.dima_back
    doc = ezdxf.new("R2010")
    msp = doc.modelspace()
    dy = height + 20.0
    for k, name in enumerate(("SPONDA INFERIORE", "SPONDA SUPERIORE")):
        off = k * dy
        _write_comb(msp, xs, p, p.notch_h, height, "SPONDE", "NOTCH", off)
        msp.add_text(name, dxfattribs={"height": 8, "layer": "ETICHETTE"}) \
            .set_placement((0, off - 8))
    doc.saveas(path)

"""Nesting delle lamelle sul pannello di taglio (packing per righe, verifica esatta).

Tutte le lamelle hanno la stessa altezza (quella del rilievo) e il fronte è
una funzione ``z(y)``: ogni sagoma è una striscia con fronte ondulato e retro
piatto. Il pannello è riempito con righe orizzontali alte quanto il rilievo,
separate da una costola di ``kerf + spacing``.

Dentro una riga le lamelle sono accostate da sinistra a destra; la posizione
minima di ogni lamella è trovata per ricerca binaria verificando con shapely
che la distanza euclidea dalle vicine sia ``>= kerf + spacing``. Questo rende
esatto anche l'incastro dei fronti ondulati, angoli compresi. Per ogni lamella
si provano gli orientamenti 0°/180° e la specchiatura che porta il fronte a
sinistra. Quando una riga non contiene un'altra lamella se ne apre una nuova;
quando non c'è più spazio verticale si apre un nuovo pannello.
"""
from __future__ import annotations

from shapely.affinity import translate
from shapely.geometry import Polygon

from .config import Params
from .geometry import slat_contour, transform_contour
from .models import PanelResult, Placement, Slat

_TOL = 0.01          # tolleranza di posizionamento (mm)
_EPS = 1e-9


def _orientations(p: Params) -> list[tuple[float, bool]]:
    angles = (0.0, 180.0) if p.rotate180 else (0.0,)
    mirrors = (False, True) if p.mirror else (False,)
    return [(a, m) for a in angles for m in mirrors]


def _local_poly(slat: Slat, angle: float, mirror: bool) -> Polygon:
    """Poligono della lamella nel sistema locale, con l'orientamento richiesto."""
    pts = transform_contour(slat_contour(slat), angle, mirror)
    return Polygon([(x, y) for x, y in pts])


def _fits(poly: Polygon, row_polys: list[Polygon], clearance: float) -> bool:
    """True se ``poly`` è ad almeno ``clearance`` da tutte le vicine di riga."""
    for other in row_polys:
        if poly.distance(other) < clearance - _EPS:
            return False
    return True


def _min_tx(local: Polygon, row_oy: float, row_polys: list[Polygon],
            clearance: float, margin: float, inner_right: float):
    """Minima ``tx`` realizzabile per la lamella nella riga corrente.

    La fattibilità è monotona in ``tx`` (la lamella, a tutta altezza, si sposta
    a destra dell'inviluppo delle già piazzate): ricerca binaria + compressione.
    Ritorna ``None`` se la lamella non entra nella riga.
    """
    maxz = local.bounds[2] - local.bounds[0]
    tx_hi = inner_right - maxz
    if tx_hi < margin - 1e-9:
        return None

    def ok(tx):
        return _fits(translate(local, tx, row_oy), row_polys, clearance)

    if not ok(tx_hi):
        return None
    if ok(margin):
        tx = margin
    else:
        lo, hi = margin, tx_hi
        while hi - lo > _TOL:
            mid = (lo + hi) / 2.0
            if ok(mid):
                hi = mid
            else:
                lo = mid
        tx = hi
    # Compressione finale a sinistra (chiude i residui della ricerca binaria).
    for step in (0.5, 0.05):
        while tx - step >= margin - 1e-9 and ok(tx - step):
            tx -= step
    return tx


def _try_place(part, row_oy: float, row_polys: list[Polygon],
               clearance: float, margin: float, inner_right: float):
    """Miglior orientamento e posizione della lamella nella riga corrente."""
    best = None
    for angle, mirror in _orientations(part["p"]):
        local = _local_poly(part["slat"], angle, mirror)
        tx = _min_tx(local, row_oy, row_polys, clearance, margin, inner_right)
        if tx is None:
            continue
        if best is None or tx < best[0]:
            best = (tx, angle, mirror, local)
    if best is None:
        return None
    return best[1], best[2], best[0], best[3]


def nest_pieces(pieces: list, p: Params) -> list:
    """Nesta pezzi generici (dime) su pannelli con packing per righe.

    ``pieces`` è una lista di dict ``{"label", "poly" (shapely), "h"}``.
    Ritorna una lista di pannelli ``{"index", "placements"}`` dove ogni
    placement è ``{"label", "poly" (locale), "ox", "oy"}``.
    """
    if not pieces:
        return []
    clearance = p.kerf + p.spacing
    inner_w = p.panel_w - 2.0 * p.margin
    inner_h = p.panel_h - 2.0 * p.margin
    inner_right = p.panel_w - p.margin
    inner_top = p.panel_h - p.margin

    items = [dict(pc) for pc in pieces]
    for pc in items:
        w = pc["poly"].bounds[2] - pc["poly"].bounds[0]
        h = pc["poly"].bounds[3] - pc["poly"].bounds[1]
        if w > inner_w + 1e-9 or h > inner_h + 1e-9:
            raise ValueError(
                "pannello troppo piccolo per le dime di montaggio "
                "(controlla --panel, --width, --margin)."
            )
    items.sort(key=lambda d: -(d["poly"].bounds[3] - d["poly"].bounds[1]))

    panels = []
    remaining = items
    panel_index = 0
    while remaining:
        panel_index += 1
        placements = []
        next_panel = []
        row_oy = p.margin
        row_h = remaining[0]["poly"].bounds[3] - remaining[0]["poly"].bounds[1]
        row_polys = []
        for pc in remaining:
            poly = pc["poly"]
            tx = _min_tx(poly, row_oy, row_polys, clearance, p.margin, inner_right)
            if tx is not None:
                row_polys.append(translate(poly, tx, row_oy))
                placements.append({"label": pc["label"], "poly": poly,
                                   "ox": tx, "oy": row_oy})
                continue
            h = poly.bounds[3] - poly.bounds[1]
            new_row_oy = row_oy + row_h + clearance
            if new_row_oy + h <= inner_top + 1e-9:
                row_oy = new_row_oy
                row_h = h
                row_polys = []
                tx = _min_tx(poly, row_oy, [], clearance, p.margin, inner_right)
                row_polys.append(translate(poly, tx, row_oy))
                placements.append({"label": pc["label"], "poly": poly,
                                   "ox": tx, "oy": row_oy})
            else:
                next_panel.append(pc)
        panels.append({"index": panel_index, "placements": placements})
        remaining = next_panel
    return panels


def nest(slats: list[Slat], p: Params) -> list[PanelResult]:
    """Dispone tutte le lamelle su uno o più pannelli (packing per righe)."""
    if not slats:
        return []
    clearance = p.kerf + p.spacing
    y_top = slats[0].front[0][1]
    y_bot = slats[0].front[-1][1]
    row_h = y_top - y_bot

    parts = [{"slat": s, "maxz": s.maxz, "p": p} for s in slats]
    parts.sort(key=lambda d: -d["maxz"])

    inner_w = p.panel_w - 2.0 * p.margin
    inner_h = p.panel_h - 2.0 * p.margin
    for part in parts:
        if part["maxz"] > inner_w + 1e-9 or row_h > inner_h + 1e-9:
            raise ValueError(
                "pannello troppo piccolo per le lamelle "
                "(controlla --panel, --width, --height, --margin)."
            )

    inner_right = p.panel_w - p.margin
    inner_top = p.panel_h - p.margin

    panels: list[PanelResult] = []
    remaining = parts
    panel_index = 0
    while remaining:
        panel_index += 1
        placements: list[Placement] = []
        next_panel: list = []
        row_oy = p.margin - y_bot     # quota del bordo basso della riga corrente
        row_polys: list[Polygon] = []
        for part in remaining:
            res = _try_place(part, row_oy, row_polys, clearance, p.margin, inner_right)
            if res is not None:
                angle, mirror, tx, local = res
                row_polys.append(translate(local, tx, row_oy))
                placements.append(Placement(slat=part["slat"], ox=tx, oy=row_oy,
                                            angle=angle, mirror=mirror))
                continue
            # Non entra nella riga corrente: nuova riga, se c'è spazio verticale.
            new_row_oy = row_oy + row_h + clearance
            if new_row_oy + y_top <= inner_top + 1e-9:
                row_oy = new_row_oy
                row_polys = []
                angle, mirror, tx, local = _try_place(part, row_oy, [], clearance,
                                                      p.margin, inner_right)
                row_polys.append(translate(local, tx, row_oy))
                placements.append(Placement(slat=part["slat"], ox=tx, oy=row_oy,
                                            angle=angle, mirror=mirror))
            else:
                # Pannello pieno: la lamella va sul pannello successivo.
                next_panel.append(part)
        panels.append(PanelResult(index=panel_index, placements=placements))
        remaining = next_panel
    return panels

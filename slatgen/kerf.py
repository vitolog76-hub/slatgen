"""Compensazione del kerf (diametro fresa) sulle sagome.

Convenzione: il DXF contiene il *percorso centro-utensile*. Disegnando la
sagoma erosa di ``kerf/2`` e tagliando sulla linea con una fresa di diametro
``kerf``, il pezzo finale ritorna alle dimensioni nominali. Questo vale anche
per il retro piatto a ``z = 0``: resta il riferimento esatto di assemblaggio.
"""
from __future__ import annotations

from shapely.geometry import Polygon

from .config import Params
from .geometry import slat_contour
from .models import Slat


def slat_polygon(slat: Slat) -> Polygon:
    """Poligono shapely della lamella (x = sporgenza ``z``, y = altezza)."""
    pts = slat_contour(slat)
    return Polygon([(p[0], p[1]) for p in pts])


def compensate_kerf(poly: Polygon, kerf: float) -> Polygon:
    """Erode il contorno di ``kerf/2`` per compensare il diametro fresa.

    Raises:
        ValueError: se l'erosione collassa la sagoma (in genere perché lo
            spessore minimo ``minz`` è inferiore al diametro fresa: una zona
            più sottile del kerf viene asportata completamente dalla fresa).
    """
    if kerf <= 0:
        return poly
    out = poly.buffer(-kerf / 2.0)
    if out.is_empty or out.geom_type != "Polygon":
        raise ValueError(
            "compensazione kerf: la sagoma collassa o si spezza; lo spessore minimo "
            f"al retro (minz) deve essere maggiore del diametro fresa (kerf={kerf} mm). "
            "Aumenta --minz o riduci --kerf."
        )
    return out


def polygon_points(poly: Polygon) -> list[tuple[float, float]]:
    """Vertici esterni ``(x, y)`` in ordine, senza il punto di chiusura finale."""
    return [(float(x), float(y)) for x, y in poly.exterior.coords[:-1]]


def cut_contour(slat: Slat, p: Params) -> list[tuple[float, float]]:
    """Contorno di taglio della lamella, con eventuale compensazione kerf.

    Con ``kerf_compensate=False`` restituisce il contorno nominale; con
    ``True`` il contorno eroso di ``kerf/2`` (percorso centro-utensile).
    """
    if not p.kerf_compensate:
        return slat_contour(slat)
    return polygon_points(compensate_kerf(slat_polygon(slat), p.kerf))

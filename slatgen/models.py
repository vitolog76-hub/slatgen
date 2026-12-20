"""Strutture dati condivise: lamella e posizionamento sul pannello."""
from dataclasses import dataclass


@dataclass
class Slat:
    """Una lamella: sagoma 2D chiusa nel piano profilo (z, y).

    ``front`` è la poligonale del fronte, lista di coppie ``(z, y)`` con
    ``y`` decrescente (dal bordo alto al bordo basso del rilievo).
    """

    index: int                          # numero progressivo (0-based)
    x: float                            # centro lungo l'asse di taglio (mm)
    front: list[tuple[float, float]]    # poligonale (z, y) del fronte
    maxz: float                         # sporgenza massima (mm)


@dataclass
class Placement:
    """Lamella posizionata sul pannello di taglio."""

    slat: Slat
    ox: float                           # offset X del contorno (mm)
    oy: float                           # offset Y del contorno (mm)
    angle: float = 0.0                  # rotazione applicata al contorno (0 o 180)
    mirror: bool = False                # specchia il contorno (fronte a sinistra)


@dataclass
class PanelResult:
    """Un pannello di taglio con le lamelle che contiene."""

    index: int                          # numero progressivo del pannello (1-based)
    placements: list[Placement]

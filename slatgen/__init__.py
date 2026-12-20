"""slatgen — da height-map a rilievo a lamelle (slat/louvre relief) per CNC.

Pipeline: height-map -> lamelle 2D -> nesting -> DXF / DXF dima / PNG / STL.
"""
from .config import Params
from .models import PanelResult, Placement, Slat

__version__ = "0.1.0"
__all__ = ["Params", "Slat", "Placement", "PanelResult"]

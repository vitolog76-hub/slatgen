#!/usr/bin/env python3
"""slats.py — Da height-map a rilievo a listelli (louvre/slat relief) per CNC.

Shim retro-compatibile: esegue la CLI del package :mod:`slatgen`.

Esempio:
  python slats.py height.png --width 900 --height 600 --t 18 --gap 12 \\
      --depth 35 --minz 4 --panel 2500x1250 --out rilievo

Generazione di una height-map procedurale:
  python slats.py --demo circles --size 900x600 --rings 6 --out demo.png
"""
from slatgen.cli import main

if __name__ == "__main__":
    main()

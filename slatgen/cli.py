"""Interfaccia a riga di comando (CLI)."""
from __future__ import annotations

import argparse

from . import heightmap as hm
from . import pipeline
from .config import Params


def _parse_panel(text: str) -> tuple[float, float]:
    pw, ph = text.lower().split("x")
    return float(pw), float(ph)


def run_pipeline(heightmap: str, args) -> None:
    """Esegue l'intera pipeline: height-map -> lamelle -> output."""
    pw, ph = _parse_panel(args.panel)
    gap_max = args.gap_max
    if gap_max is None:
        gap_max = 2.0 * args.gap if args.adaptive_gap else args.gap
    if args.adaptive_gap and gap_max <= args.gap:
        raise ValueError("--gap-max deve essere maggiore di --gap con --adaptive-gap")
    p = Params(
        width=args.width, height=args.height, t=args.t, gap=args.gap,
        adaptive_gap=args.adaptive_gap, gap_max=gap_max,
        depth=args.depth, minz=args.minz, panel_w=pw, panel_h=ph,
        kerf=args.kerf, kerf_compensate=args.compensate_kerf,
        spacing=args.spacing, rotate180=not args.no_rotate180,
        mirror=not args.no_mirror,
        smooth=args.smooth, resolution=args.resolution, levels=args.levels,
        dima_slot_len=args.dima_slot_len, dima_notch_depth=args.dima_notch_depth,
        dima_back=args.dima_back, dima_fit=args.dima_fit,
    )
    H = hm.load_heightmap(heightmap)
    res = pipeline.run(p, H, args.out, axis=args.axis,
                       axis_policy=args.axis_policy, dima=args.dima)
    slats = res["slats"]
    gap_desc = f"{p.gap:.0f}..{p.gap_max:.0f}" if p.adaptive_gap else f"{p.gap:.0f}"
    n_panels = sum(1 for k in res["outputs"] if k.startswith("pannello_"))
    print(f"Asse di taglio: {res['axis'].upper()}")
    print(f"Lamelle: {len(slats)}  (t={p.t:.0f} mm, gap {gap_desc} mm)")
    print(f"Pannelli totali (lamelle + dime): {n_panels}")
    dxfs = " | ".join(
        f"{args.out}{'' if i == 1 else f'_{i}'}.dxf" for i in range(1, n_panels + 1)
    )
    dimas = []
    if args.dima in ("tacche", "all"):
        dimas.append(f"{args.out}_dima.dxf")
    if args.dima in ("base", "all"):
        dimas.append(f"{args.out}_base.dxf")
    if args.dima in ("sponde", "all"):
        dimas.append(f"{args.out}_sponde.dxf")
    print(f"Generati: {dxfs} | {' | '.join(dimas)} | "
          f"{args.out}_preview.png | {args.out}_render3d.png | {args.out}_assembly.stl")


def run_demo(args) -> None:
    """Genera una height-map procedurale e la salva su PNG."""
    size = [int(v) for v in args.size.lower().split("x")]
    H = hm.generate(
        pattern=args.demo, size=size, rings=args.rings, decay=args.decay,
        fx=args.fx, fy=args.fy, phase=args.phase, center=tuple(args.center),
        turns=args.turns, spiral_width=args.spiral_width,
    )
    hm.save_heightmap(H, args.out)
    print(f"Height-map '{args.demo}' {size[0]}x{size[1]} px salvata in {args.out}")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(
        description="Da height-map a rilievo a lamelle (slat/louvre relief) per CNC."
    )
    ap.add_argument("heightmap", nargs="?", help="immagine height-map (PNG/JPG)")
    ap.add_argument("--demo", choices=["circles", "waves", "fibonacci"],
                    help="genera una height-map procedurale invece di usare un'immagine")
    ap.add_argument("--size", default="900x600",
                    help="dimensione px della height-map generata (demo)")
    ap.add_argument("--rings", type=float, default=6.0,
                    help="demo circles: numero di anelli")
    ap.add_argument("--decay", type=float, default=1.0,
                    help="demo circles: smorzamento radiale (0 = nessuno)")
    ap.add_argument("--center", type=float, nargs=2, default=(0.5, 0.5),
                    metavar=("CX", "CY"), help="demo circles: centro normalizzato 0..1")
    ap.add_argument("--fx", type=float, default=3.0,
                    help="demo waves: frequenza lungo X")
    ap.add_argument("--fy", type=float, default=2.0,
                    help="demo waves: frequenza lungo Y")
    ap.add_argument("--phase", type=float, default=0.0,
                    help="demo waves: fase (radianti)")
    ap.add_argument("--turns", type=float, default=3.5,
                    help="demo fibonacci: numero di giri della spirale aurea "
                         "(crescita fissa φ per quarto di giro)")
    ap.add_argument("--spiral-width", type=float, default=0.35,
                    help="demo fibonacci: larghezza della cresta (frazione di spira, 0..1)")
    # Parametri del rilievo
    ap.add_argument("--width", type=float, default=900, help="larghezza finale (mm)")
    ap.add_argument("--height", type=float, default=600, help="altezza finale (mm)")
    ap.add_argument("--t", type=float, default=18, help="spessore pannello = larghezza lamella (mm)")
    ap.add_argument("--gap", type=float, default=12, help="spazio d'aria minimo tra lamelle (mm)")
    ap.add_argument("--adaptive-gap", action="store_true",
                    help="gap variabile con la curvatura (da --gap a --gap-max)")
    ap.add_argument("--gap-max", type=float, default=None,
                    help="gap massimo per il passo adattivo (default: 2*gap)")
    ap.add_argument("--axis", choices=["x", "y", "auto"], default="x",
                    help="asse di taglio (auto: scelto con --axis-policy)")
    ap.add_argument("--axis-policy", choices=["min-slats", "max-fidelity"], default="min-slats",
                    help="euristica per la scelta automatica dell'asse")
    ap.add_argument("--depth", type=float, default=35, help="ampiezza del rilievo (mm)")
    ap.add_argument("--minz", type=float, default=4, help="spessore minimo al retro (mm)")
    ap.add_argument("--smooth", type=float, default=0.0,
                    help="sfocatura gaussiana della height-map in pixel (0 = nessuna)")
    ap.add_argument("--resolution", type=int, default=0,
                    help="colonne della height-map (0 = automatica; più alto = più dettaglio)")
    ap.add_argument("--levels", type=int, default=0,
                    help="livelli di grigio quantizzati (0 = continuo; es. 16/64/256 = a gradini)")
    ap.add_argument("--panel", default="2500x1250", help="pannello LxH (mm)")
    ap.add_argument("--kerf", type=float, default=6, help="diametro fresa (mm)")
    ap.add_argument("--compensate-kerf", action="store_true",
                    help="erode le sagome di kerf/2 (DXF = percorso centro-utensile); "
                         "richiede minz > kerf")
    ap.add_argument("--spacing", type=float, default=2.0,
                    help="costola extra di materiale tra le sagome, oltre il kerf (mm)")
    ap.add_argument("--no-rotate180", action="store_true",
                    help="disabilita la rotazione 180° nel nesting")
    ap.add_argument("--no-mirror", action="store_true",
                    help="disabilita la specchiatura (fronte a sinistra) nel nesting")
    ap.add_argument("--dima", choices=["tacche", "base", "sponde", "all"], default="tacche",
                    help="dima di montaggio da generare (default: tacche)")
    ap.add_argument("--dima-slot-len", type=float, default=20.0,
                    help="profondità delle cave della base (mm)")
    ap.add_argument("--dima-notch-depth", type=float, default=30.0,
                    help="profondità delle notch delle sponde (mm)")
    ap.add_argument("--dima-back", type=float, default=20.0,
                    help="fascia piena posteriore di base/sponde (mm)")
    ap.add_argument("--dima-fit", type=float, default=0.0,
                    help="gioco extra tra cava e lamella (mm)")
    ap.add_argument("--out", default="rilievo", help="prefisso file di output")
    args = ap.parse_args(argv)

    try:
        if args.demo:
            run_demo(args)
        elif args.heightmap:
            run_pipeline(args.heightmap, args)
        else:
            ap.error("specifica una heightmap oppure --demo")
    except ValueError as exc:
        ap.exit(1, f"errore: {exc}\n")


if __name__ == "__main__":
    main()

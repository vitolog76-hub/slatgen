"""Parametri di progetto per la generazione del rilievo a lamelle."""
from dataclasses import dataclass


@dataclass
class Params:
    """Tutti i parametri geometrici e di lavorazione del rilievo.

    Tutte le quote sono in millimetri, salvo dove indicato.
    """

    # Dimensioni finali del rilievo
    width: float = 900.0          # larghezza finale (mm)
    height: float = 600.0         # altezza finale (mm)
    # Lamelle
    t: float = 18.0               # spessore pannello = larghezza lamella (mm)
    gap: float = 12.0             # spazio d'aria minimo tra lamelle (mm)
    adaptive_gap: bool = False    # gap variabile con la curvatura locale
    gap_max: float = 12.0         # gap massimo (usato con adaptive_gap)
    depth: float = 35.0           # ampiezza del rilievo (sporgenza max, mm)
    minz: float = 4.0             # spessore minimo al retro (mm)
    # Pannello di taglio (nesting)
    panel_w: float = 2500.0       # larghezza pannello (mm)
    panel_h: float = 1250.0       # altezza pannello (mm)
    kerf: float = 6.0             # diametro fresa: separazione tra sagome (mm)
    margin: float = 10.0          # bordo libero sul pannello (mm)
    kerf_compensate: bool = False  # erode le sagome di kerf/2 (centro-utensile)
    spacing: float = 2.0          # costola extra di materiale oltre il kerf (mm)
    rotate180: bool = True        # consente la rotazione 180° nel nesting
    mirror: bool = True           # consente la specchiatura (fronte a sinistra) nel nesting
    # Campionamento della height-map
    n_samples: int = 250          # punti della poligonale frontale
    smooth: float = 0.0           # sfocatura gaussiana della height-map (pixel)
    resolution: int = 0           # colonne della height-map (0 = automatica)
    levels: int = 0               # livelli di grigio quantizzati (0 = continuo)
    # Dime di montaggio
    dima_slot_len: float = 20.0   # profondità cave della base (mm)
    dima_notch_depth: float = 30.0  # profondità notch delle sponde (mm)
    dima_back: float = 20.0       # fascia piena posteriore di base/sponde (mm)
    dima_fit: float = 0.0         # gioco extra tra cava e lamella (mm)
    dima_tacca: float = 0.0       # altezza tacche dima a tacche (0 = auto = minz)

    @property
    def pitch(self) -> float:
        """Passo tra i piani di sezione (t + gap), in mm."""
        return self.t + self.gap

    @property
    def tacca_h(self) -> float:
        """Altezza delle tacche, mai superiore allo spessore minimo al retro."""
        if self.dima_tacca <= 0:
            return self.minz
        return min(self.dima_tacca, self.minz)

    @property
    def notch_h(self) -> float:
        """Altezza dei denti delle sponde, mai superiore a minz."""
        return min(self.dima_notch_depth, self.minz)

# SlatGen — rilievo a lamelle per CNC

Da una **height-map** (immagine in scala di grigi: bianco = sporgenza massima,
nero = fondo) genera tutti i pezzi 2D per realizzare un **rilievo decorativo a
lamelle verticali** (stile *slat/louvre relief*), pronti per nesting e taglio
su CNC a 3 assi.

Ogni lamella è una sagoma chiusa nel piano Y-Z:

- fronte = curva `z(y) = minz + depth · H(x_i, y)`
- retro = linea piatta a `z = 0`
- testate = segmenti verticali

Le lamelle sono campionate lungo X a passo `t + gap` (o adattivo), nestate su
pannelli, e ricomposte in piedi affiancate; il retro piatto fa da riferimento.

## Avvio rapido (doppio clic)

Dopo aver scaricato/copiato il progetto:

| Sistema | File da cliccare |
|---|---|
| Windows | `SlatGen.bat` |
| macOS | `SlatGen.command` |
| Linux | `SlatGen.sh` |

Al primo avvio creano l'ambiente virtuale e installano le dipendenze (serve
**connessione internet** la prima volta), poi aprono la GUI nel browser su
`http://localhost:8501`.

Serve **Python 3.10+** installato (su Windows: [python.org](https://www.python.org/downloads/),
spuntando *"Add python.exe to PATH"*).

## Avvio manuale

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
streamlit run app.py
```

## Eseguibile senza Python (build automatica)

Il repository include un workflow GitHub Actions
([.github/workflows/build.yml](.github/workflows/build.yml)) che, a ogni tag
`v*` (es. `v1.0.0`), compila con PyInstaller:

- `SlatGen-windows.exe` per Windows
- `SlatGen-linux` per Linux
- `SlatGen-macos.zip` per macOS (contiene `SlatGen.app`)

Gli eseguibili finiscono tra gli **Artifacts** della run di Actions e, se il
trigger è un tag, come **asset della Release**. Si può lanciare a mano dalla
scheda **Actions → build → Run workflow**.

In locale (sullo stesso sistema operativo in cui girerà):

```bash
pip install -r requirements.txt pyinstaller
pyinstaller --clean --noconfirm packaging/SlatGen.spec
# eseguibile in dist/
```

## Riga di comando (CLI)

```bash
# da un'immagine height-map
python -m slatgen immagine.png --width 900 --height 600 --t 18 --gap 12 \
    --depth 35 --minz 4 --dima all --out rilievo

# height-map procedurale (poi usarla come immagine)
python -m slatgen --demo fibonacci --size 900x600 --turns 3.5 --out chiocciola.png
python -m slatgen --demo circles --size 900x600 --rings 6 --out cerchi.png
python -m slatgen --demo waves --size 900x600 --fx 3 --fy 2 --out onde.png
```

Parametri principali (`python -m slatgen --help` per l'elenco completo):

| Opzione | Significato | Def. |
|---|---|---|
| `--width`, `--height` | dimensioni finali del rilievo (mm) | 900, 600 |
| `--t` | spessore pannello = larghezza lamella (mm) | 18 |
| `--gap` | aria minima tra lamelle (mm) | 12 |
| `--adaptive-gap`, `--gap-max` | passo variabile con la curvatura | off |
| `--depth` | sporgenza massima del rilievo (mm) | 35 |
| `--minz` | spessore minimo al retro (mm) | 4 |
| `--panel` | formato pannello per il nesting (LxH) | 2500x1250 |
| `--kerf`, `--compensate-kerf`, `--spacing` | fresa e compensazione centro-utensile | 6, off, 2 |
| `--axis {x,y,auto}`, `--axis-policy` | asse di taglio e euristica | x |
| `--dima {tacche,base,sponde,all}` | dima di montaggio da generare | tacche |
| `--smooth`, `--resolution`, `--levels` | controllo dettaglio della height-map | 0, 0, 0 |

## Output

| File | Contenuto |
|---|---|
| `pannello_N.dxf` | lamelle nestate (e dime, sui pannelli successivi) |
| `dima_tacche.dxf` | dima a tacche (riferimento di marcatura, passo `t+gap`) |
| `dima_base.dxf`, `dima_sponde.dxf` | dime fisiche: base con cave, sponde a pettine |
| `anteprima.png` | vista frontale campionata + assonometria |
| `render_3d.png` | render statico (isometrica, frontale, profilo) |
| `assemblaggio.stl` | assemblaggio 3D (parete + lamelle + dime) |

## Note

- Il **modello 3D ruotabile** nella GUI carica Three.js da CDN: serve internet.
  Tutti gli altri output funzionano offline.
- Il nesting è a righe con verifica esatta della distanza (kerf + costola);
  supporta più pannelli, rotazione 180° e specchiatura.
- La dima a tacche e le sponde a pettine hanno i denti mai più alti dello
  spessore minimo al retro (`minz`).
- **macOS** (app non firmata): scompatta `SlatGen-macos.zip` e apri
  `SlatGen.app`. Se compare *"Apple non è in grado di verificare che SlatGen
  non contenga malware"*: clicca **Fine**, poi **Impostazioni di Sistema →
  Privacy e sicurezza** → scorri fino a *"L'uso di SlatGen è stato bloccato"*
  → **Apri comunque** (su macOS 14 o precedenti: clic destro sull'app → **Apri**).
  In alternativa, da Terminale, una volta sola:
  `xattr -dr com.apple.quarantine /percorso/SlatGen.app`.
- **Windows** (eseguibile non firmato): se compare SmartScreen →
  *Ulteriori informazioni → Esegui comunque*.
- L'eseguibile avvia la GUI su una porta libera a partire da 8501
  (`http://localhost:8501`, poi 8502, …) e apre il browser da solo.

## Struttura

```
app.py                 entry point Streamlit
slats.py               shim retro-compatibile della CLI
slatgen/               package: configurazione, height-map, slats, nesting,
                       kerf, dime, dxf, mesh/STL, render, preview, GUI, CLI
packaging/             entry point + spec PyInstaller
.github/workflows/     build eseguibili (Windows/Linux/macOS)
SlatGen.*              lanciatori doppio-clic
requirements.txt
```

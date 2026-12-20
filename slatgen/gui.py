"""GUI Streamlit: upload/generazione height-map, parametri, preview e download."""
from __future__ import annotations

import base64
import io
import json
import shutil
import tempfile
import zipfile
from dataclasses import asdict

import numpy as np
import streamlit as st
import streamlit.components.v1 as components
from PIL import Image

from . import heightmap as hm
from . import pipeline
from .config import Params


# Viewer 3D interattivo (Three.js + OrbitControls): carica più STL (uno per
# elemento della scena) con colori diversi e permette rotazione/zoom col mouse.
# Richiede connessione internet (CDN per Three.js).
_STL_VIEWER_HTML = """
<div id="c" style="position:absolute;top:0;left:0;width:100%;height:100%"></div>
<script type="importmap">
{"imports":{"three":"https://unpkg.com/three@0.160.0/build/three.module.js",
"three/addons/":"https://unpkg.com/three@0.160.0/examples/jsm/"}}
</script>
<script type="module">
import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {STLLoader} from 'three/addons/loaders/STLLoader.js';

const parts = __PARTS_JSON__;

const container = document.getElementById('c');
const renderer = new THREE.WebGLRenderer({antialias:true});
renderer.setPixelRatio(window.devicePixelRatio);
renderer.setSize(container.clientWidth, container.clientHeight);
container.appendChild(renderer.domElement);

const scene = new THREE.Scene();
scene.background = new THREE.Color(0xf2f0ec);
const camera = new THREE.PerspectiveCamera(45, container.clientWidth/container.clientHeight, 0.1, 100000);

scene.add(new THREE.HemisphereLight(0xffffff, 0x555555, 1.2));
const dl = new THREE.DirectionalLight(0xffffff, 1.4);
dl.position.set(1, 1.5, 2); scene.add(dl);
const dl2 = new THREE.DirectionalLight(0xffffff, 0.4);
dl2.position.set(-1, -0.5, -1); scene.add(dl2);

const box = new THREE.Box3();
parts.forEach(p => {
  const bin = atob(p.b64);
  const bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  const geom = new STLLoader().parse(bytes.buffer);
  geom.computeVertexNormals();
  const mesh = new THREE.Mesh(geom, new THREE.MeshStandardMaterial(
      {color: new THREE.Color(p.color), roughness: 0.85, metalness: 0.0, side: THREE.DoubleSide}));
  scene.add(mesh);
  box.expandByObject(mesh);
});

const center = box.getCenter(new THREE.Vector3());
const size = box.getSize(new THREE.Vector3());
const maxDim = Math.max(size.x, size.y, size.z) || 1;
const d = maxDim * 1.6;
camera.position.set(center.x + d*0.6, center.y + d*0.45, center.z + d*0.7);
camera.near = d/1000; camera.far = d*100;

const controls = new OrbitControls(camera, renderer.domElement);
controls.target.copy(center);
controls.enableDamping = true;
controls.update();

window.addEventListener('resize', () => {
  const c = document.getElementById('c');
  renderer.setSize(c.clientWidth, c.clientHeight);
  camera.aspect = c.clientWidth / c.clientHeight;
  camera.updateProjectionMatrix();
});

function animate(){ requestAnimationFrame(animate); controls.update(); renderer.render(scene, camera); }
animate();
</script>
"""


def _stl_viewer(parts, height: int = 520) -> None:
    """Mostra una scena STL multi-parte in un viewer 3D ruotabile/zoomabile.

    ``parts`` è una lista di coppie ``(percorso_stl, colore_hex)``.
    """
    data = []
    for path, color in parts:
        with open(path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("ascii")
        data.append({"b64": b64, "color": color})
    components.html(
        _STL_VIEWER_HTML.replace("__PARTS_JSON__", json.dumps(data)),
        height=height, scrolling=False)


def _project_zip(res: dict, p, H) -> bytes:
    """Archivio ZIP del progetto: tutti gli output + parametri + height-map."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, path in res["outputs"].items():
            if name.startswith("_"):
                continue
            zf.write(path, arcname=name)
        if p is not None:
            zf.writestr("params.json", json.dumps(asdict(p), indent=2))
        if H is not None:
            img = Image.fromarray((np.clip(H, 0.0, 1.0) * 255.0 + 0.5).astype(np.uint8),
                                  mode="L")
            png = io.BytesIO()
            img.save(png, format="PNG")
            zf.writestr("heightmap.png", png.getvalue())
    return buf.getvalue()


def _load_uploaded(file) -> np.ndarray:
    im = Image.open(file).convert("L")
    return np.asarray(im, dtype=np.float64) / 255.0


def main() -> None:
    st.set_page_config(page_title="SlatGen — rilievo a lamelle", layout="wide")
    st.title("SlatGen — rilievo a lamelle per CNC")
    st.caption("Da una height-map (bianco = sporgenza massima) a sagome 2D nestate, "
               "dima di montaggio e STL di verifica.")

    with st.sidebar:
        st.header("Dimensioni rilievo")
        width = st.number_input("Larghezza (mm)", 50.0, 5000.0, 900.0, 10.0)
        height = st.number_input("Altezza (mm)", 50.0, 5000.0, 600.0, 10.0)

        st.header("Lamelle")
        t = st.slider("Spessore pannello t (mm)", 4.0, 40.0, 18.0, 1.0)
        gap = st.slider("Gap minimo (mm)", 0.0, 60.0, 12.0, 1.0)
        depth = st.slider("Profondità del rilievo (mm)", 1.0, 120.0, 35.0, 1.0)
        minz = st.slider("Spessore minimo al retro (mm)", 1.0, 40.0, 4.0, 1.0)
        smooth = st.slider("Sfocatura height-map (px)", 0.0, 30.0, 0.0, 1.0,
                           help="0 = nessuna; più alto = rilievo più liscio e meno dettagliato")
        resolution = st.slider("Risoluzione height-map (px)", 0, 2000, 0, 50,
                               help="0 = automatica; più alto = più dettaglio spaziale")
        levels = st.selectbox("Livelli di grigio", [0, 8, 16, 32, 64, 128, 256], index=0,
                              help="0 = continuo; es. 16 = rilievo a 16 gradini di profondità")
        adaptive = st.checkbox("Passo adattivo (gap variabile)")
        gap_max = None
        if adaptive:
            gap_max = st.slider("Gap massimo (mm)", gap, 120.0, 2.0 * gap, 1.0)
        axis = st.selectbox("Asse di taglio", ["x", "y", "auto"], index=0)
        policy = st.selectbox("Politica asse auto", ["min-slats", "max-fidelity"], index=0)

        st.header("Taglio e nesting")
        panel = st.text_input("Pannello LxH (mm)", "2500x1250")
        kerf = st.slider("Diametro fresa (mm)", 0.0, 20.0, 6.0, 0.5)
        compensate = st.checkbox("Compensazione kerf (centro-utensile)")
        spacing = st.slider("Costola extra tra sagome (mm)", 0.0, 10.0, 2.0, 0.5)
        rotate180 = st.checkbox("Rotazione 180° nel nesting", value=True)
        mirror = st.checkbox("Specchiatura nel nesting", value=True)

        st.header("Dima di montaggio")
        dima = st.selectbox("Tipo", ["tacche", "base", "sponde", "all"], index=0)
        dima_back = st.slider("Larghezza sponde (mm)", 5.0, 100.0, 20.0, 1.0,
                              help="Parte piatta della sponda contro il muro; "
                                   "i denti restano ≤ spessore minimo al retro.")
        dima_fit = st.slider("Gioco cava-lamella (mm)", 0.0, 2.0, 0.0, 0.1)

    col1, col2 = st.columns(2)
    with col1:
        source = st.radio("Sorgente height-map",
                          ["Carica immagine", "Procedurale (cerchi)",
                           "Procedurale (onde)", "Procedurale (fibonacci)"])
    with col2:
        if source == "Carica immagine":
            up = st.file_uploader("PNG/JPG in scala di grigi", type=["png", "jpg", "jpeg"])
        elif "cerchi" in source:
            rings = st.slider("Anelli", 1, 20, 6)
        elif "onde" in source:
            fx = st.slider("Frequenza X", 1, 20, 3)
            fy = st.slider("Frequenza Y", 1, 20, 2)
        else:  # fibonacci
            turns = st.slider("Spire", 0.5, 12.0, 3.5, 0.5,
                              help="Numero di giri della spirale aurea "
                                   "(crescita fissa φ = 1,618 per quarto di giro)")
            spiral_width = st.slider("Larghezza cresta", 0.05, 0.9, 0.35, 0.05,
                                     help="Spessore della cresta, in frazione di spira (0..1)")

    if st.button("Genera", type="primary"):
        if source == "Carica immagine":
            if up is None:
                st.warning("Carica prima un'immagine height-map.")
                return
            H = _load_uploaded(up)
        else:
            if "cerchi" in source:
                H = hm.generate("circles", size=(int(width), int(height)), rings=rings)
            elif "onde" in source:
                H = hm.generate("waves", size=(int(width), int(height)), fx=fx, fy=fy)
            else:
                H = hm.generate("fibonacci", size=(int(width), int(height)),
                                turns=turns, spiral_width=spiral_width)

        try:
            pw, ph = [float(v) for v in panel.lower().split("x")]
            p = Params(
                width=float(width), height=float(height), t=t, gap=gap,
                adaptive_gap=adaptive, gap_max=(gap_max if adaptive else gap),
                depth=depth, minz=minz, panel_w=pw, panel_h=ph,
                kerf=kerf, kerf_compensate=compensate, spacing=spacing,
                rotate180=rotate180, mirror=mirror, dima_fit=dima_fit,
                dima_back=dima_back,
                smooth=smooth, resolution=int(resolution), levels=int(levels),
            )
        except ValueError:
            st.error("Formato pannello non valido: usa LxH (es. 2500x1250).")
            return

        tmp = tempfile.mkdtemp(prefix="slatgen_")
        try:
            res = pipeline.run(p, H, f"{tmp}/out", axis=axis,
                               axis_policy=policy, dima=dima)
        except ValueError as exc:
            st.error(str(exc))
            return

        old = st.session_state.get("tmp_dir")
        if old:
            shutil.rmtree(old, ignore_errors=True)
        st.session_state["tmp_dir"] = tmp
        st.session_state["result"] = res
        st.session_state["params"] = p
        st.session_state["H"] = H

    # Risultati renderizzati sempre (anche ai rerun, es. dopo il click su un
    # download): persistono in session_state e quindi non spariscono.
    res = st.session_state.get("result")
    if res is not None:
        n_panels = sum(1 for k in res["outputs"] if k.startswith("pannello_"))
        st.success(f"Asse {res['axis'].upper()} — {len(res['slats'])} lamelle "
                   f"su {n_panels} pannello/i.")
        st.image(res["outputs"]["anteprima.png"],
                 caption="Anteprima (vista frontale + assonometria)")

        st.subheader("Modello 3D ruotabile")
        st.caption("Trascina per ruotare, rotella per lo zoom, tasto destro per spostare. "
                   "Parete, base e sponde sono incluse.")
        parts = res["outputs"].get("_scene_parts")
        if parts:
            _stl_viewer(parts)
        else:
            _stl_viewer([(res["outputs"]["assemblaggio.stl"], "#9a6b4f")])

        st.image(res["outputs"]["render_3d.png"],
                 caption="Render statico (isometrica, frontale, profilo)")

        st.subheader("Download")
        st.download_button("Salva progetto (ZIP)",
                           _project_zip(res, st.session_state.get("params"),
                                        st.session_state.get("H")),
                           file_name="progetto_slatgen.zip",
                           mime="application/zip")
        for name, path in res["outputs"].items():
            if name.startswith("_"):
                continue
            with open(path, "rb") as f:
                st.download_button(name, f.read(), file_name=name)

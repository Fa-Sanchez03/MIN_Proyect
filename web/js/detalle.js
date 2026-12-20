// =====================================================================
//  VISOR APARTE DE UNA PIEZA
//  Se abre al hacer clic en una pieza: la muestra sola (versión "alta"),
//  se puede girar y acercar, y al lado va su ficha.
// =====================================================================
import * as THREE from 'three';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { CONFIG } from './config.js';
import { liberarModelo } from './cargador.js';

// Campos de la ficha en el orden en que se muestran:
// [campo en español, campo en inglés, etiqueta ES, etiqueta EN]
const CAMPOS = [
  ['procedencia', 'origin_en', 'Procedencia', 'Origin'],
  ['epoca', 'period_en', 'Época', 'Period'],
  ['material', 'material_en', 'Material', 'Material'],
  ['tecnica', 'technique_en', 'Técnica', 'Technique'],
  ['medidas', null, 'Medidas', 'Dimensions'],
  ['coleccion', null, 'Colección', 'Collection'],
];

const el = {
  panel: document.getElementById('detalle'),
  lienzo: document.getElementById('detalle-lienzo'),
  cargando: document.getElementById('detalle-cargando'),
  titulo: document.getElementById('ficha-titulo'),
  datos: document.getElementById('ficha-datos'),
  descripcion: document.getElementById('ficha-descripcion'),
  cerrar: document.getElementById('detalle-cerrar'),
  idiomas: document.querySelectorAll('[data-idioma]'),
};

let renderer, escena, camara, controles, cargador;
let modelo = null;
let piezaActual = null;
let idioma = CONFIG.idioma;
let alCerrar = () => {};
let pedido = 0; // para ignorar cargas viejas si se abre otra pieza rápido

function iniciar(cargadorCompartido) {
  cargador = cargadorCompartido;
  renderer = new THREE.WebGLRenderer({ canvas: el.lienzo, antialias: true, alpha: true });
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.toneMapping = THREE.NoToneMapping;

  escena = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  escena.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  escena.environmentIntensity = CONFIG.luz_piezas_detalle;
  const sol = new THREE.DirectionalLight(0xffffff, CONFIG.luz_direccional_detalle);
  sol.position.set(2, 3, 2);
  escena.add(sol);

  camara = new THREE.PerspectiveCamera(35, 1, 0.01, 100);
  controles = new OrbitControls(camara, el.lienzo);
  controles.enableDamping = true;
  controles.enablePan = false;
  controles.autoRotate = true;
  controles.autoRotateSpeed = 1.0;
  controles.addEventListener('start', () => { controles.autoRotate = false; });

  el.cerrar.addEventListener('click', cerrarDetalle);
  window.addEventListener('keydown', (e) => { if (e.key === 'Escape' && estaAbierto()) cerrarDetalle(); });
  el.panel.addEventListener('click', (e) => { if (e.target === el.panel) cerrarDetalle(); });
  for (const b of el.idiomas) {
    b.addEventListener('click', () => { idioma = b.dataset.idioma; mostrarFicha(); });
  }
  new ResizeObserver(ajustarTamano).observe(el.lienzo);
}

function ajustarTamano() {
  const w = el.lienzo.clientWidth, h = el.lienzo.clientHeight;
  if (!w || !h) return;
  renderer.setSize(w, h, false);
  camara.aspect = w / h;
  camara.updateProjectionMatrix();
}

export function estaAbierto() {
  return !el.panel.hidden;
}

export function abrirDetalle(pieza, cargadorCompartido, funcionAlCerrar) {
  if (!renderer) iniciar(cargadorCompartido);
  alCerrar = funcionAlCerrar || (() => {});
  piezaActual = pieza;
  el.panel.hidden = false;
  mostrarFicha();
  quitarModelo();
  ajustarTamano();
  el.cargando.hidden = false;

  const miPedido = ++pedido;
  cargador.load(pieza.archivo_detalle, (gltf) => {
    if (miPedido !== pedido || !estaAbierto()) { liberarModelo(gltf.scene); return; }
    modelo = gltf.scene;
    escena.add(modelo);
    encuadrar(modelo);
    el.cargando.hidden = true;
  }, undefined, (error) => {
    console.error('No se pudo cargar', pieza.archivo_detalle, error);
    el.cargando.textContent = 'No se pudo cargar el modelo.';
  });

  renderer.setAnimationLoop(() => {
    controles.update();
    renderer.render(escena, camara);
  });
}

// Pone la cámara a una distancia en la que la pieza se ve completa.
function encuadrar(objeto) {
  const caja = new THREE.Box3().setFromObject(objeto);
  const esfera = caja.getBoundingSphere(new THREE.Sphere());
  const r = Math.max(esfera.radius, 0.01);
  const distancia = r / Math.sin(THREE.MathUtils.degToRad(camara.fov / 2)) * 1.1;
  controles.target.copy(esfera.center);
  camara.position.copy(esfera.center).add(new THREE.Vector3(0, r * 0.35, distancia));
  camara.near = distancia / 100;
  camara.far = distancia * 10;
  camara.updateProjectionMatrix();
  controles.minDistance = r * 0.5;
  controles.maxDistance = distancia * 3;
  controles.autoRotate = true;
  controles.update();
}

function quitarModelo() {
  if (!modelo) return;
  escena.remove(modelo);
  liberarModelo(modelo);
  modelo = null;
}

export function cerrarDetalle() {
  el.panel.hidden = true;
  renderer.setAnimationLoop(null);
  quitarModelo();
  el.cargando.textContent = 'Cargando…';
  alCerrar();
}

// Escribe la ficha en el idioma elegido. Si falta el texto en inglés,
// se usa el español. Se usa textContent (no innerHTML) por seguridad.
function mostrarFicha() {
  const p = piezaActual;
  const f = p.ficha || {};
  const en = idioma === 'en';
  const texto = (es, ing) => (en && ing && f[ing]) || f[es] || '';

  for (const b of el.idiomas) b.classList.toggle('activo', b.dataset.idioma === idioma);
  el.titulo.textContent = texto('titulo', 'title_en') || p.nombre;

  el.datos.replaceChildren();
  for (const [es, ing, etiquetaEs, etiquetaEn] of CAMPOS) {
    const valor = texto(es, ing);
    if (!valor) continue;
    const dt = document.createElement('dt');
    dt.textContent = en ? etiquetaEn : etiquetaEs;
    const dd = document.createElement('dd');
    dd.textContent = valor;
    el.datos.append(dt, dd);
  }
  el.descripcion.textContent = texto('descripcion', 'description_en') ||
    (p.ficha ? '' : (en ? 'No information panel for this piece yet.' : 'Esta pieza todavía no tiene ficha.'));
}

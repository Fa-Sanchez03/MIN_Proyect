// =====================================================================
//  SALA POPOL VUH — programa principal
//  1. Carga la sala (sala.glb) y las piezas (piezas.json + piezas/baja/).
//  2. Navegación: arrastrar para mirar, teclado o control táctil para
//     caminar, clic en el piso para ir ahí.
//  3. Clic en una pieza: se abre el visor aparte (detalle.js).
//  4. Botón de VR para los visores Meta Quest (vr.js).
// =====================================================================
import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { CONFIG } from './config.js';
import { crearCargador } from './cargador.js';
import { abrirDetalle, estaAbierto } from './detalle.js';
import { configurarVR } from './vr.js';

// ---------------------------------------------------------------------
// Escena, cámara y "jugador"
// El jugador es un grupo que se mueve por el piso; la cámara va dentro,
// a la altura de los ojos. (En VR el visor mueve la cámara solo.)
// ---------------------------------------------------------------------
const lienzo = document.getElementById('sala');
const renderer = new THREE.WebGLRenderer({ canvas: lienzo, antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(window.innerWidth, window.innerHeight);
// Para que los colores horneados se vean igual que en Blender:
renderer.outputColorSpace = THREE.SRGBColorSpace;
renderer.toneMapping = THREE.NoToneMapping;

const escena = new THREE.Scene();
escena.background = new THREE.Color(0x000000);

const camara = new THREE.PerspectiveCamera(67, window.innerWidth / window.innerHeight, 0.05, 100);
camara.rotation.order = 'YXZ';
camara.position.set(0, CONFIG.altura_ojos, 0);
const jugador = new THREE.Group();
jugador.position.set(CONFIG.inicio[0], 0, CONFIG.inicio[1]);
jugador.add(camara);
escena.add(jugador);

let giro = THREE.MathUtils.degToRad(CONFIG.mirar_inicio_grados); // izquierda/derecha
let inclinacion = 0;                                             // arriba/abajo

// Luz solo para las piezas (la sala usa material "sin luz" con la luz ya horneada)
const pmrem = new THREE.PMREMGenerator(renderer);
escena.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
escena.environmentIntensity = CONFIG.luz_piezas_sala;

window.addEventListener('resize', () => {
  camara.aspect = window.innerWidth / window.innerHeight;
  camara.updateProjectionMatrix();
  renderer.setSize(window.innerWidth, window.innerHeight);
});

// ---------------------------------------------------------------------
// Carga
// ---------------------------------------------------------------------
const pantallaCarga = document.getElementById('carga');
const barra = document.getElementById('carga-barra');
const textoCarga = document.getElementById('carga-texto');
const manager = new THREE.LoadingManager();
manager.onProgress = (_url, hechos, total) => { barra.style.width = `${(100 * hechos / total).toFixed(0)}%`; };
const cargador = crearCargador(renderer, manager);

const colisionables = []; // paredes, vitrinas y vidrio: no se pueden atravesar
const clicables = [];     // lo que puede recibir un clic (sala sin vidrio + piezas)
let piso = null;

function cargarGLB(url) {
  return new Promise((ok, mal) => cargador.load(url, ok, undefined, mal));
}

async function cargarSala() {
  const gltf = await cargarGLB(CONFIG.archivo_sala);
  const vidrio = new THREE.MeshStandardMaterial({
    color: 0xffffff, roughness: 0.05, metalness: 0, transparent: true,
    opacity: CONFIG.vidrio_opacidad, depthWrite: false, side: THREE.DoubleSide,
  });
  gltf.scene.traverse((o) => {
    if (!o.isMesh) return;
    const nombre = o.name + ' ' + (o.material.name || '');
    if (/vidrio/i.test(nombre)) {
      o.material.dispose();
      o.material = vidrio;   // el vidrio se recrea aquí (no se hornea)
      colisionables.push(o); // bloquea el paso pero NO el clic
      return;
    }
    clicables.push(o);
    if (/piso/i.test(o.name)) piso = o;
    else if (!/techo/i.test(o.name)) colisionables.push(o);
  });
  escena.add(gltf.scene);
}

let listaPiezas = [];
async function cargarPiezas() {
  const datos = await (await fetch(CONFIG.archivo_piezas)).json();
  listaPiezas = datos.piezas;
  await Promise.all(datos.piezas.map(async (p) => {
    try {
      const gltf = await cargarGLB(p.archivo);
      const grupo = gltf.scene;
      grupo.position.fromArray(p.posicion);
      grupo.rotation.set(...p.rotacion.map(THREE.MathUtils.degToRad));
      grupo.scale.setScalar(p.escala);
      grupo.traverse((o) => {
        if (!o.isMesh) return;
        o.userData.pieza = p;
        clicables.push(o);
      });
      escena.add(grupo);
    } catch (error) {
      console.error('No se pudo cargar la pieza', p.id, error);
    }
  }));
}

// ---------------------------------------------------------------------
// Caminar con choques
// Antes de cada paso se lanza un rayo a la altura de las rodillas y del
// pecho; si hay una pared o vitrina demasiado cerca, no se avanza.
// ---------------------------------------------------------------------
const rayo = new THREE.Raycaster();
const cabeza = new THREE.Vector3();

function libre(paso) {
  const largo = paso.length();
  if (largo < 1e-6) return false;
  const dir = paso.clone().normalize();
  camara.getWorldPosition(cabeza);
  for (const altura of [0.3, 1.0]) {
    rayo.set(new THREE.Vector3(cabeza.x, altura, cabeza.z), dir);
    rayo.far = largo + CONFIG.distancia_pared;
    if (rayo.intersectObjects(colisionables, false).length) return false;
  }
  return true;
}

function mover(paso) {
  // Si no se puede en diagonal, se prueba de lado (para "resbalar" por las paredes)
  for (const p of [paso, new THREE.Vector3(paso.x, 0, 0), new THREE.Vector3(0, 0, paso.z)]) {
    if (libre(p)) {
      jugador.position.add(p);
      const L = CONFIG.limites;
      jugador.position.x = THREE.MathUtils.clamp(jugador.position.x, L.xmin, L.xmax);
      jugador.position.z = THREE.MathUtils.clamp(jugador.position.z, L.zmin, L.zmax);
      return true;
    }
  }
  return false;
}

// Gira al jugador alrededor de su cabeza (para VR)
function girar(angulo) {
  const antes = camara.getWorldPosition(new THREE.Vector3());
  giro += angulo;
  jugador.rotation.y = giro;
  jugador.updateMatrixWorld(true);
  const despues = camara.getWorldPosition(new THREE.Vector3());
  jugador.position.x += antes.x - despues.x;
  jugador.position.z += antes.z - despues.z;
}

// Lleva al jugador de golpe a un punto del piso (teletransporte en VR)
function teletransportar(punto) {
  camara.getWorldPosition(cabeza);
  jugador.position.x += punto.x - cabeza.x;
  jugador.position.z += punto.z - cabeza.z;
}

// ---------------------------------------------------------------------
// Teclado, mouse y pantalla táctil
// ---------------------------------------------------------------------
const teclas = new Set();
window.addEventListener('keydown', (e) => { if (!estaAbierto()) teclas.add(e.code); });
window.addEventListener('keyup', (e) => teclas.delete(e.code));
window.addEventListener('blur', () => teclas.clear());

let destino = null;            // punto del piso al que se camina solo
const joystick = { x: 0, y: 0 };
let arrastre = null;           // { id, x, y, movido }
const puntero = new THREE.Vector2();
const etiqueta = document.getElementById('etiqueta');

lienzo.addEventListener('pointerdown', (e) => {
  if (arrastre) return;
  arrastre = { id: e.pointerId, x: e.clientX, y: e.clientY, movido: 0 };
  lienzo.setPointerCapture(e.pointerId);
});
lienzo.addEventListener('pointermove', (e) => {
  if (arrastre && e.pointerId === arrastre.id) {
    const dx = e.clientX - arrastre.x, dy = e.clientY - arrastre.y;
    arrastre.x = e.clientX; arrastre.y = e.clientY;
    arrastre.movido += Math.abs(dx) + Math.abs(dy);
    giro += dx * CONFIG.sensibilidad_mirar;
    inclinacion = THREE.MathUtils.clamp(inclinacion + dy * CONFIG.sensibilidad_mirar, -1.3, 1.3);
    if (arrastre.movido > 6) destino = null;
  } else if (e.pointerType === 'mouse') {
    resaltar(apuntado(e));
  }
});
lienzo.addEventListener('pointerup', (e) => {
  if (!arrastre || e.pointerId !== arrastre.id) return;
  const fueClic = arrastre.movido < 6;
  arrastre = null;
  if (fueClic) alHacerClic(e);
});
lienzo.addEventListener('pointercancel', () => { arrastre = null; });

// Lo que hay debajo del puntero (lo primero que toca el rayo)
function apuntado(e) {
  puntero.set((e.clientX / window.innerWidth) * 2 - 1, -(e.clientY / window.innerHeight) * 2 + 1);
  rayo.setFromCamera(puntero, camara);
  rayo.far = 100;
  return rayo.intersectObjects(clicables, false)[0] || null;
}

function alHacerClic(e) {
  const toque = apuntado(e);
  if (!toque) return;
  const pieza = toque.object.userData.pieza;
  if (pieza) {
    resaltar(null);
    teclas.clear();
    destino = null;
    abrirDetalle(pieza, cargador);
  } else if (toque.object === piso) {
    destino = toque.point.clone();
  }
}

// Al pasar el mouse por una pieza: cursor de mano y su nombre
let resaltada = null;
function resaltar(toque) {
  const pieza = toque && toque.object.userData.pieza;
  if (pieza === resaltada) {
    if (pieza) mostrarEtiqueta();
    return;
  }
  resaltada = pieza || null;
  lienzo.style.cursor = pieza ? 'pointer' : '';
  etiqueta.hidden = !pieza;
  if (pieza) {
    etiqueta.textContent = (pieza.ficha && pieza.ficha.titulo) || pieza.nombre;
    mostrarEtiqueta();
  }
  function mostrarEtiqueta() {
    etiqueta.style.left = `${(puntero.x + 1) / 2 * window.innerWidth}px`;
    etiqueta.style.top = `${(1 - puntero.y) / 2 * window.innerHeight}px`;
  }
}

// Control táctil para caminar (solo aparece en pantallas táctiles)
const palanca = document.getElementById('palanca');
const palancaBola = palanca.querySelector('div');
palanca.addEventListener('pointerdown', (e) => {
  palanca.setPointerCapture(e.pointerId);
  moverPalanca(e);
});
palanca.addEventListener('pointermove', (e) => { if (palanca.hasPointerCapture(e.pointerId)) moverPalanca(e); });
const soltarPalanca = () => { joystick.x = joystick.y = 0; palancaBola.style.transform = ''; };
palanca.addEventListener('pointerup', soltarPalanca);
palanca.addEventListener('pointercancel', soltarPalanca);
function moverPalanca(e) {
  const r = palanca.getBoundingClientRect();
  const radio = r.width / 2;
  let x = (e.clientX - r.left - radio) / radio, y = (e.clientY - r.top - radio) / radio;
  const largo = Math.hypot(x, y);
  if (largo > 1) { x /= largo; y /= largo; }
  joystick.x = x; joystick.y = -y;
  destino = null;
  palancaBola.style.transform = `translate(${x * radio * 0.6}px, ${y * radio * 0.6}px)`;
}

// ---------------------------------------------------------------------
// Cada cuadro
// ---------------------------------------------------------------------
function caminar(dt) {
  let adelante = joystick.y, lado = joystick.x;
  if (teclas.has('KeyW') || teclas.has('ArrowUp')) adelante += 1;
  if (teclas.has('KeyS') || teclas.has('ArrowDown')) adelante -= 1;
  if (teclas.has('KeyD')) lado += 1;
  if (teclas.has('KeyA')) lado -= 1;
  if (teclas.has('ArrowLeft')) giro += 1.8 * dt;
  if (teclas.has('ArrowRight')) giro -= 1.8 * dt;

  const paso = new THREE.Vector3(lado, 0, -adelante);
  if (paso.lengthSq() > 0) {
    destino = null;
    if (paso.length() > 1) paso.normalize();
    paso.applyAxisAngle(THREE.Object3D.DEFAULT_UP, giro).multiplyScalar(CONFIG.velocidad * dt);
    mover(paso);
  } else if (destino) {
    camara.getWorldPosition(cabeza);
    const falta = new THREE.Vector3(destino.x - cabeza.x, 0, destino.z - cabeza.z);
    const distancia = falta.length();
    const avance = Math.min(distancia, CONFIG.velocidad * dt);
    if (distancia < 0.05 || !mover(falta.setLength(avance))) destino = null;
  }
}

let vr = { actualizar() {} };
const reloj = new THREE.Clock();
renderer.setAnimationLoop(() => {
  const dt = Math.min(reloj.getDelta(), 0.1);
  if (estaAbierto()) return; // mientras está abierto el visor aparte, la sala no se dibuja
  if (renderer.xr.isPresenting) {
    vr.actualizar(dt);
  } else {
    caminar(dt);
    camara.rotation.set(-inclinacion, 0, 0);
  }
  jugador.rotation.y = giro;
  renderer.render(escena, camara);
});

// Al salir de VR, la cámara vuelve a la altura de los ojos
renderer.xr.addEventListener('sessionend', () => {
  camara.position.set(0, CONFIG.altura_ojos, 0);
  inclinacion = 0;
});

// ---------------------------------------------------------------------
// Arranque
// ---------------------------------------------------------------------
document.body.classList.toggle('tactil', matchMedia('(pointer: coarse)').matches);
try {
  textoCarga.textContent = 'Cargando la sala…';
  await cargarSala();
  textoCarga.textContent = 'Cargando las piezas…';
  await cargarPiezas();
  pantallaCarga.hidden = true;
  // Enlace directo a una pieza: index.html#pieza=<id> abre su visor aparte
  const abrirDesdeEnlace = () => {
    const id = new URLSearchParams(location.hash.slice(1)).get('pieza');
    const elegida = listaPiezas.find((p) => p.id === id);
    if (elegida) abrirDetalle(elegida, cargador);
  };
  abrirDesdeEnlace();
  window.addEventListener('hashchange', abrirDesdeEnlace);
  vr = await configurarVR({
    renderer, escena, jugador, camara, mover, girar, teletransportar,
    objetivos: () => clicables,
    esPiso: (o) => o === piso,
    piezaDe: (o) => o.userData.pieza,
  });
} catch (error) {
  console.error(error);
  textoCarga.textContent = 'No se pudo cargar la sala. Revise la conexión y recargue la página.';
}

// =====================================================================
//  REALIDAD VIRTUAL (Meta Quest, por WebXR)
//  - Gatillo apuntando al piso: teletransporte.
//  - Gatillo apuntando a una pieza: aparece su ficha flotando al lado.
//  - Palanca izquierda: caminar.  Palanca derecha: girar de 30 en 30°.
// =====================================================================
import * as THREE from 'three';
import { VRButton } from 'three/addons/webxr/VRButton.js';
import { CONFIG } from './config.js';

export async function configurarVR(opc) {
  const { renderer, escena, jugador, camara, objetivos, esPiso, piezaDe, teletransportar, mover, girar } = opc;
  if (!navigator.xr || !(await navigator.xr.isSessionSupported('immersive-vr').catch(() => false))) {
    return { actualizar() {} }; // este dispositivo no tiene VR: no se muestra el botón
  }
  renderer.xr.enabled = true;
  renderer.xr.setReferenceSpaceType('local-floor');
  document.body.appendChild(VRButton.createButton(renderer));

  const rayo = new THREE.Raycaster();
  const rotacion = new THREE.Matrix4();
  const panel = crearPanel();
  escena.add(panel);

  const controles = [0, 1].map((i) => {
    const c = renderer.xr.getController(i);
    const linea = new THREE.Line(
      new THREE.BufferGeometry().setFromPoints([new THREE.Vector3(), new THREE.Vector3(0, 0, -1)]),
      new THREE.LineBasicMaterial({ color: 0xffffff }));
    linea.scale.z = 5;
    c.add(linea);
    c.addEventListener('connected', (e) => { c.userData.gamepad = e.data.gamepad; c.userData.mano = e.data.handedness; });
    c.addEventListener('disconnected', () => { c.userData.gamepad = null; });
    c.addEventListener('selectstart', () => alApretar(c));
    jugador.add(c);
    return c;
  });

  function apuntar(c) {
    rotacion.identity().extractRotation(c.matrixWorld);
    rayo.ray.origin.setFromMatrixPosition(c.matrixWorld);
    rayo.ray.direction.set(0, 0, -1).applyMatrix4(rotacion);
    return rayo.intersectObjects(objetivos(), false)[0];
  }

  function alApretar(c) {
    const toque = apuntar(c);
    if (!toque) { panel.visible = false; return; }
    const pieza = piezaDe(toque.object);
    if (pieza) mostrarFicha(pieza, toque.point);
    else if (esPiso(toque.object)) { panel.visible = false; teletransportar(toque.point); }
  }

  function mostrarFicha(pieza, punto) {
    dibujarPanel(panel, pieza);
    const ojos = camara.getWorldPosition(new THREE.Vector3());
    // El panel va entre el visitante y la pieza, a 60 cm de la pieza y a la altura de los ojos
    const haciaOjos = ojos.clone().sub(punto).setY(0).normalize();
    panel.position.copy(punto).addScaledVector(haciaOjos, 0.6);
    panel.position.y = ojos.y - 0.1;
    panel.lookAt(ojos.x, panel.position.y, ojos.z);
    panel.visible = true;
  }

  let girando = false;
  function actualizar(dt) {
    if (!renderer.xr.isPresenting) return;
    for (const c of controles) {
      const g = c.userData.gamepad;
      if (!g || g.axes.length < 4) continue;
      const x = g.axes[2], y = g.axes[3];
      if (c.userData.mano === 'left' && Math.hypot(x, y) > 0.15) {
        // Caminar hacia donde se mira
        const adelante = camara.getWorldDirection(new THREE.Vector3()).setY(0).normalize();
        const derecha = new THREE.Vector3(-adelante.z, 0, adelante.x);
        const paso = adelante.multiplyScalar(-y).add(derecha.multiplyScalar(x));
        mover(paso.multiplyScalar(CONFIG.velocidad * dt));
      }
      if (c.userData.mano === 'right') {
        if (!girando && Math.abs(x) > 0.6) { girar(-Math.sign(x) * Math.PI / 6); girando = true; }
        if (Math.abs(x) < 0.3) girando = false;
      }
    }
  }
  return { actualizar };
}

// Panel flotante: un plano con un dibujo (canvas) con la ficha.
function crearPanel() {
  const lienzo = document.createElement('canvas');
  lienzo.width = 1024; lienzo.height = 640;
  const textura = new THREE.CanvasTexture(lienzo);
  textura.colorSpace = THREE.SRGBColorSpace;
  const panel = new THREE.Mesh(
    new THREE.PlaneGeometry(0.8, 0.5),
    new THREE.MeshBasicMaterial({ map: textura, transparent: true }));
  panel.visible = false;
  panel.userData.lienzo = lienzo;
  return panel;
}

function dibujarPanel(panel, pieza) {
  const lienzo = panel.userData.lienzo;
  const ctx = lienzo.getContext('2d');
  const f = pieza.ficha || {};
  ctx.clearRect(0, 0, lienzo.width, lienzo.height);
  ctx.fillStyle = 'rgba(20, 16, 12, 0.92)';
  ctx.beginPath(); ctx.roundRect(0, 0, lienzo.width, lienzo.height, 32); ctx.fill();
  ctx.fillStyle = '#f3e6c8';
  ctx.font = 'bold 52px sans-serif';
  let y = escribir(ctx, f.titulo || pieza.nombre, 48, 90, 928, 60);
  ctx.fillStyle = '#d9c9a3';
  ctx.font = '32px sans-serif';
  for (const valor of [f.procedencia, f.epoca, f.material]) {
    if (valor) y = escribir(ctx, valor, 48, y + 12, 928, 40);
  }
  ctx.fillStyle = '#ffffff';
  ctx.font = '30px sans-serif';
  escribir(ctx, f.descripcion || '', 48, y + 30, 928, 40, lienzo.height - 30);
  panel.material.map.needsUpdate = true;
}

// Escribe texto partiéndolo en líneas; devuelve la altura donde terminó.
function escribir(ctx, texto, x, y, ancho, alto, limite = Infinity) {
  let linea = '';
  for (const palabra of String(texto).split(' ')) {
    const prueba = linea ? linea + ' ' + palabra : palabra;
    if (ctx.measureText(prueba).width > ancho && linea) {
      if (y > limite) return y;
      ctx.fillText(linea, x, y); y += alto; linea = palabra;
    } else linea = prueba;
  }
  if (linea && y <= limite) { ctx.fillText(linea, x, y); y += alto; }
  return y;
}

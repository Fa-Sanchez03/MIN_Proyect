// =====================================================================
//  AJUSTES DEL VISOR
//  Aquí están todos los números que se pueden cambiar a ojo sin tocar
//  el resto del código. Después de cambiar algo, recargar la página.
// =====================================================================

// Versión de three.js que se descarga del CDN gratuito (jsDelivr).
// Si se cambia, cambiarla también en el "importmap" de index.html.
const THREE_VERSION = '0.170.0';
const CDN = `https://cdn.jsdelivr.net/npm/three@${THREE_VERSION}/examples/jsm/libs`;

export const CONFIG = {
  // --- Archivos ---
  archivo_sala: 'sala.glb',
  archivo_piezas: 'piezas.json',
  decodificador_draco: `${CDN}/draco/gltf/`,
  decodificador_ktx2: `${CDN}/basis/`,

  // --- Visitante ---
  altura_ojos: 1.6,            // metros
  inicio: [0, 0.5],            // posición inicial (x, z) en metros: entrada del pasillo
  mirar_inicio_grados: 0,      // 0 = mirando hacia el mural del fondo
  velocidad: 2.0,              // metros por segundo al caminar
  distancia_pared: 0.35,       // qué tan cerca de una pared o vitrina se puede llegar
  // Caja de seguridad: el visitante nunca sale de aquí (metros, coordenadas three.js)
  limites: { xmin: -7.7, xmax: 7.7, zmin: -30.7, zmax: 3.9 },
  sensibilidad_mirar: 0.0035,  // cuánto gira la vista al arrastrar

  // --- Luz de las piezas ---
  // La sala ya trae su luz horneada; las piezas no, así que se iluminan aquí.
  luz_piezas_sala: 0.9,        // intensidad del entorno sobre las piezas en la sala
  luz_piezas_detalle: 1.0,     // intensidad del entorno en el visor aparte
  luz_direccional_detalle: 1.5,

  // --- Vidrio de las vitrinas ---
  vidrio_opacidad: 0.10,

  // --- Idioma inicial de las fichas: 'es' o 'en' ---
  idioma: 'es',
};

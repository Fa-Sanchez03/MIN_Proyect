// Cargador de modelos GLB, con soporte para archivos comprimidos
// (Draco para la geometría y KTX2 para las texturas).
// Si un GLB no viene comprimido, también se carga sin problema.
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { DRACOLoader } from 'three/addons/loaders/DRACOLoader.js';
import { KTX2Loader } from 'three/addons/loaders/KTX2Loader.js';
import { CONFIG } from './config.js';

export function crearCargador(renderer, manager) {
  const draco = new DRACOLoader().setDecoderPath(CONFIG.decodificador_draco);
  const ktx2 = new KTX2Loader().setTranscoderPath(CONFIG.decodificador_ktx2).detectSupport(renderer);
  return new GLTFLoader(manager).setDRACOLoader(draco).setKTX2Loader(ktx2);
}

// Libera la memoria de la tarjeta de video que usa un modelo.
export function liberarModelo(objeto) {
  objeto.traverse((o) => {
    if (!o.isMesh) return;
    o.geometry.dispose();
    const mats = Array.isArray(o.material) ? o.material : [o.material];
    for (const m of mats) {
      for (const valor of Object.values(m)) {
        if (valor && valor.isTexture) valor.dispose();
      }
      m.dispose();
    }
  });
}

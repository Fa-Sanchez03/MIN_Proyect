"""Servidor local para probar la página de web/ en el navegador.

Uso (con el Python que trae Blender, no hace falta instalar nada):
  & "C:\\Program Files\\Blender Foundation\\Blender 5.2\\5.2\\python\\bin\\python.exe" scripts/servidor_local.py
y abrir http://localhost:8000 . Se detiene con Ctrl+C.

- Sirve la carpeta web/ (lo mismo que se publicará en GitHub Pages).
- Si un archivo .glb no está en web/ todavía (porque falta comprimirlo),
  lo toma de exportar/ (los GLB crudos). Así se puede probar el visor
  antes de la compresión. GitHub Pages NO hace esto: allá deben estar en web/.
- Abrir la página con doble clic (file://) no funciona: los navegadores
  bloquean los módulos de JavaScript así. Por eso hace falta el servidor.
"""
import functools
import http.server
import os
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WEB = os.path.join(RAIZ, "web")
EXPORTAR = os.path.join(RAIZ, "exportar")
PUERTO = int(sys.argv[1]) if len(sys.argv) > 1 else 8000


class Manejador(http.server.SimpleHTTPRequestHandler):
    # Windows a veces anuncia .js como texto plano, y entonces el navegador no lo ejecuta
    extensions_map = {
        **http.server.SimpleHTTPRequestHandler.extensions_map,
        ".js": "text/javascript",
        ".json": "application/json",
        ".glb": "model/gltf-binary",
        ".ktx2": "image/ktx2",
        ".wasm": "application/wasm",
    }

    def translate_path(self, path):
        ruta = super().translate_path(path)
        if not os.path.exists(ruta) and ruta.endswith(".glb"):
            relativa = os.path.relpath(ruta, WEB)
            alternativa = os.path.join(EXPORTAR, relativa)
            if not relativa.startswith("..") and os.path.exists(alternativa):
                return alternativa
        return ruta

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")  # siempre la versión más nueva al recargar
        super().end_headers()


if __name__ == "__main__":
    servidor = http.server.ThreadingHTTPServer(("127.0.0.1", PUERTO), functools.partial(Manejador, directory=WEB))
    print(f"Sala virtual en http://localhost:{PUERTO}  (Ctrl+C para detener)")
    servidor.serve_forever()

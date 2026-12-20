"""
GENERAR piezas.json — junta en un solo archivo lo que el visor web necesita de cada pieza.

  blender -b --factory-startup --python scripts/generar_piezas_json.py

Lee:   datos/piezas_base.json (qué piezas hay), datos/fichas.json (su información),
       exportar/posiciones.json (dónde va cada una; lo genera exportar.py).
Escribe: web/piezas.json

Para cambiar el texto de una ficha: editar datos/fichas.json y volver a correr este script
(un segundo). Para mover o girar una pieza a mano (por ejemplo, un escaneo nuevo): editar
'posicion', 'rotacion' (grados, en three.js) o 'escala' directamente en web/piezas.json.
OJO: volver a correr este script sobrescribe web/piezas.json; los cambios a mano de posición
se pierden. Para que duren, anotarlos en 'ajustes' de datos/piezas_base.json (ver abajo).
"""
import json
import os

CARPETA = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def leer(ruta):
    with open(os.path.join(CARPETA, ruta), encoding="utf-8") as f:
        return json.load(f)


def main():
    base = leer("datos/piezas_base.json")["piezas"]
    fichas = leer("datos/fichas.json")
    posiciones = leer("exportar/posiciones.json")["piezas"]
    piezas = []
    sin_ficha = []
    for pz in base:
        pid = pz["id"]
        ficha = fichas.get(pz["ficha"]) if pz["ficha"] else None
        if ficha is None:
            sin_ficha.append(pid)
            ficha = {"titulo": pz.get("nombre", pid)}
        pos = posiciones[pid]
        ajuste = pz.get("ajustes", {})  # p. ej. {"rotacion": [0, 90, 0], "escala": 0.01}
        piezas.append({
            "id": pid,
            "archivo": f"piezas/baja/{pid}.glb",       # el que se carga en la sala
            "archivo_detalle": f"piezas/alta/{pid}.glb",  # el del visor aparte
            "posicion": ajuste.get("posicion", pos["posicion"]),
            "rotacion": ajuste.get("rotacion", pos["rotacion"]),
            "escala": ajuste.get("escala", pos["escala"]),
            "tamano_m": pos["tamano_m"],
            "nombre": ficha.get("titulo", pid),
            "ficha": {k: v for k, v in ficha.items() if v},  # solo los campos con texto
        })
    os.makedirs(os.path.join(CARPETA, "web"), exist_ok=True)
    with open(os.path.join(CARPETA, "web", "piezas.json"), "w", encoding="utf-8") as f:
        json.dump({"_nota": "Generado por scripts/generar_piezas_json.py. Posición en metros, "
                            "punto de abajo al centro de la pieza; rotación en grados (X, Y, Z).",
                   "piezas": piezas}, f, ensure_ascii=False, indent=1)
    print(f"web/piezas.json: {len(piezas)} piezas")
    print(f"Sin ficha (usan nombre provisional): {', '.join(sin_ficha) or 'ninguna'}")


main()

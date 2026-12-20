"""
ETAPA 2 — Mapas UV para hornear (museo_parte14.blend -> museo_parte15.blend)

Qué hace (sin hornear nada):
  1. Reduce Leon_Coronado con Decimate (DECIMAR_LEON) ANTES de desplegar, para que tenga menos islas.
  2. Sala: reparte los objetos "sala" en atlas (grupos que comparten UNA textura) según
     ATLAS_SALA. Cada objeto recibe un UV nuevo "Horneado"; los de un mismo atlas se empacan
     juntos (es lo que permite que compartan una sola textura de color + luz).
  3. Piezas: una textura por OBJETO.
       - Si el objeto ya tiene UV y NO tiene islas encimadas: se COPIA a "Horneado" tal cual.
       - Si no tiene UV, o el suyo tiene islas encimadas (UV para repetir texturas):
         Smart UV Project + empaque por cajas (AABB).
  4. Los mapas UV originales NO se borran ni cambian.
  5. Escribe en el log cada objeto ANTES de procesarlo y el tiempo que tardó, para ver cuál es lento.

Uso:
  blender -b museo_parte14.blend --python scripts/etapa2_uvs.py
"""
import math
import os
import sys
import time

import bpy

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import comun  # noqa: E402

ENTRADA = "museo_parte14.blend"
SALIDA = "museo_parte15.blend"
p = comun.Reporte("etapa2_uvs")

# Proporción de Decimate para Leon_Coronado (None = no tocar). Ver reportes/propuesta_leon.png
DECIMAR_LEON = 0.35

MARGEN_PX = 8  # margen entre islas, en píxeles de la textura final


def _n(o):
    return o.name.split(".")[0]


# Atlas de la sala: (nombre, resolución, regla). El primero que coincide se queda con el objeto.
ATLAS_SALA = [
    ("fichas",   4096, lambda o: o.users_collection[0].name == "Fichas_Pared"),
    # El panel de texto grande (1.10 x 1.19 m, imagen de 2200 x 2380 px) va solo en su atlas.
    # En "muros" le tocaban 157 px/m y el texto salía ilegible; aquí queda con ~1700 px/m.
    ("poster",   2048, lambda o: _n(o) == "Poster_PopolVuh"),
    ("murales",  4096, lambda o: _n(o) in ("Mural_Fondo", "Mural_Glifos", "Mural_Serpiente", "Glifos_Dintel")),
    ("azulejos", 2048, lambda o: _n(o).startswith(("Franja", "Azulejo"))),
    ("piso",     4096, lambda o: _n(o) == "Piso"),
    ("techo",    2048, lambda o: _n(o).startswith("Techo")),
    ("vitrinas", 4096, lambda o: _n(o).startswith("V_") or o.users_collection[0].name == "Piezas"),
    ("muros",    4096, lambda o: True),
]


def tamano_pieza(area_m2):
    if area_m2 < 0.03:
        return 1024
    if area_m2 < 0.25:
        return 2048
    return 4096


def area(objs):
    return sum(pl.area for o in objs for pl in o.data.polygons)


class Cronometro:
    """Escribe el nombre antes de empezar (si se cuelga, se sabe en cuál) y el tiempo al terminar."""
    def __init__(self, etiqueta):
        self.etiqueta = etiqueta

    def __enter__(self):
        print(f"    -> {self.etiqueta} ...", flush=True)
        self.t0 = time.time()

    def __exit__(self, *a):
        p(f"    {self.etiqueta}: {time.time() - self.t0:.1f} s")


def capa_horneado(o, copiar_de_render):
    """Crea el UV 'Horneado'. Si copiar_de_render, copia el UV que usan las texturas."""
    uvs = o.data.uv_layers
    render_original = next((u.name for u in uvs if u.active_render), None)
    if comun.UV_HORNEADO in uvs:
        uvs.remove(uvs[comun.UV_HORNEADO])
    if copiar_de_render and render_original:
        uvs.active = uvs[render_original]  # uv_layers.new() copia la capa activa
    capa = uvs.new(name=comun.UV_HORNEADO, do_init=True)
    uvs.active = capa
    if render_original:
        uvs[render_original].active_render = True  # las texturas existentes no cambian
    return capa


def editar(objs):
    bpy.ops.object.mode_set(mode="OBJECT")
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.hide_set(False)
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.mode_set(mode="EDIT")
    bpy.ops.mesh.reveal()
    bpy.ops.mesh.select_all(action="SELECT")


def smart_project(o, resolucion):
    editar([o])
    bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=MARGEN_PX / resolucion,
                             # False: si no, deforma las islas según la proporción de la imagen del material
                             correct_aspect=False, scale_to_bounds=False)
    bpy.ops.object.mode_set(mode="OBJECT")


def empacar(objs, resolucion):
    editar(objs)
    bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(rotate=True, shape_method="AABB",
                            margin_method="FRACTION", margin=MARGEN_PX / resolucion)
    bpy.ops.object.mode_set(mode="OBJECT")


def uso_uv(objs):
    """Suma del área de las islas en el cuadro 0–1 y si algo quedó fuera.
    Si la suma pasa de 1, hay islas encimadas seguro."""
    total, fuera = 0.0, False
    for o in objs:
        uv = o.data.uv_layers[comun.UV_HORNEADO].uv
        for pl in o.data.polygons:
            pts = [uv[i].vector for i in pl.loop_indices]
            a = 0.0
            for i in range(len(pts)):
                x1, y1 = pts[i]
                x2, y2 = pts[(i + 1) % len(pts)]
                a += x1 * y2 - x2 * y1
                if not (-1e-4 <= x1 <= 1.0001 and -1e-4 <= y1 <= 1.0001):
                    fuera = True
            total += abs(a) / 2
    return total, fuera


def decimar_leon():
    if DECIMAR_LEON is None:
        p("== 1. Leon_Coronado: sin cambios ==")
        return
    leon = bpy.data.objects["Leon_Coronado"]
    antes = comun.contar_tris(leon)
    with Cronometro("Decimate Leon_Coronado"):
        m = leon.modifiers.new("Decimate", "DECIMATE")
        m.ratio = DECIMAR_LEON
        bpy.context.view_layer.objects.active = leon
        bpy.ops.object.modifier_apply(modifier=m.name)
    p(f"== 1. Leon_Coronado: {antes:,} -> {comun.contar_tris(leon):,} triángulos (ratio {DECIMAR_LEON}) ==")


def sala():
    p("== 2. Atlas de la sala ==")
    grupos = {nombre: [] for nombre, _, _ in ATLAS_SALA}
    for o in comun.objetos_por_rol("sala"):
        for nombre, _, regla in ATLAS_SALA:
            if regla(o):
                grupos[nombre].append(o)
                break
    resumen = []
    for nombre, res, _ in ATLAS_SALA:
        objs = grupos[nombre]
        if not objs:
            continue
        p(f"  [{nombre}] {len(objs)} objetos")
        for o in objs:
            with Cronometro(f"{o.name} ({len(o.data.polygons)} caras)"):
                capa_horneado(o, copiar_de_render=False)
                smart_project(o, res)
            o["atlas"], o["atlas_res"] = nombre, res
        with Cronometro(f"empacar atlas {nombre}"):
            empacar(objs, res)
        a = area(objs)
        uso, fuera = uso_uv(objs)
        resumen.append(f"  {nombre:10s} {res:5d} {len(objs):5d} {a:9.2f} "
                       f"{math.sqrt(res * res * uso / a):6.0f} {uso:7.0%}" + ("  ¡fuera del cuadro!" if fuera else ""))
    p(f"  {'atlas':10s} {'res':>5s} {'objs':>5s} {'área m²':>9s} {'px/m':>6s} {'uso UV':>7s}")
    for linea in resumen:
        p(linea)


def piezas():
    p("== 3. Piezas (una textura por objeto) ==")
    base = comun.leer_json("piezas_base.json")
    filas = []
    for pieza in base["piezas"]:
        for nombre in pieza["objetos"]:
            o = bpy.data.objects[nombre]
            a = area([o])
            res = tamano_pieza(a)
            tenia_uv = len(o.data.uv_layers) > 0
            origen = "nuevo"
            with Cronometro(f"{o.name} ({len(o.data.polygons)} caras)"):
                capa_horneado(o, copiar_de_render=tenia_uv)
                if tenia_uv:
                    uso_previo, fuera_previo = uso_uv([o])
                    if uso_previo <= 1.001 and not fuera_previo:
                        origen = "existente"  # el UV de siempre sirve tal cual
                    else:
                        # UV hecho para repetir texturas (islas encimadas): no sirve para hornear
                        origen = f"nuevo (antes {uso_previo:.0%})"
                if origen.startswith("nuevo"):
                    smart_project(o, res)
                    empacar([o], res)
            o["atlas"] = f"pieza_{pieza['id']}__{o.name}"
            o["atlas_res"] = res
            uso, fuera = uso_uv([o])
            aviso = ""
            if uso > 1.001:
                aviso = "  ¡islas encimadas!"
            elif fuera:
                aviso = "  ¡fuera del cuadro 0–1!"
            filas.append(f"  {o.name:26s} {origen:20s} {res:5d} "
                         f"{comun.contar_tris(o):8,d} {uso:6.0%}{aviso}")
    p(f"  {'objeto':26s} {'UV':20s} {'res':>5s} {'tris':>8s} {'uso':>6s}")
    malos = [f for f in filas if "¡" in f]
    if malos:
        raise RuntimeError(f"{len(malos)} piezas siguen con UV encimado o fuera del cuadro; no se guarda.")
    for f in filas:
        p(f)


def main():
    comun.verificar_entrada(ENTRADA)
    t0 = time.time()
    decimar_leon()
    sala()
    piezas()
    sin_uv = [o.name for o in bpy.data.objects
              if o.get("rol") in ("sala", "pieza") and comun.UV_HORNEADO not in o.data.uv_layers]
    p(f"== Objetos sala/pieza sin UV '{comun.UV_HORNEADO}': {sin_uv or 'ninguno'} ==")
    p(f"== Tiempo total: {time.time() - t0:.0f} s ==")
    if sin_uv:
        raise RuntimeError("Faltan UV; no se guarda.")
    p.guardar()
    comun.guardar_como(SALIDA)


main()

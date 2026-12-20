"""
Investigación (solo lectura) de los puntos pendientes antes de preparar la escena:
  - Paneles_Info_XR y Fichas_Pared: ¿qué contienen? (propiedades, textos, imágenes)
  - Objetos *_Fondo: tamaño, posición y material
  - Textos guardados dentro del .blend
  - Opciones de denoise disponibles para el horneado en esta versión de Blender
  - Prueba de Decimate sobre Leon_Coronado (sin guardar)
  - Relaciones padre/hijo y mallas compartidas

Uso: blender -b museo_parte13.blend --python scripts/investigar_pendientes.py -- <carpeta_salida>
"""
import os
import sys
import bpy

salida = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else os.path.join(
    os.path.dirname(bpy.data.filepath), "reportes", "investigacion")
os.makedirs(salida, exist_ok=True)
out = []


def p(t=""):
    print(t)
    out.append(str(t))


def props(idb):
    return {k: idb[k] for k in idb.keys() if not k.startswith("_")}


def imagenes_de(obj):
    res = []
    for s in obj.material_slots:
        m = s.material
        if m and m.node_tree:
            for n in m.node_tree.nodes:
                if n.bl_idname == "ShaderNodeTexImage" and n.image:
                    res.append(n.image.name)
    return res


# 1. Paneles y fichas
for nombre_col in ("Paneles_Info_XR", "Fichas_Pared"):
    col = bpy.data.collections.get(nombre_col)
    p(f"=== {nombre_col} ===")
    for o in sorted(col.objects, key=lambda o: o.name):
        p(f"{o.name} [{o.type}] padre={o.parent.name if o.parent else None} "
          f"props_obj={props(o)} props_malla={props(o.data) if o.data else {}} "
          f"imgs={imagenes_de(o)} dims={tuple(round(d, 3) for d in o.dimensions)}")

# Exportar algunas imágenes para mirarlas
for nombre in ("Panel_caliz.jpg", "Ficha_caliz.jpg", "Panel_vasija_cuyamel.jpg", "fondo.png", "pasillo.png"):
    img = bpy.data.images.get(nombre)
    if img:
        destino = os.path.join(salida, nombre)
        with open(destino, "wb") as f:
            f.write(img.packed_file.data)
        p(f"imagen exportada: {destino}")

# 2. Textos internos
p("=== Textos dentro del .blend ===")
for t in bpy.data.texts:
    p(f"{t.name}: {len(t.lines)} líneas")
    with open(os.path.join(salida, "texto_" + t.name.replace("/", "_") + ".txt"), "w", encoding="utf-8") as f:
        f.write(t.as_string())

# 3. Propiedades de escena y piezas
p("=== Propiedades personalizadas ===")
p(f"escena: {props(bpy.context.scene)}")
for o in bpy.data.collections["Piezas"].objects:
    if props(o):
        p(f"{o.name}: {props(o)}")

# 4. Fondos
p("=== Objetos _Fondo y _Estante ===")
for o in sorted(bpy.data.objects, key=lambda o: o.name):
    if o.name.split(".")[0].endswith(("_Fondo", "_Estante")):
        m = o.material_slots[0].material if o.material_slots else None
        detalle = ""
        if m and m.node_tree:
            for n in m.node_tree.nodes:
                if n.bl_idname == "ShaderNodeBsdfPrincipled":
                    vals = {}
                    for k in ("Base Color", "Roughness", "Transmission Weight", "Alpha", "IOR"):
                        s = n.inputs.get(k)
                        if s is not None:
                            v = s.default_value
                            vals[k] = tuple(round(x, 2) for x in v) if hasattr(v, "__len__") else round(v, 2)
                    detalle = str(vals)
            detalle += f" blend={getattr(m, 'surface_render_method', '?')}"
        p(f"{o.name}: padre={o.parent.name if o.parent else None} dims={tuple(round(d, 3) for d in o.dimensions)} "
          f"escala={tuple(round(s, 3) for s in o.scale)} mat={m.name if m else None} {detalle}")

# Vidrio: detalle de cada material
p("=== Materiales de vidrio ===")
for m in bpy.data.materials:
    if m.name.startswith(("Vidrio", "V_Leon_Vidrio", "P_Acrilico")):
        nodos = [(n.bl_idname, {i.name: (tuple(round(x, 2) for x in i.default_value) if hasattr(i.default_value, '__len__') else round(i.default_value, 3))
                               for i in n.inputs if hasattr(i, 'default_value') and not i.is_linked and i.name in ('Base Color', 'Color', 'Roughness', 'Transmission Weight', 'Alpha', 'IOR')})
                 for n in m.node_tree.nodes]
        p(f"{m.name}: usuarios={m.users} {nodos}")

# 5. Denoise para horneado
p("=== Opciones de denoise / bake ===")
bs = bpy.context.scene.render.bake
p("BakeSettings: " + ", ".join(prop.identifier for prop in bs.bl_rna.properties))
cy = bpy.context.scene.cycles
p("Cycles (denoise/bake): " + ", ".join(prop.identifier for prop in cy.bl_rna.properties
                                        if any(k in prop.identifier for k in ("denois", "bake"))))
p("Operador bake: " + ", ".join(prop.identifier for prop in bpy.ops.object.bake.get_rna_type().properties))
p("Nodos de compositor con 'Denoise': " + str([t for t in dir(bpy.types) if "Denoise" in t]))
p("Escena tiene compositing_node_group: " + str(hasattr(bpy.context.scene, "compositing_node_group")))
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    prefs.refresh_devices()
    p("Dispositivos Cycles: " + str([(d.name, d.type) for d in prefs.devices]))
except Exception as e:
    p(f"Dispositivos: error {e}")

# 6. Decimate de prueba en Leon_Coronado (sin guardar)
p("=== Prueba Decimate Leon_Coronado ===")
leon = bpy.data.objects["Leon_Coronado"]
deps = bpy.context.evaluated_depsgraph_get()
mod = leon.modifiers.new("prueba_decimate", "DECIMATE")
for ratio in (0.5, 0.35, 0.25, 0.15):
    mod.ratio = ratio
    deps.update()
    ev = leon.evaluated_get(deps)
    me = ev.to_mesh()
    tris = sum(len(pl.vertices) - 2 for pl in me.polygons)
    ev.to_mesh_clear()
    p(f"ratio {ratio}: {tris:,} triángulos")
leon.modifiers.remove(mod)
p(f"dimensiones león: {tuple(round(d, 3) for d in leon.dimensions)} | UV: {[u.name for u in leon.data.uv_layers]}")

# 7. Padres/hijos y mallas compartidas
p("=== Jerarquía (objetos con hijos) ===")
for o in sorted(bpy.data.objects, key=lambda o: o.name):
    if o.children:
        p(f"{o.name} [{o.type}] escala={tuple(round(s, 3) for s in o.scale)} -> {len(o.children)} hijos: "
          + ", ".join(c.name for c in o.children[:8]) + (" ..." if len(o.children) > 8 else ""))
compartidas = [m.name for m in bpy.data.meshes if m.users > 1]
p(f"Mallas compartidas: {compartidas}")
p("Escalas negativas: " + str([o.name for o in bpy.data.objects if any(s < 0 for s in o.scale)]))
p("Rotación delta/escala delta no nula: " + str([o.name for o in bpy.data.objects
                                                 if any(abs(s - 1) > 1e-6 for s in o.delta_scale)]))

with open(os.path.join(salida, "investigacion.txt"), "w", encoding="utf-8") as f:
    f.write("\n".join(out))

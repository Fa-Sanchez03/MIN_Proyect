"""
EXPORTAR — saca la sala y las piezas a GLB (sin comprimir todavía). NO guarda el .blend.

  blender -b museo_parte16.blend --python scripts/exportar.py

Salida en exportar/ (carpeta ignorada por git; la versión comprimida para la web va en web/):
  sala.glb                  la sala: un objeto por atlas con su textura horneada (color + luz),
                            material "sin luz" (KHR_materials_unlit -> MeshBasicMaterial en three.js),
                            y el vidrio aparte (materiales 'Vidrio' y 'V_Leon_Vidrio', sin textura).
  piezas/baja/<id>.glb      cada pieza para la SALA (texturas 'baja')
  piezas/alta/<id>.glb      cada pieza para el VISOR aparte (texturas 'alta')
  posiciones.json           dónde va cada pieza en la sala (coordenadas de three.js)

Cada pieza: sus partes se unen en un solo objeto con el ORIGEN ABAJO AL CENTRO de la pieza.
Así un escaneo del museo puede reemplazar piezas/<id>.glb si también tiene el origen abajo
al centro, en metros y con el frente mirando igual; si no, se corrige con "ajustes" en
datos/piezas_base.json (ver generar_piezas_json.py).
"""
import json
import os
import struct
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import comun  # noqa: E402

ENTRADA = "museo_parte16.blend"
SALIDA = os.path.join(comun.CARPETA, "exportar")
HORNEADO = os.path.join(comun.CARPETA, "horneado")
p = comun.Reporte("exportar")


# ---------------------------------------------------------------- utilidades
def copia_en_mundo(obj, coleccion):
    """Copia del objeto con modificadores aplicados y la posición del mundo metida en la malla.
    Solo conserva el mapa UV 'Horneado'."""
    dg = bpy.context.evaluated_depsgraph_get()
    malla = bpy.data.meshes.new_from_object(obj.evaluated_get(dg), preserve_all_data_layers=True,
                                            depsgraph=dg)
    malla.transform(obj.matrix_world)
    if obj.matrix_world.determinant() < 0:
        malla.flip_normals()
    for uv in [u for u in malla.uv_layers if u.name != comun.UV_HORNEADO]:
        malla.uv_layers.remove(uv)
    nuevo = bpy.data.objects.new(obj.name + "_exp", malla)
    coleccion.objects.link(nuevo)
    return nuevo


def unir(objs, nombre):
    """Une varios objetos en uno (el primero recibe a los demás)."""
    if len(objs) > 1:
        with bpy.context.temp_override(active_object=objs[0], selected_editable_objects=objs,
                                       selected_objects=objs):
            bpy.ops.object.join()
    objs[0].name = objs[0].data.name = nombre
    return objs[0]


def poner_material(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)


def nodo_imagen(arbol, ruta, color=True):
    n = arbol.nodes.new("ShaderNodeTexImage")
    n.image = bpy.data.images.load(ruta, check_existing=True)
    n.image.colorspace_settings.name = "sRGB" if color else "Non-Color"
    return n


def material_sala(atlas):
    """Material sin luz: la textura ya trae la luz horneada. El nodo Background lo exporta
    el exportador glTF de Blender como KHR_materials_unlit."""
    m = bpy.data.materials.new(f"Sala_{atlas}")
    m.use_nodes = True
    t = m.node_tree
    t.nodes.clear()
    salida = t.nodes.new("ShaderNodeOutputMaterial")
    fondo = t.nodes.new("ShaderNodeBackground")
    img = nodo_imagen(t, os.path.join(HORNEADO, f"{atlas}.png"))
    t.links.new(img.outputs["Color"], fondo.inputs["Color"])
    t.links.new(fondo.outputs["Background"], salida.inputs["Surface"])
    return m


def material_vidrio(nombre):
    """Solo marca el nombre: three.js lo cambia por su propio material de vidrio."""
    viejo = bpy.data.materials.get(nombre)
    if viejo:
        viejo.name = nombre + "_original"  # para que el nuevo se llame exactamente 'nombre'
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.9, 0.95, 0.95, 1.0)
    b.inputs["Roughness"].default_value = 0.05
    b.inputs["Alpha"].default_value = 0.15
    return m


def material_pieza(nombre, info, nivel):
    m = bpy.data.materials.new(nombre)
    m.use_nodes = True
    t = m.node_tree
    b = t.nodes["Principled BSDF"]
    archivos = info["archivos"]
    col = nodo_imagen(t, os.path.join(comun.CARPETA, archivos["color"][nivel]))
    t.links.new(col.outputs["Color"], b.inputs["Base Color"])
    if info.get("alfa"):
        t.links.new(col.outputs["Alpha"], b.inputs["Alpha"])
    if "orm" in archivos:
        orm = nodo_imagen(t, os.path.join(comun.CARPETA, archivos["orm"][nivel]), color=False)
        sep = t.nodes.new("ShaderNodeSeparateColor")
        t.links.new(orm.outputs["Color"], sep.inputs["Color"])
        t.links.new(sep.outputs["Green"], b.inputs["Roughness"])
        t.links.new(sep.outputs["Blue"], b.inputs["Metallic"])
    else:
        b.inputs["Roughness"].default_value = info["valores"]["rugosidad"]
        b.inputs["Metallic"].default_value = info["valores"]["metalico"]
    if "normal" in archivos:
        nor = nodo_imagen(t, os.path.join(comun.CARPETA, archivos["normal"][nivel]), color=False)
        nm = t.nodes.new("ShaderNodeNormalMap")
        nm.uv_map = comun.UV_HORNEADO
        t.links.new(nor.outputs["Color"], nm.inputs["Color"])
        t.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    # sin capas extra: el horneado no las tiene
    for nombre_in in ("Coat Weight", "Sheen Weight"):
        if nombre_in in b.inputs:
            b.inputs[nombre_in].default_value = 0.0
    return m


def exportar_glb(objs, ruta, tangentes=False):
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.export_scene.gltf(
        filepath=ruta, export_format="GLB", use_selection=True, export_yup=True,
        export_apply=False, export_texcoords=True, export_normals=True, export_tangents=tangentes,
        export_materials="EXPORT", export_image_format="AUTO", export_cameras=False,
        export_lights=False, export_extras=False, export_animations=False,
        export_draco_mesh_compression_enable=False)
    return leer_glb(ruta)


def leer_glb(ruta):
    """JSON interno de un GLB (para revisar qué se exportó)."""
    with open(ruta, "rb") as f:
        datos = f.read()
    largo = struct.unpack_from("<I", datos, 12)[0]
    return json.loads(datos[20:20 + largo])


def a_threejs(v):
    """Blender (Z arriba) -> glTF/three.js (Y arriba)."""
    return [round(v.x, 4), round(v.z, 4), round(-v.y, 4)]


# ---------------------------------------------------------------- sala
def exportar_sala(coleccion):
    with open(os.path.join(comun.DATOS, "horneado.json"), encoding="utf-8") as f:
        atlas = [a for a in json.load(f)["atlas"] if a["tipo"] == "sala"]
    objs = []
    for a in atlas:
        partes = [copia_en_mundo(bpy.data.objects[n], coleccion) for n in a["objetos"]]
        mat = material_sala(a["atlas"])
        for o in partes:
            poner_material(o, mat)
        objs.append(unir(partes, f"Sala_{a['atlas']}"))
    # vidrio: agrupado por material (Vidrio, V_Leon_Vidrio)
    por_mat = {}
    for o in comun.objetos_por_rol("vidrio"):
        if o.type != "MESH":
            continue
        nombre = next((s.material.name for s in o.material_slots if s.material), "Vidrio")
        por_mat.setdefault(nombre, []).append(o)
    for nombre, lista in sorted(por_mat.items()):
        partes = [copia_en_mundo(o, coleccion) for o in lista]
        mat = material_vidrio(nombre)
        for o in partes:
            poner_material(o, mat)
        objs.append(unir(partes, nombre))
    ruta = os.path.join(SALIDA, "sala.glb")
    js = exportar_glb(objs, ruta)
    unlit = sum(1 for m in js.get("materials", []) if "KHR_materials_unlit" in m.get("extensions", {}))
    p(f"sala.glb: {os.path.getsize(ruta) / 1e6:.1f} MB, {len(js['meshes'])} mallas, "
      f"{len(js.get('materials', []))} materiales ({unlit} sin luz), {len(js.get('images', []))} imágenes, "
      f"{sum(len(a['objetos']) for a in atlas)} objetos de sala + {sum(len(v) for v in por_mat.values())} de vidrio")
    if unlit < len(atlas):
        p("  OJO: no todos los materiales de la sala salieron como 'sin luz' (KHR_materials_unlit)")


# ---------------------------------------------------------------- piezas
def exportar_piezas(coleccion):
    base = comun.leer_json("piezas_base.json")["piezas"]
    with open(os.path.join(HORNEADO, "piezas_final", "texturas.json"), encoding="utf-8") as f:
        texturas = json.load(f)["piezas"]
    posiciones = {}
    for pieza in base:
        pid = pieza["id"]
        for nivel in ("baja", "alta"):
            partes = []
            for nombre_obj in pieza["objetos"]:
                info = texturas[f"pieza_{pid}__{nombre_obj}"]
                o = copia_en_mundo(bpy.data.objects[nombre_obj], coleccion)
                poner_material(o, material_pieza(f"{nombre_obj}", info, nivel))
                partes.append(o)
            tiene_normal = any("normal" in texturas[f"pieza_{pid}__{n}"]["archivos"] for n in pieza["objetos"])
            obj = unir(partes, pid)
            # origen abajo al centro
            vs = [v.co for v in obj.data.vertices]
            minimo = Vector((min(v.x for v in vs), min(v.y for v in vs), min(v.z for v in vs)))
            maximo = Vector((max(v.x for v in vs), max(v.y for v in vs), max(v.z for v in vs)))
            pivote = Vector(((minimo.x + maximo.x) / 2, (minimo.y + maximo.y) / 2, minimo.z))
            obj.data.transform(Matrix.Translation(-pivote))
            ruta = os.path.join(SALIDA, "piezas", nivel, f"{pid}.glb")
            js = exportar_glb([obj], ruta, tangentes=tiene_normal)
            if nivel == "baja":
                tam = maximo - minimo
                posiciones[pid] = {"posicion": a_threejs(pivote), "rotacion": [0, 0, 0], "escala": 1,
                                   "tamano_m": [round(tam.x, 3), round(tam.z, 3), round(tam.y, 3)]}
            p(f"  {pid:28s} {nivel}: {os.path.getsize(ruta) / 1e6:6.2f} MB, "
              f"{len(js.get('materials', []))} materiales, {len(js.get('images', []))} imágenes"
              f"{', tangentes' if tiene_normal else ''}")
            bpy.data.objects.remove(obj)
    with open(os.path.join(SALIDA, "posiciones.json"), "w", encoding="utf-8") as f:
        json.dump({"_nota": "Generado por scripts/exportar.py. Coordenadas de three.js (Y arriba), "
                            "en metros. 'posicion' = punto de abajo al centro de la pieza.",
                   "piezas": posiciones}, f, ensure_ascii=False, indent=1)
    p(f"{len(posiciones)} piezas exportadas; posiciones en exportar/posiciones.json")


def main():
    comun.verificar_entrada(ENTRADA)
    coleccion = bpy.data.collections.new("_exportar")
    bpy.context.scene.collection.children.link(coleccion)
    p("== Sala ==")
    exportar_sala(coleccion)
    p("== Piezas ==")
    exportar_piezas(coleccion)
    p.guardar()


main()

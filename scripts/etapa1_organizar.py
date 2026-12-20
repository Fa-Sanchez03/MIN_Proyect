"""
ETAPA 1 — Organizar la escena (museo_parte13.blend -> museo_parte14.blend)

Qué hace (sin hornear nada):
  1. Marca cada objeto con un "rol" (pieza / sala / vidrio / excluido) y cada parte de
     pieza con su "pieza_id", según datos/piezas_base.json. NO une las partes.
  2. Excluye del horneado las colecciones Paneles_Info_XR y Quitado_Nicho_Pantalla y los
     objetos que ya estaban ocultos en el render (vitrina V_Der_4).
  3. Unifica los materiales de vidrio duplicados (Vidrio.001…005 -> Vidrio).
  4. Mueve Mural_Fondo a la colección Fondo_PopolVuh.
  5. Aplica los modificadores (Solidify de los vestidos).
  6. Aplica la escala, cuidando padres/hijos y mallas compartidas, y verifica que
     nada se movió en el mundo.
  7. Revisa qué hay detrás de cada *_Fondo (para decidir si debe ser vidrio).
  8. Voltea la normal de los planos que miran hacia la pared (si no, salen negros al hornear).
  9. Usa las texturas de texturas_corregidas/ (hechas con scripts/limpiar_texturas.py).

Uso:
  blender -b museo_parte13.blend --python scripts/etapa1_organizar.py
"""
import os
import sys

import bpy
from mathutils import Matrix, Vector

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import comun  # noqa: E402

ENTRADA = "museo_parte13.blend"
SALIDA = "museo_parte14.blend"
p = comun.Reporte("etapa1_organizar")


def matriz_mundo(obj):
    """Matriz de mundo calculada a mano (padre @ inversa @ local). No depende de que Blender
    haya actualizado la escena, así sirve también para colecciones desactivadas."""
    m = obj.matrix_basis.copy()
    while obj.parent:
        m = obj.matrix_parent_inverse @ m
        obj = obj.parent
        m = obj.matrix_basis @ m
    return m


def puntos_mundo(obj):
    """Hasta 64 vértices del objeto en coordenadas de mundo (para comprobar que no se mueve)."""
    mw = matriz_mundo(obj)
    if obj.type != "MESH" or not obj.data.vertices:
        return [mw.translation.copy()]
    vs = obj.data.vertices
    paso = max(1, len(vs) // 64)
    return [mw @ vs[i].co for i in range(0, len(vs), paso)]


# ---------------------------------------------------------------- 1. roles
def asignar_roles():
    p("== 1. Roles ==")
    base = comun.leer_json("piezas_base.json")
    coleccion_piezas = bpy.data.collections["Piezas"]
    asignados = {}
    for pieza in base["piezas"]:
        for nombre in pieza["objetos"]:
            obj = bpy.data.objects.get(nombre)
            if obj is None:
                raise RuntimeError(f"piezas_base.json menciona '{nombre}' pero no existe en la escena")
            if nombre in asignados:
                raise RuntimeError(f"'{nombre}' está en dos piezas: {asignados[nombre]} y {pieza['id']}")
            asignados[nombre] = pieza["id"]
            obj["rol"] = "pieza"
            obj["pieza_id"] = pieza["id"]
            if pieza["ficha"]:
                obj["ficha"] = pieza["ficha"]
    for nombre in base["soportes"]["objetos"]:
        bpy.data.objects[nombre]["rol"] = "sala"
        asignados[nombre] = "(soporte)"
    sin_asignar = [o.name for o in coleccion_piezas.objects if o.name not in asignados]
    if sin_asignar:
        raise RuntimeError(f"Objetos de Piezas sin asignar en piezas_base.json: {sin_asignar}")

    for obj in bpy.data.objects:
        if obj.type != "MESH" or obj.get("rol"):
            continue
        en_excluida = any(c.name in comun.COLECCIONES_EXCLUIDAS for c in obj.users_collection)
        if en_excluida or obj.hide_render:
            obj["rol"] = "excluido"
            obj.hide_render = True
        elif obj.material_slots and all(comun.es_vidrio(s.material) for s in obj.material_slots):
            obj["rol"] = "vidrio"
        else:
            obj["rol"] = "sala"

    for rol in comun.ROLES:
        objs = comun.objetos_por_rol(rol)
        tris = sum(comun.contar_tris(o) for o in objs)
        p(f"  {rol:9s}: {len(objs):3d} objetos, {tris:,} triángulos")
    p(f"  piezas seleccionables: {len(base['piezas'])}")
    mixtos = [o.name for o in comun.objetos_por_rol("sala") + comun.objetos_por_rol("pieza")
              if any(comun.es_vidrio(s.material) for s in o.material_slots)]
    if mixtos:
        p(f"  OJO: objetos con vidrio y otro material a la vez: {mixtos}")


# ---------------------------------------------------------------- 3. vidrio
def unificar_vidrio():
    p("== 3. Materiales de vidrio ==")
    destino = {"Vidrio": bpy.data.materials["Vidrio"],
               "V_Leon_Vidrio": bpy.data.materials["V_Leon_Vidrio"]}
    cambios = 0
    for obj in bpy.data.objects:
        for slot in obj.material_slots:
            m = slot.material
            if m and comun.es_vidrio(m) and m.name not in destino:
                base = m.name.split(".")[0]
                slot.material = destino[base]
                cambios += 1
    for m in list(bpy.data.materials):
        if comun.es_vidrio(m) and m.name not in destino and m.users == 0:
            bpy.data.materials.remove(m)
    p(f"  {cambios} ranuras reasignadas; quedan: "
      + ", ".join(f"{m.name} ({m.users} usos)" for m in bpy.data.materials if comun.es_vidrio(m)))


# ---------------------------------------------------------------- 4. mural
def mover_mural():
    p("== 4. Mural ==")
    mural = bpy.data.objects["Mural_Fondo"]
    destino = bpy.data.collections["Fondo_PopolVuh"]
    for c in list(mural.users_collection):
        c.objects.unlink(mural)
    destino.objects.link(mural)
    p(f"  Mural_Fondo -> {destino.name}")


# ---------------------------------------------------------------- 5. modificadores
def aplicar_modificadores():
    p("== 5. Modificadores ==")
    deps = bpy.context.evaluated_depsgraph_get()
    for obj in bpy.data.objects:
        if obj.type != "MESH" or not obj.modifiers:
            continue
        nombres = [m.name for m in obj.modifiers if m.show_render]
        if obj.data.users > 1:
            obj.data = obj.data.copy()
        ev = obj.evaluated_get(deps)
        nueva = bpy.data.meshes.new_from_object(ev, preserve_all_data_layers=True, depsgraph=deps)
        vieja = obj.data
        nueva.name = vieja.name
        obj.modifiers.clear()
        obj.data = nueva
        if vieja.users == 0:
            bpy.data.meshes.remove(vieja)
        p(f"  {obj.name}: aplicado {nombres} -> {comun.contar_tris(obj):,} tris")


# ---------------------------------------------------------------- 6. escala
def aplicar_escala():
    p("== 6. Escala ==")
    antes = {o.name: puntos_mundo(o) for o in bpy.data.objects}
    aplicados, copias = 0, 0
    # Primero padres y luego hijos (orden por profundidad), para que los hijos se
    # restauren respecto a un padre ya terminado.
    def profundidad(o):
        d = 0
        while o.parent:
            o, d = o.parent, d + 1
        return d

    for obj in sorted(bpy.data.objects, key=profundidad):
        if obj.type != "MESH" or all(abs(s - 1.0) < 1e-6 for s in obj.scale):
            continue
        if obj.get("rol") == "excluido":  # no se exporta: no se toca
            continue
        if obj.data.users > 1:  # malla compartida: copia propia para no deformar a los demás
            obj.data = obj.data.copy()
            copias += 1
        hijos = {c: matriz_mundo(c) for c in obj.children}
        obj.data.transform(Matrix.Diagonal(obj.scale.to_4d()))
        obj.scale = (1.0, 1.0, 1.0)
        padre_nuevo = matriz_mundo(obj)
        for c, mw in hijos.items():  # los hijos quedan exactamente donde estaban
            c.matrix_basis = (padre_nuevo @ c.matrix_parent_inverse).inverted() @ mw
        aplicados += 1
    bpy.context.view_layer.update()

    peor, nombre_peor = 0.0, None
    for o in bpy.data.objects:
        for a, b in zip(antes[o.name], puntos_mundo(o)):
            d = (a - b).length
            if d > peor:
                peor, nombre_peor = d, o.name
    p(f"  escala aplicada en {aplicados} objetos ({copias} mallas compartidas copiadas)")
    p(f"  desplazamiento máximo en el mundo tras aplicar: {peor:.6f} m ({nombre_peor})")
    if peor > 1e-4:
        raise RuntimeError("Algún objeto se movió al aplicar la escala; no se guarda.")
    restantes = [o.name for o in bpy.data.objects if o.type == "MESH" and o.get("rol") != "excluido"
                 and any(abs(s - 1) > 1e-6 for s in o.scale)]
    p(f"  mallas con escala distinta de 1 restantes: {restantes or 'ninguna'}")


# ---------------------------------------------------------------- 7. fondos
def revisar_fondos():
    p("== 7. ¿Qué hay detrás de cada *_Fondo? ==")
    deps = bpy.context.evaluated_depsgraph_get()
    escena = bpy.context.scene
    for obj in sorted(bpy.data.objects, key=lambda o: o.name):
        base, _, sufijo = obj.name.partition(".")
        if not base.endswith("_Fondo") or obj.get("rol") == "excluido":
            continue
        nombre_vf = base[:-len("_Fondo")] + "_VF" + ("." + sufijo if sufijo else "")
        vf = bpy.data.objects.get(nombre_vf)
        centro = obj.matrix_world @ (sum((Vector(c) for c in obj.bound_box), Vector()) / 8)
        if vf is None:
            p(f"  {obj.name}: no encontré {nombre_vf}")
            continue
        centro_vf = vf.matrix_world @ (sum((Vector(c) for c in vf.bound_box), Vector()) / 8)
        direccion = (centro - centro_vf)
        direccion.z = 0
        direccion.normalize()
        origen = centro + direccion * 0.01
        golpes = []
        for _ in range(3):
            ok, loc, _n, _i, hit, _m = escena.ray_cast(deps, origen, direccion, distance=2.0)
            if not ok:
                break
            golpes.append(f"{hit.name} a {(loc - centro).length:.3f} m")
            if hit.get("rol") != "vidrio":
                break
            origen = loc + direccion * 0.001
        p(f"  {obj.name}: detrás -> {', '.join(golpes) if golpes else 'NADA (se vería el vacío)'}")


# ---------------------------------------------------------------- 9. texturas corregidas
def usar_texturas_corregidas():
    """Si existe texturas_corregidas/<nombre>, reemplaza la imagen del mismo nombre (y la empaqueta)."""
    p("== 9. Texturas corregidas ==")
    carpeta = os.path.join(comun.CARPETA, "texturas_corregidas")
    usadas = []
    if os.path.isdir(carpeta):
        for archivo in sorted(os.listdir(carpeta)):
            img = bpy.data.images.get(archivo)
            if img is None:
                p(f"  OJO: {archivo} no corresponde a ninguna imagen del .blend")
                continue
            if img.packed_file:
                img.unpack(method="REMOVE")
            img.filepath = os.path.join(carpeta, archivo)
            img.reload()
            img.pack()
            usadas.append(f"{archivo} ({img.size[0]}x{img.size[1]})")
    p(f"  reemplazadas: {usadas or 'ninguna'}")


# ---------------------------------------------------------------- 8. normales
def corregir_normales_planos():
    """Planos (murales, carteles) con la normal hacia la pared: en el render se ven bien porque
    Cycles dibuja las dos caras, pero al hornear salen negros (calcula la luz del lado de la
    normal). Se voltean si adelante hay una superficie a < 1 cm y atrás no hay nada cerca."""
    p("== 8. Normales de planos ==")
    escena = bpy.context.scene
    for o in bpy.data.objects:
        if o.get("rol") in ("vidrio", "excluido"):
            o.hide_viewport = True  # que los rayos no choquen con vidrio
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()

    def distancia(origen, d):
        ok, loc, *_ = escena.ray_cast(deps, origen, d, distance=0.5)
        return (loc - origen).length if ok else None

    volteados = []
    for o in bpy.data.objects:
        if o.get("rol") != "sala" or not o.data.polygons:
            continue
        me, mw = o.data, matriz_mundo(o)
        n0 = me.polygons[0].normal
        if any(pl.normal.dot(n0) < 0.999 for pl in me.polygons):
            continue  # no es un plano (cajas, etc.)
        pl = max(me.polygons, key=lambda q: q.area)
        n = (mw.to_3x3() @ pl.normal).normalized()
        # Centro + 4 puntos cerca de las esquinas: TODOS deben tener algo pegado adelante
        # (un mural tiene la pared entera detrás; un piso con una franja encima, no).
        centro = pl.center
        puntos = [centro] + [centro.lerp(me.vertices[v].co, 0.8) for v in list(pl.vertices)[:4]]
        def tapado(q):
            c = mw @ q
            adelante, atras = distancia(c + n * 0.002, n), distancia(c - n * 0.002, -n)
            return adelante is not None and adelante < 0.01 and (atras is None or atras > 0.05)
        if all(tapado(q) for q in puntos):
            me.flip_normals()
            volteados.append(o.name)
    for o in bpy.data.objects:
        if o.get("rol") in ("vidrio", "excluido"):
            o.hide_viewport = False
    p(f"  volteados: {volteados or 'ninguno'}")


def main():
    comun.verificar_entrada(ENTRADA)
    asignar_roles()
    p("== 2. Excluidos ==")
    p("  " + ", ".join(sorted({c.name for o in comun.objetos_por_rol('excluido') for c in o.users_collection})))
    unificar_vidrio()
    mover_mural()
    aplicar_modificadores()
    aplicar_escala()
    revisar_fondos()
    corregir_normales_planos()
    usar_texturas_corregidas()
    p.guardar()
    comun.guardar_como(SALIDA)


main()

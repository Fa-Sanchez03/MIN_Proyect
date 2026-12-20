"""
Inspecciona la escena de Blender SIN modificar nada.

Uso (desde la carpeta del proyecto):
    blender -b museo_parte13.blend --python scripts/inspeccionar_escena.py

Imprime un reporte en la consola y lo guarda en reportes/inspeccion_<archivo>.txt
"""
import os
import bpy

lineas = []


def p(texto=""):
    print(texto)
    lineas.append(str(texto))


def info_material(mat):
    """Resume un material: texturas, si es transparente/vidrio, etc."""
    if mat is None:
        return "(slot vacío)"
    partes = []
    arbol = getattr(mat, "node_tree", None)
    if arbol is None:
        return f"{mat.name} [sin nodos]"
    tipos = {}
    imagenes = []
    vidrio = False
    for n in arbol.nodes:
        tipos[n.bl_idname] = tipos.get(n.bl_idname, 0) + 1
        if n.bl_idname == "ShaderNodeTexImage" and n.image:
            img = n.image
            imagenes.append(f"{img.name} {img.size[0]}x{img.size[1]}")
        if n.bl_idname in ("ShaderNodeBsdfGlass", "ShaderNodeBsdfRefraction", "ShaderNodeBsdfTransparent"):
            vidrio = True
        if n.bl_idname == "ShaderNodeBsdfPrincipled":
            for nombre in ("Transmission Weight", "Transmission"):
                s = n.inputs.get(nombre)
                if s is not None and (s.is_linked or s.default_value > 0.01):
                    vidrio = True
            a = n.inputs.get("Alpha")
            if a is not None and (a.is_linked or a.default_value < 0.99):
                vidrio = True
    procedurales = [t for t in tipos if t.startswith("ShaderNodeTex") and t != "ShaderNodeTexImage"]
    partes.append(mat.name)
    if imagenes:
        partes.append("imágenes=" + ", ".join(imagenes))
    if procedurales:
        partes.append("procedurales=" + ", ".join(procedurales))
    if vidrio:
        partes.append("TRANSPARENTE/VIDRIO")
    partes.append(f"nodos={sum(tipos.values())}")
    return " | ".join(partes)


def main():
    escena = bpy.context.scene
    deps = bpy.context.evaluated_depsgraph_get()
    archivo = os.path.basename(bpy.data.filepath)

    p("=" * 70)
    p(f"ARCHIVO: {archivo}")
    p(f"Escena: {escena.name} | Motor: {escena.render.engine} | "
      f"Unidades: {escena.unit_settings.system} (escala {escena.unit_settings.scale_length})")
    try:
        p(f"Cycles dispositivo: {escena.cycles.device} | muestras: {escena.cycles.samples}")
    except Exception:
        pass
    p("=" * 70)

    total_base = 0
    total_eval = 0
    resumen_tipos = {}

    for obj in sorted(bpy.data.objects, key=lambda o: (o.type, o.name)):
        resumen_tipos[obj.type] = resumen_tipos.get(obj.type, 0) + 1
        cols = ", ".join(c.name for c in obj.users_collection)
        p()
        p(f"■ {obj.name}  [{obj.type}]  colección: {cols}")
        if obj.parent:
            p(f"    padre: {obj.parent.name}")
        if obj.hide_render or obj.hide_get():
            p(f"    oculto: render={obj.hide_render} viewport={obj.hide_get()}")
        loc = tuple(round(v, 3) for v in obj.location)
        rot = tuple(round(v, 3) for v in obj.rotation_euler)
        esc = tuple(round(v, 3) for v in obj.scale)
        p(f"    pos={loc} rot={rot} escala={esc}"
          + ("  <-- escala SIN aplicar" if any(abs(s - 1) > 1e-4 for s in obj.scale) else ""))

        if obj.type == "MESH":
            me = obj.data
            base = len(me.polygons)
            tris_base = sum(len(pl.vertices) - 2 for pl in me.polygons)
            ev = obj.evaluated_get(deps)
            try:
                me_ev = ev.to_mesh()
                eval_polys = len(me_ev.polygons)
                tris_eval = sum(len(pl.vertices) - 2 for pl in me_ev.polygons)
                ev.to_mesh_clear()
            except Exception:
                eval_polys, tris_eval = base, tris_base
            total_base += tris_base
            total_eval += tris_eval
            p(f"    malla: {me.name} (usuarios={me.users}) | caras={base} tris={tris_base} "
              f"| tras modificadores: caras={eval_polys} tris={tris_eval}")
            uvs = [f"{uv.name}{' (activo render)' if uv.active_render else ''}" for uv in me.uv_layers]
            p(f"    mapas UV: {uvs if uvs else 'NINGUNO'}")
            if me.color_attributes:
                p(f"    colores de vértice: {[c.name for c in me.color_attributes]}")
            if obj.modifiers:
                for m in obj.modifiers:
                    extra = ""
                    if m.type == "SUBSURF":
                        extra = f" niveles vista={m.levels} render={m.render_levels}"
                    elif m.type == "ARRAY":
                        extra = f" count={getattr(m, 'count', '?')}"
                    elif m.type == "NODES":
                        extra = f" grupo={m.node_group.name if m.node_group else None}"
                    p(f"    modificador: {m.name} ({m.type}) render={m.show_render}{extra}")
            else:
                p("    modificadores: ninguno")
            if obj.material_slots:
                for i, s in enumerate(obj.material_slots):
                    p(f"    material[{i}] ({s.link}): {info_material(s.material)}")
            else:
                p("    materiales: NINGUNO")
        elif obj.type == "LIGHT":
            l = obj.data
            p(f"    luz: {l.type} energía={l.energy} color={tuple(round(c, 2) for c in l.color)}")
        elif obj.type == "CAMERA":
            p(f"    cámara: lente={obj.data.lens}mm")
        elif obj.type == "EMPTY" and obj.instance_collection:
            p(f"    instancia de colección: {obj.instance_collection.name}")

    p()
    p("=" * 70)
    p("RESUMEN")
    p(f"Objetos por tipo: {resumen_tipos}")
    p(f"Triángulos totales (base): {total_base:,}")
    p(f"Triángulos totales (tras modificadores): {total_eval:,}")
    p(f"Materiales: {len(bpy.data.materials)} | Imágenes: {len(bpy.data.images)} | "
      f"Mallas: {len(bpy.data.meshes)} | Colecciones: {len(bpy.data.collections)}")
    p()
    p("Imágenes cargadas:")
    for img in bpy.data.images:
        ruta = img.filepath or "(generada/interna)"
        p(f"  - {img.name}: {img.size[0]}x{img.size[1]} | empaquetada={img.packed_file is not None} | {ruta}")
    p()
    p("Mundo (fondo):")
    w = escena.world
    if w and w.node_tree:
        p(f"  {w.name}: nodos={[n.bl_idname for n in w.node_tree.nodes]}")
    else:
        p(f"  {w.name if w else 'NINGUNO'}")
    p()
    p("Colecciones:")
    def recorrer(col, nivel=0):
        p("  " * (nivel + 1) + f"{col.name} ({len(col.objects)} objetos)")
        for hijo in col.children:
            recorrer(hijo, nivel + 1)
    recorrer(escena.collection)

    # Guardar reporte
    carpeta = os.path.join(os.path.dirname(bpy.data.filepath), "reportes")
    os.makedirs(carpeta, exist_ok=True)
    salida = os.path.join(carpeta, f"inspeccion_{os.path.splitext(archivo)[0]}.txt")
    with open(salida, "w", encoding="utf-8") as f:
        f.write("\n".join(lineas))
    print(f"\nReporte guardado en: {salida}")


main()

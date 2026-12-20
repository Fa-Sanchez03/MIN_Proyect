"""
Reporte (no modifica nada): cómo están hechos los materiales de las PIEZAS, para saber qué
hay que tener en cuenta al hornearlas (color, rugosidad, metálico, relieve, transparencia...).

  blender -b museo_parte16.blend --python scripts/inspeccionar_materiales_piezas.py
"""
import os
import sys
from collections import Counter

import bpy

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import comun  # noqa: E402

p = comun.Reporte("materiales_piezas")


def origen(sock):
    if not sock.is_linked:
        v = sock.default_value
        try:
            return "valor " + ", ".join(f"{x:.2f}" for x in v)
        except TypeError:
            return f"valor {v:.2f}"
    n = sock.links[0].from_node
    return f"<- {n.bl_idname.replace('ShaderNode', '')} '{n.name}'"


tipos_shader = Counter()
mats = sorted({s.material for o in bpy.data.objects if o.get("rol") == "pieza"
               for s in o.material_slots if s.material}, key=lambda m: m.name)
p(f"{len(mats)} materiales en piezas")
for m in mats:
    nt = m.node_tree
    salida = next((n for n in nt.nodes if n.bl_idname == "ShaderNodeOutputMaterial" and n.is_active_output), None)
    if not salida or not salida.inputs["Surface"].is_linked:
        p(f"- {m.name}: SIN salida conectada")
        continue
    sh = salida.inputs["Surface"].links[0].from_node
    tipos_shader[sh.bl_idname] += 1
    linea = f"- {m.name}: superficie = {sh.bl_idname.replace('ShaderNode', '')}"
    if salida.inputs["Displacement"].is_linked:
        linea += " | DESPLAZAMIENTO"
    p(linea)
    for b in [n for n in nt.nodes if n.bl_idname == "ShaderNodeBsdfPrincipled"]:
        p(f"    Principled '{b.name}': color {origen(b.inputs['Base Color'])} | "
          f"metal {origen(b.inputs['Metallic'])} | rug {origen(b.inputs['Roughness'])} | "
          f"normal {origen(b.inputs['Normal'])} | alfa {origen(b.inputs['Alpha'])}")
    otros = Counter(n.bl_idname.replace("ShaderNode", "") for n in nt.nodes
                    if n.bl_idname.startswith("ShaderNodeBsdf") and n.bl_idname != "ShaderNodeBsdfPrincipled"
                    or n.bl_idname in ("ShaderNodeMixShader", "ShaderNodeAddShader", "ShaderNodeEmission",
                                       "ShaderNodeBump", "ShaderNodeNormalMap", "ShaderNodeGroup"))
    if otros:
        p(f"    otros nodos: {dict(otros)}")
p("Resumen de shaders conectados a la salida: " + str(dict(tipos_shader)))
p.guardar()

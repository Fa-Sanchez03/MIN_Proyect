"""
ETAPA 3 — Dejar todo listo para hornear, SIN hornear (museo_parte15.blend -> museo_parte16.blend)

Qué hace:
  1. Render: Cycles en GPU, márgenes de horneado, muestras.
  2. Crea una imagen vacía (32 bits) por atlas: HORNEADO_<atlas>.
  3. Agrega a cada material de sala/piezas un nodo de imagen "BAKE_TARGET" (sin conectar),
     que es donde Cycles escribe al hornear. El script de horneado lo apunta a la imagen
     del atlas que toque en cada momento (así sirve aunque un material se comparta).
  4. Escribe datos/horneado.json con la lista de atlas, sus objetos y cómo se hornea cada uno.
  5. Reporta cosas a tener en cuenta (transparencias, transformación de color, etc.).

Uso:
  blender -b museo_parte15.blend --python scripts/etapa3_config_horneado.py
"""
import json
import os
import sys
from collections import defaultdict

import bpy

sys.path.append(os.path.dirname(os.path.abspath(__file__)))
import comun  # noqa: E402

ENTRADA = "museo_parte15.blend"
SALIDA = "museo_parte16.blend"
p = comun.Reporte("etapa3_config_horneado")

MUESTRAS_SALA = 1024     # color + luz (luego se limpia con denoise)
MUESTRAS_PIEZAS = 16     # solo color/material: casi no necesita muestras
MARGEN_HORNEADO_PX = 16  # cuánto se "estira" el color fuera de cada isla (evita costuras)

# Cómo se hornea cada tipo de atlas (lo usará el script de horneado)
PASADAS = {
    "sala": [
        {"nombre": "color_luz", "tipo": "COMBINED",
         "filtro": ["DIRECT", "INDIRECT", "DIFFUSE", "GLOSSY", "TRANSMISSION", "EMIT"],
         "nota": "Color + luz + reflejos. Prueba con los murales (reportes/comparar_murales*.txt): sin GLOSSY el "
                 "horneado salía 29 % más oscuro que el render (razón 0.71); con GLOSSY, razón 1.05 y diferencia "
                 "media 0.031. Los reflejos quedan 'congelados' (no cambian al moverse)."},
    ],
    # Piezas: solo el material, sin la luz de la sala. Los "trucos" los aplica hornear.py
    # temporalmente (no se guardan en el .blend). Funcionan también con MixShader.
    "pieza": [
        {"nombre": "color", "tipo": "DIFFUSE", "filtro": ["COLOR"], "truco": "metalico_a_cero",
         "nota": "Color difuso con Metallic=0 en todos los Principled: da el color real también en metales "
                 "(con Metallic=1 el color difuso sale negro)."},
        {"nombre": "rugosidad", "tipo": "ROUGHNESS"},
        {"nombre": "metalico", "tipo": "DIFFUSE", "filtro": ["COLOR"], "truco": "metalico_a_color",
         "nota": "El valor de Metallic se pasa al Base Color y se hornea como color difuso."},
    ],
}
# Pasadas que solo se agregan si algún material del atlas las necesita
PASADA_NORMAL = {"nombre": "normal", "tipo": "NORMAL", "espacio": "TANGENT",
                 "nota": "Relieve (nodo Bump) -> normal map en espacio tangente (convención OpenGL, la de glTF)."}
PASADA_ALFA = {"nombre": "alfa", "tipo": "DIFFUSE", "filtro": ["COLOR"], "truco": "alfa_a_color",
               "nota": "Transparencia: el Alpha se pasa al Base Color y se hornea como color difuso."}

# Atlas de la sala que se hornean SIN reflejos (GLOSSY). El piso en el render es un espejo: el
# reflejo cambia según desde dónde se mire, y horneado queda como manchas blancas fijas que se ven
# sucias (decisión del equipo, 2026-12-20). Para quitarle los reflejos a otro atlas, agrégalo aquí.
SIN_REFLEJOS = {"piso"}


def principled_de(objs):
    for o in objs:
        for s in o.material_slots:
            if s.material and s.material.node_tree:
                for n in s.material.node_tree.nodes:
                    if n.bl_idname == "ShaderNodeBsdfPrincipled":
                        yield n


def pasadas_de(nombre, tipo, objs):
    if tipo == "sala" and nombre in SIN_REFLEJOS:
        pasada = dict(PASADAS["sala"][0])
        pasada["filtro"] = [f for f in pasada["filtro"] if f != "GLOSSY"]
        pasada["nota"] = "Color + luz, SIN reflejos (ver SIN_REFLEJOS en etapa3_config_horneado.py)."
        return [pasada]
    pasadas = list(PASADAS[tipo])
    if tipo == "pieza":
        bsdfs = list(principled_de(objs))
        if any(b.inputs["Normal"].is_linked for b in bsdfs):
            pasadas.append(PASADA_NORMAL)
        if any(b.inputs["Alpha"].is_linked or b.inputs["Alpha"].default_value < 0.99 for b in bsdfs):
            pasadas.append(PASADA_ALFA)
    return pasadas


def configurar_render():
    p("== 1. Render ==")
    esc = bpy.context.scene
    esc.render.engine = "CYCLES"
    esc.cycles.device = "GPU"
    esc.cycles.samples = MUESTRAS_SALA
    esc.cycles.use_denoising = False  # no aplica al hornear; se usa scripts/denoise.py
    b = esc.render.bake
    b.margin = MARGEN_HORNEADO_PX
    b.margin_type = "EXTEND"
    b.use_clear = True
    b.target = "IMAGE_TEXTURES"
    esc["muestras_sala"] = MUESTRAS_SALA
    esc["muestras_piezas"] = MUESTRAS_PIEZAS
    p(f"  motor={esc.render.engine} dispositivo={esc.cycles.device} muestras sala={MUESTRAS_SALA} "
      f"piezas={MUESTRAS_PIEZAS} margen={MARGEN_HORNEADO_PX}px")
    p("  OptiX/CUDA es una preferencia del usuario, no del .blend: el script de horneado la activa al empezar.")
    vs = esc.view_settings
    p(f"  transformación de color de la escena: {vs.view_transform} / look={vs.look} / "
      f"exposición={vs.exposure} / gamma={vs.gamma}")
    p("  -> Para que se vea 1:1, al guardar cada textura de la sala se aplica esta misma "
      "transformación (image.save_render), y en three.js se usa toneMapping = NoToneMapping.")


def crear_imagenes_y_nodos():
    p("== 2–3. Imágenes y nodos BAKE_TARGET ==")
    atlas = defaultdict(list)
    for o in bpy.data.objects:
        if o.get("rol") in ("sala", "pieza") and o.get("atlas"):
            atlas[o["atlas"]].append(o)
    if not atlas:
        raise RuntimeError("No hay objetos con 'atlas'. ¿Se corrió la etapa 2?")

    registro = []
    for nombre, objs in sorted(atlas.items()):
        res = int(objs[0]["atlas_res"])
        tipo = objs[0]["rol"]
        nombre_img = f"HORNEADO_{nombre}"
        img = bpy.data.images.get(nombre_img) or bpy.data.images.new(
            nombre_img, res, res, alpha=False, float_buffer=True)
        img.colorspace_settings.name = "Linear Rec.709"
        img.use_fake_user = True
        registro.append({
            "atlas": nombre, "tipo": tipo, "resolucion": res, "imagen": nombre_img,
            "uv": comun.UV_HORNEADO, "objetos": sorted(o.name for o in objs),
            "pieza_id": objs[0].get("pieza_id"),
            "pasadas": pasadas_de(nombre, tipo, objs),
        })

    materiales = {s.material for o in bpy.data.objects if o.get("rol") in ("sala", "pieza")
                  for s in o.material_slots if s.material}
    sin_nodos, agregados = [], 0
    for m in materiales:
        if m.node_tree is None:
            sin_nodos.append(m.name)
            continue
        nodo = m.node_tree.nodes.get("BAKE_TARGET")
        if nodo is None:
            nodo = m.node_tree.nodes.new("ShaderNodeTexImage")
            nodo.name = nodo.label = "BAKE_TARGET"
            nodo.location = (-600, 600)
            agregados += 1
        uvn = m.node_tree.nodes.get("BAKE_UV") or m.node_tree.nodes.new("ShaderNodeUVMap")
        uvn.name = uvn.label = "BAKE_UV"
        uvn.uv_map = comun.UV_HORNEADO
        uvn.location = (-800, 600)
        if not nodo.inputs["Vector"].is_linked:
            m.node_tree.links.new(uvn.outputs["UV"], nodo.inputs["Vector"])
    p(f"  {len(registro)} atlas ({sum(r['tipo'] == 'sala' for r in registro)} de sala, "
      f"{sum(r['tipo'] == 'pieza' for r in registro)} de piezas); "
      f"{agregados} nodos BAKE_TARGET en {len(materiales)} materiales")
    if sin_nodos:
        p(f"  OJO materiales sin nodos (no se pueden hornear): {sin_nodos}")
    mb = sum(r["resolucion"] ** 2 for r in registro) * 4 / 1e6
    p(f"  memoria GPU aprox. de las texturas finales (sin comprimir): {mb:,.0f} MB; con KTX2 ~{mb / 4:,.0f} MB")
    return registro


def avisos():
    p("== 5. Avisos ==")
    for o in sorted(bpy.data.objects, key=lambda o: o.name):
        if o.get("rol") not in ("sala", "pieza"):
            continue
        for s in o.material_slots:
            m = s.material
            if not (m and m.node_tree):
                continue
            for n in m.node_tree.nodes:
                if n.bl_idname == "ShaderNodeBsdfPrincipled":
                    a = n.inputs.get("Alpha")
                    if a is not None and (a.is_linked or a.default_value < 0.99):
                        p(f"  {o.name} [{o['rol']}] material {m.name}: tiene transparencia "
                          "(se pierde al hornear; ver PROGRESO.md)")
    p("  Durante el horneado de la sala: el vidrio (rol=vidrio) se oculta del render; las piezas "
      "quedan visibles para que proyecten su sombra en repisas y pedestales.")


def main():
    comun.verificar_entrada(ENTRADA)
    configurar_render()
    registro = crear_imagenes_y_nodos()
    avisos()
    ruta = os.path.join(comun.DATOS, "horneado.json")
    with open(ruta, "w", encoding="utf-8") as f:
        json.dump({"_nota": "Generado por scripts/etapa3_config_horneado.py. Lo lee el script de horneado.",
                   "atlas": registro}, f, ensure_ascii=False, indent=1)
    p(f"  escrito {ruta}")
    p.guardar()
    comun.guardar_como(SALIDA)


main()

# Maquette stylisée de la tour (style "dollhouse" Matterport) — 3D DOUR
# Toutes les dimensions sont ESTIMÉES d'après la photo : à corriger dès qu'on a les vraies cotes.
# Lancer : blender --background --python tour.py -- <dossier_sortie>
import bpy, sys, os, math

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else os.path.dirname(__file__)

# ---------- PARAMÈTRES (estimations) ----------
ETAGES      = 12      # étages d'habitation
H_ETAGE     = 3.06    # m
H_RDC       = 4.5     # rez-de-chaussée commercial
NIV_HAUT    = 2       # niveaux en retrait au sommet
DALLE       = 0.22    # épaisseur visible des dalles / débord balcon
DEBORD      = 0.45
# Plan d'un étage type (x = façade principale, y = façade latérale), en m
LARGEUR_X, PROF_Y = 28.0, 24.0
LOTS = {  # nom: (x0, y0, x1, y1, type)
    "A1": (0, 0, 10, 12, "F3"),
    "A2": (10, 0, 20, 12, "F4"),
    "B1": (14, 12, 28, 24, "F4"),
    "B2": (0, 12, 14, 24, "F3"),
}
NOYAU = (20, 0, 28, 12)  # cage d'escalier / ascenseur vitrée (bande noire de la photo)
GAP = 0.06               # joint visible entre lots

# ---------- SCÈNE ----------
bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene

def mat(name, rgb, rough=0.6, alpha=1.0, metal=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*rgb, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if alpha < 1:
        b.inputs["Alpha"].default_value = alpha
        m.surface_render_method = "BLENDED"
    return m

M_LOT   = mat("Lot_blanc", (0.92, 0.93, 0.95), 0.55)
M_DALLE = mat("Dalle", (0.80, 0.82, 0.86), 0.6)
M_VERRE = mat("Verre_noyau", (0.03, 0.06, 0.10), 0.08, 0.85, 0.3)
M_RDC   = mat("RDC", (0.35, 0.38, 0.42), 0.7)
M_SOL   = mat("Sol", (0.16, 0.18, 0.22), 0.9)
M_HAUT  = mat("Niveaux_haut", (0.88, 0.89, 0.91), 0.6)

def collection(name):
    c = bpy.data.collections.new(name); scn.collection.children.link(c); return c

def box(name, x0, y0, z0, x1, y1, z1, material, coll):
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.active_object
    for c in o.users_collection: c.objects.unlink(o)
    coll.objects.link(o)
    o.name = name
    o.location = ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
    o.scale = (x1 - x0, y1 - y0, z1 - z0)
    bpy.ops.object.transform_apply(scale=True)
    o.data.materials.append(material)
    return o

C_LOTS, C_STRUCT = collection("Appartements"), collection("Structure")

# Sol + RDC
box("Sol", -400, -400, -0.05, 400, 400, 0, M_SOL, C_STRUCT)
box("RDC_commerces", 0, 0, 0, LARGEUR_X, PROF_Y, H_RDC, M_RDC, C_STRUCT)

# Étages
z = H_RDC
for n in range(1, ETAGES + 1):
    box(f"Dalle_{n:02d}", -DEBORD, -DEBORD, z, LARGEUR_X + DEBORD, PROF_Y + DEBORD, z + DALLE, M_DALLE, C_STRUCT)
    for lot, (x0, y0, x1, y1, typ) in LOTS.items():
        o = box(f"Lot_{n:02d}_{lot}", x0 + GAP, y0 + GAP, z + DALLE, x1 - GAP, y1 - GAP, z + H_ETAGE, M_LOT, C_LOTS)
        # données lues par la page web (exportées en "extras" glTF)
        o["etage"] = n; o["lot"] = f"{n}{lot}"; o["type"] = typ
        o["surface_m2"] = round((x1 - x0) * (y1 - y0) * 0.85)   # estimation, à remplacer
        o["statut"] = "dispo"
    box(f"Noyau_{n:02d}", *NOYAU[:2], z + DALLE, *NOYAU[2:], z + H_ETAGE, M_VERRE, C_STRUCT)
    z += H_ETAGE

# Niveaux en retrait + toiture
box(f"Dalle_toit", -DEBORD, -DEBORD, z, LARGEUR_X + DEBORD, PROF_Y + DEBORD, z + DALLE, M_DALLE, C_STRUCT)
for k in range(NIV_HAUT):
    zz = z + DALLE + k * H_ETAGE
    box(f"Retrait_{k+1}", 1.5, 3, zz, LARGEUR_X - 1.5, PROF_Y - 1, zz + H_ETAGE - 0.1, M_HAUT, C_STRUCT)
z_top = z + DALLE + NIV_HAUT * H_ETAGE
box("Pergola", 6, 2, z_top, LARGEUR_X - 4, PROF_Y - 2, z_top + 0.3, M_DALLE, C_STRUCT)
HAUTEUR = z_top + 0.3

# ---------- LUMIÈRE / CAMÉRA ----------
w = bpy.data.worlds.new("Ciel"); scn.world = w
w.use_nodes = True
w.node_tree.nodes["Background"].inputs["Color"].default_value = (0.55, 0.65, 0.78, 1)
w.node_tree.nodes["Background"].inputs["Strength"].default_value = 0.9

bpy.ops.object.light_add(type="SUN", rotation=(math.radians(50), math.radians(10), math.radians(-35)))
sun = bpy.context.active_object; sun.data.energy = 3.5; sun.data.angle = math.radians(3)

cible = bpy.data.objects.new("Cible", None); scn.collection.objects.link(cible)
cible.location = (LARGEUR_X / 2, PROF_Y / 2, HAUTEUR * 0.45)
bpy.ops.object.camera_add(location=(LARGEUR_X / 2 - 48, -62, HAUTEUR * 0.95))
cam = bpy.context.active_object; cam.data.lens = 40; scn.camera = cam
t = cam.constraints.new("TRACK_TO"); t.target = cible; t.track_axis = "TRACK_NEGATIVE_Z"; t.up_axis = "UP_Y"

# Animation : orbite de la caméra (240 images = 10 s à 24 i/s)
pivot = bpy.data.objects.new("Pivot_orbite", None); scn.collection.objects.link(pivot)
pivot.location = cible.location
cam.parent = pivot; cam.location = (cam.location.x - pivot.location.x, cam.location.y - pivot.location.y, cam.location.z - pivot.location.z)
scn.frame_start, scn.frame_end = 1, 240
pivot.rotation_euler = (0, 0, 0); pivot.keyframe_insert("rotation_euler", frame=1)
pivot.rotation_euler = (0, 0, math.radians(360)); pivot.keyframe_insert("rotation_euler", frame=241)
for fc in pivot.animation_data.action.fcurves if hasattr(pivot.animation_data.action, "fcurves") else []:
    for kp in fc.keyframe_points: kp.interpolation = "LINEAR"

# ---------- RENDU APERÇU ----------
for eng in ("BLENDER_EEVEE", "BLENDER_EEVEE_NEXT", "BLENDER_WORKBENCH"):
    try: scn.render.engine = eng; break
    except TypeError: pass
scn.render.resolution_x, scn.render.resolution_y = 1080, 1350
scn.view_settings.view_transform = "AgX" if "AgX" in [i.identifier for i in scn.view_settings.bl_rna.properties["view_transform"].enum_items] else "Filmic"
scn.frame_set(1)

os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "tour.blend"))
bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "tour.glb"), export_extras=True, export_cameras=False, export_lights=False, export_animations=False)
scn.render.filepath = os.path.join(OUT, "apercu.png")
bpy.ops.render.render(write_still=True)
open(os.path.join(OUT, "done.txt"), "w").write(f"ok {scn.render.engine} hauteur={HAUTEUR:.1f}m lots={ETAGES*len(LOTS)}")

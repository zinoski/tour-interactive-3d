# Rendu photoréaliste de la tour — 3D DOUR
# Dimensions ESTIMÉES d'après la photo. Lancer : blender --background --python tour_pro.py -- <dossier_sortie> [anim]
import bpy, bmesh, sys, os, math, random
from mathutils import Matrix, Vector

ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = ARGS[0] if ARGS else os.path.dirname(__file__)
ANIM = "anim" in ARGS
WEB = "web" in ARGS
random.seed(7)
RND_FEN = random.Random(11)   # aléatoire séparé : ne change pas la disposition du quartier
TEST = "test" in ARGS

# ---------- PARAMÈTRES ----------
ETAGES, H_ETAGE, H_RDC, NIV_HAUT = 12, 3.06, 4.5, 2
LX, LY = 28.0, 24.0                 # emprise (x = façade principale, y = façade latérale)
NOYAU = (20, 0, 28, 12)             # cage vitrée à l'angle
LOTS = {"A1": (0, 0, 10, 12, "F3"), "A2": (10, 0, 20, 12, "F4"),
        "B1": (14, 12, 28, 24, "F4"), "B2": (0, 12, 14, 24, "F3")}
SAMPLES = 256
RES = (1080, 1920)

bpy.ops.wm.read_factory_settings(use_empty=True)
scn = bpy.context.scene

# ---------- MATÉRIAUX ----------
def pin(b, names, v):
    for n in names:
        if n in b.inputs: b.inputs[n].default_value = v; return

def mat(name, rgb, rough=0.5, metal=0.0, transm=0.0, bump=0.0, noise_tint=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]
    pin(b, ["Base Color"], (*rgb, 1)); pin(b, ["Roughness"], rough); pin(b, ["Metallic"], metal)
    if transm: pin(b, ["Transmission Weight", "Transmission"], transm); pin(b, ["IOR"], 1.45)
    if bump or noise_tint:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 3.0 if not noise_tint else 0.35
        nz.inputs["Detail"].default_value = 8
        nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])
        if bump:
            bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump
            bp.inputs["Distance"].default_value = 0.02
            nt.links.new(nz.outputs["Fac"], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
        if noise_tint:
            mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"
            mix.inputs["Factor"].default_value = noise_tint
            mix.inputs["A"].default_value = (*rgb, 1)
            mix.inputs["B"].default_value = (rgb[0]*0.8, rgb[1]*0.8, rgb[2]*0.8, 1)
            nt.links.new(nz.outputs["Fac"], mix.inputs["Factor"]) if noise_tint >= 1 else None
            nt.links.new(mix.outputs["Result"], b.inputs["Base Color"])
    return m

ASSETS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "assets")
def texmat(name, tid, taille, tint=(1, 1, 1), rough_add=0.0, nstr=1.0, blanc=0.0):
    """Matériau photo Poly Haven, projection en boîte à l'échelle réelle (taille = m couverts par la texture)."""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]; L = nt.links.new
    tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1/taille, 1/taille, 1/taille); L(tc.outputs["Object"], mp.inputs["Vector"])
    def img(suffix, noncolor):
        t = nt.nodes.new("ShaderNodeTexImage"); t.projection = "BOX"; t.projection_blend = 0.25
        t.image = bpy.data.images.load(os.path.join(ASSETS, "tex", f"{tid}_{suffix}.jpg"), check_existing=True)
        if noncolor: t.image.colorspace_settings.name = "Non-Color"
        L(mp.outputs["Vector"], t.inputs["Vector"]); return t
    d, r, n = img("diff", False), img("rough", True), img("nor", True)
    mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"; mx.blend_type = "MULTIPLY"
    mx.inputs["Factor"].default_value = 1.0; mx.inputs["B"].default_value = (*tint, 1)
    L(d.outputs["Color"], mx.inputs["A"])
    if blanc:
        wm = nt.nodes.new("ShaderNodeMix"); wm.data_type = "RGBA"; wm.inputs["Factor"].default_value = blanc
        wm.inputs["B"].default_value = (0.88, 0.88, 0.87, 1); L(mx.outputs["Result"], wm.inputs["A"]); L(wm.outputs["Result"], b.inputs["Base Color"])
    else: L(mx.outputs["Result"], b.inputs["Base Color"])
    if rough_add:
        ad = nt.nodes.new("ShaderNodeMath"); ad.operation = "ADD"; ad.use_clamp = True; ad.inputs[1].default_value = rough_add
        L(r.outputs["Color"], ad.inputs[0]); L(ad.outputs[0], b.inputs["Roughness"])
    else: L(r.outputs["Color"], b.inputs["Roughness"])
    nm = nt.nodes.new("ShaderNodeNormalMap"); nm.inputs["Strength"].default_value = nstr
    L(n.outputs["Color"], nm.inputs["Color"]); L(nm.outputs["Normal"], b.inputs["Normal"])
    m["taille"] = taille; m["tex"] = tid
    return m

M = {
 "enduit":  texmat("Enduit_blanc", "white_plaster_02", 2.5, (1.1, 1.1, 1.1), nstr=0.5, blanc=0.8),
 "dalle":   mat("Nez_de_dalle", (0.93, 0.93, 0.94), 0.6),
 "cadre":   mat("Menuiserie_alu", (0.12, 0.13, 0.14), 0.35, 0.8),
 "vitre":   None,  # remplacé par fenetre_mat() plus bas
 "garde":   mat("Garde_corps_verre", (0.75, 0.85, 0.9), 0.02, transm=0.9),
 "mur_rdc": mat("Mur_RDC", (0.28, 0.29, 0.31), 0.5, 0.2),
 "vitrine": None,
 "asphalte":texmat("Asphalte", "asphalt_02", 4.0, (0.75, 0.75, 0.75)),
 "trottoir":texmat("Trottoir", "patterned_paving_02", 2.0),
 "terrain": mat("Terrain", (0.36, 0.30, 0.23), 0.95, bump=0.4, noise_tint=1),
 "marquage":mat("Marquage", (0.85, 0.85, 0.82), 0.6),
 "feuillage":mat("Feuillage", (0.12, 0.22, 0.08), 0.8, bump=0.6),
 "tronc":   mat("Tronc", (0.18, 0.12, 0.08), 0.9),
 "voisin": [texmat(f"Voisin_{i}", tid, 3.0, c) for i, (tid, c) in enumerate(
            [("beige_wall_001", (1.0, 0.92, 0.80)), ("painted_plaster_wall", (0.95, 0.62, 0.45)), ("beige_wall_001", (1.0, 1.0, 0.97)),
             ("painted_plaster_wall", (0.90, 0.80, 0.66)), ("beige_wall_001", (0.95, 0.70, 0.52))])],
 "fen_voisin": mat("Fenetre_voisin", (0.06, 0.06, 0.07), 0.3, 0.3),
}

def fenetre_mat(name, palette, cell=(1.7, 1.7, 3.06), coat=1.0, rough=0.4, emis=None, par_fenetre=True):
    """Vitrage : intérieur différent par fenêtre (rideaux, pièces sombres) + reflet du ciel par vernis."""
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree; b = nt.nodes["Principled BSDF"]; L = nt.links.new
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sn = nt.nodes.new("ShaderNodeVectorMath"); sn.operation = "SNAP"; sn.inputs[1].default_value = cell
    L(tc.outputs["Object"], sn.inputs[0])
    wn = nt.nodes.new("ShaderNodeTexWhiteNoise"); wn.noise_dimensions = "3D"; L(sn.outputs["Vector"], wn.inputs["Vector"])
    cr = nt.nodes.new("ShaderNodeValToRGB"); cr.color_ramp.interpolation = "CONSTANT"
    els = cr.color_ramp.elements
    els[0].position, els[0].color = palette[0][0], (*palette[0][1], 1)
    els[1].position, els[1].color = palette[1][0], (*palette[1][1], 1)
    for pos, col in palette[2:]:
        e = els.new(pos); e.color = (*col, 1)
    if par_fenetre:
        at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_name = "rnd"; L(at.outputs["Fac"], cr.inputs["Fac"])
    else: L(wn.outputs["Value"], cr.inputs["Fac"])
    L(cr.outputs["Color"], b.inputs["Base Color"])
    pin(b, ["Roughness"], rough); pin(b, ["Coat Weight", "Clearcoat"], coat); pin(b, ["Coat Roughness", "Clearcoat Roughness"], 0.0)
    pin(b, ["Coat IOR"], 1.52); pin(b, ["Specular IOR Level", "Specular"], 0.6)
    if emis:
        L(cr.outputs["Color"], b.inputs["Emission Color"]); pin(b, ["Emission Strength"], emis)
    import json as _j
    m["fen"] = _j.dumps({"palette": palette, "cell": list(cell), "coat": coat, "rough": rough, "emis": emis or 0, "par_fenetre": par_fenetre})
    return m

M["vitre"] = fenetre_mat("Vitrage_interieurs", [
    (0.0, (0.022, 0.022, 0.026)), (0.32, (0.58, 0.56, 0.52)), (0.52, (0.40, 0.31, 0.21)),
    (0.68, (0.05, 0.05, 0.06)), (0.82, (0.70, 0.68, 0.62)), (0.93, (0.30, 0.33, 0.36))])
M["noyau"] = fenetre_mat("Mur_rideau", [(0.0, (0.03, 0.045, 0.06)), (0.5, (0.05, 0.065, 0.08)), (0.8, (0.11, 0.12, 0.13))],
    cell=(1.33, 1.5, 3.06), rough=0.15, par_fenetre=False)
M["vitrine"] = fenetre_mat("Vitrine_eclairee", [(0.0, (0.95, 0.80, 0.60)), (0.4, (0.85, 0.85, 0.82)), (0.75, (0.25, 0.22, 0.2))],
    cell=(4.0, 4.0, 5.0), rough=0.5, emis=1.2)
M["fen_voisin"] = fenetre_mat("Fenetres_voisins", [
    (0.0, (0.02, 0.02, 0.025)), (0.4, (0.50, 0.47, 0.42)), (0.6, (0.33, 0.25, 0.17)), (0.8, (0.06, 0.06, 0.06)), (0.92, (0.62, 0.60, 0.55))],
    cell=(2.6, 2.6, 3.1), coat=0.7, rough=0.5)

# ---------- OUTILS GÉOMÉTRIE ----------
def coll(name):
    c = bpy.data.collections.new(name); scn.collection.children.link(c); return c
C_TOUR, C_LOTS, C_CTX = coll("Tour"), coll("Appartements"), coll("Quartier")

class Batch:
    """Regroupe des boîtes dans un seul maillage (rapide)."""
    def __init__(s, name, material, c):
        s.bm = bmesh.new(); s.name, s.mat, s.c = name, material, c; s.rl = s.bm.faces.layers.float.new("rnd")
    def box(s, x0, y0, z0, x1, y1, z1):
        if x1 < x0: x0, x1 = x1, x0
        if y1 < y0: y0, y1 = y1, y0
        ctr = Vector(((x0+x1)/2, (y0+y1)/2, (z0+z1)/2))
        res = bmesh.ops.create_cube(s.bm, size=1, matrix=Matrix.LocRotScale(ctr, None, Vector((x1-x0, y1-y0, z1-z0))))
        rv = RND_FEN.random()
        for f in {f for v in res["verts"] for f in v.link_faces}: f[s.rl] = rv
    def build(s):
        me = bpy.data.meshes.new(s.name); s.bm.to_mesh(me); s.bm.free()
        me.materials.append(s.mat); o = bpy.data.objects.new(s.name, me); s.c.objects.link(o); return o

def jeu(prefixe):
    return {k: Batch(f"{prefixe}_{k}", M[k], C_TOUR) for k in ["dalle", "cadre", "vitre", "garde", "enduit", "noyau"]}
def construire(jeu_):
    for b in jeu_.values():
        if len(b.bm.verts): b.build()
        else: b.bm.free()
B = jeu("RDC"); B["vitre"] = Batch("RDC_vitrine", M["vitrine"], C_TOUR)

def single(name, x0, y0, z0, x1, y1, z1, material, c):
    b = Batch(name, material, c); b.box(x0, y0, z0, x1, y1, z1); return b.build()

# Ouverture sur une façade : face = (axe fixe 'x'|'y', valeur, normale ±1), u = position le long, z = bas
def ouverture(face, u0, u1, z0, z1, balcon=False):
    ax, val, nrm = face
    e = 0.03 * nrm  # léger débord devant le mur
    def bx(batch, ua, ub, za, zb, d0, d1):
        if ax == "y": batch.box(ua, val + d0*nrm, za, ub, val + d1*nrm, zb)
        else:         batch.box(val + d0*nrm, ua, za, val + d1*nrm, ub, zb)
    bx(B["vitre"], u0, u1, z0, z1, -0.02, 0.02)              # vitrage
    t = 0.07                                                 # cadre alu
    bx(B["cadre"], u0 - t, u1 + t, z1, z1 + t, 0, 0.09)
    bx(B["cadre"], u0 - t, u1 + t, z0 - t, z0, 0, 0.12)
    bx(B["cadre"], u0 - t, u0, z0, z1, 0, 0.09)
    bx(B["cadre"], u1, u1 + t, z0, z1, 0, 0.09)
    bx(B["cadre"], (u0+u1)/2 - 0.025, (u0+u1)/2 + 0.025, z0, z1, 0, 0.06)
    if balcon:
        bx(B["dalle"], u0 - 0.5, u1 + 0.5, z0 - 0.22, z0 - 0.02, 0, 1.35)   # dalle balcon
        bx(B["garde"], u0 - 0.5, u1 + 0.5, z0 - 0.02, z0 + 1.0, 1.3, 1.33)  # garde-corps verre
        bx(B["cadre"], u0 - 0.5, u1 + 0.5, z0 + 1.0, z0 + 1.05, 1.27, 1.36) # main courante
        bx(B["garde"], u0 - 0.5, u0 - 0.47, z0 - 0.02, z0 + 1.0, 0, 1.33)
        bx(B["garde"], u1 + 0.47, u1 + 0.5, z0 - 0.02, z0 + 1.0, 0, 1.33)

# Façades : (face, segments [u0,u1] hors noyau)
FACES = [
    (("y", 0.0, -1), [(0, 20)]),   # façade principale
    (("x", LX, 1),  [(12, 24)]),   # façade latérale visible
    (("y", LY, 1),  [(0, 28)]),    # arrière
    (("x", 0.0, -1), [(0, 24)]),   # côté gauche
]

# ---------- TOUR ----------
# RDC commerces
single("RDC_structure", 0.3, 0.3, 0, LX - 0.3, LY - 0.3, H_RDC, M["mur_rdc"], C_TOUR)
for (ax, val, nrm), segs in FACES:
    for s0, s1 in [(0, LX)] if ax == "y" else [(0, LY)]:
        u = s0 + 0.6
        while u + 3.6 <= s1:
            ouverture((ax, val, nrm), u, u + 3.2, 0.15, H_RDC - 0.6)
            u += 4.0
B["dalle"].box(-1.2, -2.2, H_RDC - 0.35, LX + 1.2, LY + 1.0, H_RDC - 0.1)  # auvent
construire(B)

z = H_RDC
for n in range(1, ETAGES + 1):
    B = jeu(f"E{n:02d}")
    B["dalle"].box(-0.12, -0.12, z, LX + 0.12, LY + 0.12, z + 0.25)     # nez de dalle
    for lot, (x0, y0, x1, y1, typ) in LOTS.items():
        o = single(f"Lot_{n:02d}_{lot}", x0, y0, z + 0.25, x1, y1, z + H_ETAGE, M["enduit"], C_LOTS)
        o["etage"], o["lot"], o["type"] = n, f"{n}{lot}", typ
    # noyau vitré : mur rideau
    zb, zt = z + 0.25, z + H_ETAGE
    B["noyau"].box(NOYAU[0], NOYAU[1] - 0.05, zb, NOYAU[2], NOYAU[1] + 0.02, zt)
    B["noyau"].box(NOYAU[2] - 0.02, NOYAU[1], zb, NOYAU[2] + 0.05, NOYAU[3], zt)
    x = NOYAU[0]
    while x <= NOYAU[2] + 0.01:
        B["cadre"].box(x - 0.03, NOYAU[1] - 0.12, zb, x + 0.03, NOYAU[1], zt); x += 1.33
    y = NOYAU[1]
    while y <= NOYAU[3] + 0.01:
        B["cadre"].box(NOYAU[2], y - 0.03, zb, NOYAU[2] + 0.12, y + 0.03, zt); y += 1.5
    B["cadre"].box(NOYAU[0], NOYAU[1] - 0.12, zt - 0.06, NOYAU[2], NOYAU[1], zt)
    B["cadre"].box(NOYAU[2], NOYAU[1], zt - 0.06, NOYAU[2] + 0.12, NOYAU[3], zt)
    # fenêtres et balcons
    for face, segs in FACES:
        for s0, s1 in segs:
            k, u = 0, s0 + 0.7
            while u + 1.6 <= s1 - 0.4:
                if k % 2 == 0:
                    ouverture(face, u, u + 2.0, zb + 0.05, zb + 2.25, balcon=True); u += 2.0 + 1.6
                else:
                    ouverture(face, u, u + 1.3, zb + 0.95, zb + 2.3); u += 1.3 + 1.6
                k += 1
    construire(B)
    z += H_ETAGE

# niveaux en retrait + toiture
B = jeu("Toit")
B["dalle"].box(-0.12, -0.12, z, LX + 0.12, LY + 0.12, z + 0.3)
for k in range(NIV_HAUT):
    zz = z + 0.3 + k * H_ETAGE
    B["enduit"].box(1.5, 3, zz, LX - 1.5, LY - 1, zz + H_ETAGE - 0.25)
    B["dalle"].box(1.3, 2.8, zz + H_ETAGE - 0.25, LX - 1.3, LY - 0.8, zz + H_ETAGE)
    u = 2.5
    while u + 2.4 <= LX - 2.5:
        ouverture(("y", 3.0, -1), u, u + 2.4, zz + 0.1, zz + 2.4); u += 3.6
z_top = z + 0.3 + NIV_HAUT * H_ETAGE
for xb in range(4, int(LX) - 2, 3):  # pergola
    B["dalle"].box(xb, 1.0, z_top + 0.4, xb + 0.25, LY - 2, z_top + 0.7)
for xp, yp in [(4, 1), (LX - 3, 1), (4, LY - 2.2), (LX - 3, LY - 2.2)]:
    B["dalle"].box(xp, yp, z_top, xp + 0.3, yp + 0.3, z_top + 0.7)
B["garde"].box(-0.1, -0.15, z + 0.3, LX + 0.1, -0.12, z + 1.4)
HAUTEUR = z_top + 0.7

construire(B)

# ---------- QUARTIER ----------
single("Terrain", -40000, -40000, -0.1, 40000, 40000, -0.02, M["terrain"], C_CTX)
single("Trottoir_tour", -60, -6, -0.02, 90, 0, 0.12, M["trottoir"], C_CTX)
single("Chaussee", -300, -24, -0.03, 300, -6, 0.0, M["asphalte"], C_CTX)
single("Trottoir_face", -300, -29, -0.02, 300, -24, 0.12, M["trottoir"], C_CTX)
mk = Batch("Marquages", M["marquage"], C_CTX)
for xm in range(-120, 150, 9): mk.box(xm, -9.6, 0.0, xm + 4.5, -9.45, 0.01); mk.box(xm, -20.6, 0.0, xm + 4.5, -20.45, 0.01)
mk.box(-300, -6.4, 0, 300, -6.3, 0.01); mk.box(-300, -23.7, 0, 300, -23.6, 0.01)
mk.build()

def voisin(x0, y0, x1, y1, h):
    m = random.choice(M["voisin"])
    single("Immeuble_voisin", x0, y0, 0, x1, y1, h, m, C_CTX)
    fw = Batch("Fenetres_voisin", M["fen_voisin"], C_CTX)
    zf = 3.2
    while zf + 1.4 < h:
        u = x0 + 1.0
        while u + 1.2 < x1 - 0.5:
            fw.box(u, y0 - 0.03, zf, u + 1.1, y0 + 0.02, zf + 1.3); u += 2.6
        v = y0 + 1.0
        while v + 1.2 < y1 - 0.5:
            fw.box(x0 - 0.03, v, zf, x0 + 0.02, v + 1.1, zf + 1.3)
            fw.box(x1 - 0.02, v, zf, x1 + 0.03, v + 1.1, zf + 1.3); v += 2.6
        zf += 3.1
    fw.build()

for (x0, x1) in [(-14, -2), (-27, -15), (-41, -28), (-56, -42)]:
    voisin(x0, 0.5, x1, 0.5 + random.uniform(12, 20), random.choice([9.5, 12.6, 15.7, 18.8]))
for (x0, x1) in [(31, 43), (44, 55), (56, 70), (71, 84)]:
    voisin(x0, 0.5, x1, 0.5 + random.uniform(12, 20), random.choice([6.4, 9.5, 12.6, 15.7]))
for i in range(22):
    x0 = random.uniform(-60, 80); y0 = random.uniform(30, 120)
    voisin(x0, y0, x0 + random.uniform(10, 18), y0 + random.uniform(10, 16), random.choice([6.4, 9.5, 12.6, 15.7, 21.9]))
for i in range(14):
    x0 = random.choice([random.uniform(-110, -40), random.uniform(75, 140)]); y0 = random.uniform(-90, -32)
    voisin(x0, y0, x0 + random.uniform(10, 18), y0 + random.uniform(10, 16), random.choice([6.4, 9.5, 12.6]))

ville = [Batch(f"Ville_{i}", m, C_CTX) for i, m in enumerate(M["voisin"])]
for i in range(900):
    a = random.uniform(0, 2*math.pi); r = random.uniform(130, 900)
    x0, y0 = LX/2 + r*math.cos(a), LY/2 + r*math.sin(a)
    if -40 < y0 < -6 or abs(y0 + 15) < 12: continue
    w_, d_ = random.uniform(10, 26), random.uniform(10, 22)
    random.choice(ville).box(x0, y0, 0, x0 + w_, y0 + d_, random.choice([6.4, 9.5, 12.6, 15.7, 18.8, 25, 34]))
for i in range(2600):   # ville lointaine jusqu'à 3 km
    a = random.uniform(0, 2*math.pi); r = random.uniform(900, 3000)
    x0, y0 = LX/2 + r*math.cos(a), LY/2 + r*math.sin(a)
    w_, d_ = random.uniform(14, 40), random.uniform(14, 34)
    random.choice(ville).box(x0, y0, 0, x0 + w_, y0 + d_, random.choice([6.4, 9.5, 12.6, 15.7, 18.8, 25, 34, 45]))
for v in ville: v.build()
before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=os.path.join(ASSETS, "tree", "island_tree_02.gltf"))
imp = [o for o in bpy.data.objects if o not in before]
roots = [o for o in imp if o.parent is None]
bb = [o.matrix_world @ Vector(c) for o in imp if o.type == "MESH" for c in o.bound_box]
h_arbre = max(v.z for v in bb) - min(v.z for v in bb)
proto = bpy.data.collections.new("Arbre_modele")
for o in imp:
    for c in o.users_collection: c.objects.unlink(o)
    proto.objects.link(o)
for r in roots: r.location = (0, 0, 0)
for xt in range(-55, 90, 9):
    if 0 < xt < 28 and xt % 18: continue
    inst = bpy.data.objects.new("Arbre", None); inst.instance_type = "COLLECTION"; inst.instance_collection = proto
    sc = random.uniform(6.5, 8.5) / h_arbre; inst.scale = (sc, sc, sc)
    inst.location = (xt + random.uniform(-0.6, 0.6), -3.05, 0.12); inst.rotation_euler.z = random.uniform(0, 6.28)
    C_CTX.objects.link(inst)


# ---------- DÉTAILS RÉALISME ----------
M["metal"]  = mat("Metal", (0.55, 0.56, 0.58), 0.3, 1.0)
M["beton"]  = mat("Beton_tram", (0.45, 0.44, 0.42), 0.9, bump=0.3)
M["pneu"]   = mat("Pneu", (0.02, 0.02, 0.02), 0.8)
M["citerne"]= mat("Citerne", (0.85, 0.86, 0.88), 0.4)
M["lampe"]  = mat("Lampadaire", (0.2, 0.21, 0.22), 0.4, 0.7)
PEINTURES = [(0.8, 0.8, 0.82), (0.02, 0.02, 0.025), (0.5, 0.52, 0.55), (0.55, 0.05, 0.04), (0.9, 0.9, 0.9), (0.08, 0.12, 0.3), (0.35, 0.36, 0.38)]
M_PEINT = [mat(f"Peinture_{i}", c, 0.15, 0.6) for i, c in enumerate(PEINTURES)]

# tramway : plateforme + rails + poteaux caténaire
single("Plateforme_tram", -300, -17.6, 0.0, 300, -12.4, 0.06, M["beton"], C_CTX)
rl = Batch("Rails", M["metal"], C_CTX)
for yr in (-16.9, -15.5, -14.5, -13.1): rl.box(-300, yr - 0.04, 0.06, 300, yr + 0.04, 0.16)
for xp in range(-150, 200, 28):
    rl.box(xp - 0.12, -15.12, 0, xp + 0.12, -14.88, 7.2); rl.box(xp - 0.06, -17.2, 6.9, xp + 0.06, -12.8, 7.0)
for yw in (-16.2, -13.8): rl.box(-300, yw - 0.01, 6.6, 300, yw + 0.01, 6.62)
rl.build()

# lampadaires
lp = Batch("Lampadaires", M["lampe"], C_CTX)
for xl in range(-60, 100, 22):
    lp.box(xl - 0.1, -5.6, 0, xl + 0.1, -5.4, 9); lp.box(xl - 0.06, -7.2, 8.8, xl + 0.06, -5.5, 8.95)
    lp.box(xl - 0.25, -7.6, 8.6, xl + 0.25, -6.9, 8.85)
lp.build()

# voitures : carrosseries lissées (berline + citadine), roues, jantes, phares
def peinture(name, rgb):
    m = mat(name, rgb, 0.28, 0.55); b = m.node_tree.nodes["Principled BSDF"]
    pin(b, ["Coat Weight", "Clearcoat"], 1.0); pin(b, ["Coat Roughness", "Clearcoat Roughness"], 0.03)
    return m
PEINT = [peinture(f"Peinture_{i}", c) for i, c in enumerate(
    [(0.85, 0.85, 0.86), (0.85, 0.85, 0.86), (0.015, 0.015, 0.018), (0.45, 0.47, 0.5), (0.6, 0.62, 0.64),
     (0.5, 0.03, 0.02), (0.05, 0.09, 0.25), (0.25, 0.26, 0.27)])]   # blanc et gris majoritaires, comme en ville
M["chrome"] = mat("Jante_alu", (0.75, 0.76, 0.78), 0.2, 1.0)
M["phare"] = mat("Phare", (0.9, 0.9, 0.85), 0.05, 0.3)
M["feu"] = mat("Feu_arriere", (0.5, 0.02, 0.02), 0.15)
M["vitre_auto"] = mat("Vitre_auto", (0.02, 0.025, 0.03), 0.02, 0.6)

PROFILS = {  # x, z_bas, z_ceinture, z_haut, demi-largeur
 "berline": [(-2.30, .36, .70, .74, .80), (-2.18, .30, .86, .92, .86), (-1.55, .28, .89, .98, .89), (-1.05, .28, .91, 1.02, .90),
             (-0.55, .28, .92, 1.42, .90), (0.45, .28, .92, 1.45, .90), (0.95, .28, .90, 1.06, .90), (1.65, .30, .85, .93, .88),
             (2.15, .34, .76, .80, .84), (2.30, .40, .64, .68, .78)],
 "citadine": [(-1.95, .34, .78, .84, .80), (-1.85, .30, .90, 1.30, .84), (-1.45, .28, .92, 1.47, .86), (0.35, .28, .92, 1.50, .86),
              (0.85, .28, .90, 1.05, .86), (1.55, .30, .84, .92, .84), (1.90, .36, .72, .76, .80), (2.00, .42, .62, .66, .74)],
}
def faire_modele(nom):
    P = PROFILS[nom]; bm = bmesh.new(); rings = []
    for x, zb, zc, zh, hw in P:
        cab = zh - zc > 0.3
        hr = hw * (0.72 if cab else 0.92)
        pts = [(x, -hw*0.9, zb), (x, hw*0.9, zb), (x, hw, zb + 0.18), (x, hw, zc), (x, hr, zh), (x, -hr, zh), (x, -hw, zc), (x, -hw, zb + 0.18)]
        rings.append(([bm.verts.new(p) for p in pts], cab))
    n = 8
    for (a, ca), (b, cb) in zip(rings, rings[1:]):
        for k in range(n):
            f = bm.faces.new((a[k], a[(k+1) % n], b[(k+1) % n], b[k]))
            f.material_index = 1 if ((ca and cb and k in (3, 5)) or (ca != cb and k == 4)) else 0
    bm.faces.new(list(reversed(rings[0][0]))); bm.faces.new(rings[-1][0])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(f"Carrosserie_{nom}"); bm.to_mesh(me); bm.free()
    me.materials.append(PEINT[0]); me.materials.append(M["vitre_auto"])
    # roues, jantes, phares (objet séparé, non lissé)
    bw = bmesh.new()
    def piece(geom_fn, idx):
        before = set(bw.faces); geom_fn()
        for f in set(bw.faces) - before: f.material_index = idx
    L_ = P[-1][0] - P[0][0]; ex = (P[0][0] + 0.62, P[-1][0] - 0.72); hw = max(p[4] for p in P)
    for xw in ex:
        for side in (-1, 1):
            for r, w, idx, off in ((0.32, 0.21, 0, 0.0), (0.21, 0.02, 1, 0.105)):
                mtx = Matrix.Translation((xw, side * (hw - 0.08 + off), 0.32)) @ Matrix.Rotation(math.pi/2, 4, "X")
                piece(lambda: bmesh.ops.create_cone(bw, cap_ends=True, segments=20, radius1=r, radius2=r, depth=w, matrix=mtx), idx)
    for side in (-1, 1):
        piece(lambda: bmesh.ops.create_cube(bw, size=1, matrix=Matrix.LocRotScale(Vector((P[-1][0] - 0.06, side * (hw - 0.22), P[-1][2] + 0.02)), None, Vector((0.08, 0.32, 0.1)))), 2)
        piece(lambda: bmesh.ops.create_cube(bw, size=1, matrix=Matrix.LocRotScale(Vector((P[0][0] + 0.05, side * (hw - 0.2), P[0][2] + 0.05)), None, Vector((0.08, 0.3, 0.1)))), 3)
    mw = bpy.data.meshes.new(f"Roues_{nom}"); bw.to_mesh(mw); bw.free()
    for m in (M["pneu"], M["chrome"], M["phare"], M["feu"]): mw.materials.append(m)
    return me, mw
MODELES = {k: faire_modele(k) for k in PROFILS}

def voiture(x, y, sens):
    nom = random.choices(list(MODELES), weights=(1, 2))[0]
    me, mw = MODELES[nom]
    o = bpy.data.objects.new("Voiture", me); C_CTX.objects.link(o)
    o.material_slots[0].link = "OBJECT"; o.material_slots[0].material = random.choice(PEINT)
    sd = o.modifiers.new("lissage", "SUBSURF"); sd.levels = sd.render_levels = 2
    for p in me.polygons: p.use_smooth = True
    w_ = bpy.data.objects.new("Roues", mw); C_CTX.objects.link(w_); w_.parent = o
    o.location = (x, y, 0.0); o.rotation_euler.z = 0 if sens > 0 else math.pi
    o.rotation_euler.z += random.uniform(-0.03, 0.03)
for i in range(30):
    lane = random.choice([(-8.0, 1), (-10.8, 1), (-19.2, -1), (-22.0, -1)])
    voiture(random.uniform(-90, 120), lane[0], lane[1])
for xc in range(-40, 80, 6):               # stationnement le long des trottoirs
    if random.random() < 0.6: voiture(xc + random.uniform(-0.5, 0.5), -6.9 if random.random() < 0.3 else -23.1, 1)

# citernes et acrotères sur les toits voisins (typique Algérie)
ct = Batch("Acroteres", M["voisin"][2], C_CTX)
for o in [o for o in C_CTX.objects if o.name.startswith("Immeuble_voisin")]:
    bb = [o.matrix_world @ Vector(v) for v in o.bound_box]
    x0 = min(v.x for v in bb); x1 = max(v.x for v in bb); y0 = min(v.y for v in bb); y1 = max(v.y for v in bb); h = max(v.z for v in bb)
    ct.box(x0, y0, h, x1, y0 + 0.2, h + 0.9); ct.box(x0, y1 - 0.2, h, x1, y1, h + 0.9)
    ct.box(x0, y0, h, x0 + 0.2, y1, h + 0.9); ct.box(x1 - 0.2, y0, h, x1, y1, h + 0.9)
    for k in range(random.randint(1, 4)):
        bpy.ops.mesh.primitive_cylinder_add(radius=random.uniform(0.45, 0.65), depth=1.3,
            location=(random.uniform(x0 + 1.5, x1 - 1.5), random.uniform(y0 + 1.5, y1 - 1.5), h + 0.65))
        cy_ = bpy.context.active_object; cy_.data.materials.append(M["citerne"])
        for cc in cy_.users_collection: cc.objects.unlink(cy_)
        C_CTX.objects.link(cy_)
    bv = o.modifiers.new("biseau", "BEVEL"); bv.width = 0.05; bv.segments = 2
ct.build()

# salissures réalistes : angles assombris (occlusion) + coulures verticales
def salir(m, ao=0.35, coulures=0.12):
    nt = m.node_tree; b = nt.nodes["Principled BSDF"]; L = nt.links.new
    src = b.inputs["Base Color"].links[0].from_socket if b.inputs["Base Color"].is_linked else None
    col = b.inputs["Base Color"].default_value[:]
    aon = nt.nodes.new("ShaderNodeAmbientOcclusion"); aon.samples = 8; aon.inputs["Distance"].default_value = 0.9
    m1 = nt.nodes.new("ShaderNodeMix"); m1.data_type = "RGBA"; m1.blend_type = "MULTIPLY"; m1.inputs["Factor"].default_value = ao
    if src: L(src, m1.inputs["A"])
    else: m1.inputs["A"].default_value = col
    rmp = nt.nodes.new("ShaderNodeValToRGB"); rmp.color_ramp.elements[0].color = (0.45, 0.43, 0.40, 1)
    L(aon.outputs["AO"], rmp.inputs["Fac"]); L(rmp.outputs["Color"], m1.inputs["B"])
    tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (5.0, 5.0, 0.25)
    nz = nt.nodes.new("ShaderNodeTexNoise"); nz.inputs["Scale"].default_value = 1.5; nz.inputs["Detail"].default_value = 6
    L(tc.outputs["Object"], mp.inputs["Vector"]); L(mp.outputs["Vector"], nz.inputs["Vector"])
    r2 = nt.nodes.new("ShaderNodeValToRGB"); r2.color_ramp.elements[0].position = 0.45; r2.color_ramp.elements[0].color = (0.72, 0.70, 0.66, 1)
    r2.color_ramp.elements[1].position = 0.62
    L(nz.outputs["Fac"], r2.inputs["Fac"])
    m2 = nt.nodes.new("ShaderNodeMix"); m2.data_type = "RGBA"; m2.blend_type = "MULTIPLY"; m2.inputs["Factor"].default_value = coulures
    L(m1.outputs["Result"], m2.inputs["A"]); L(r2.outputs["Color"], m2.inputs["B"]); L(m2.outputs["Result"], b.inputs["Base Color"])
salir(M["enduit"], 0.35, 0.10); salir(M["dalle"], 0.3, 0.08)
for mv_ in M["voisin"]: salir(mv_, 0.45, 0.25)

# immeubles voisins : climatiseurs, paraboles, rideaux métalliques (typique Algérie)
M["clim"] = mat("Climatiseur", (0.80, 0.80, 0.78), 0.45)
M["parabole"] = mat("Parabole", (0.78, 0.78, 0.80), 0.35, 0.3)
M["rideau_m"] = mat("Rideau_metallique", (0.42, 0.43, 0.44), 0.5, 0.6, bump=0.5)
clim, para, rid = Batch("Climatiseurs", M["clim"], C_CTX), Batch("Paraboles_pieds", M["parabole"], C_CTX), Batch("Rideaux_metal", M["rideau_m"], C_CTX)
for o in [o for o in C_CTX.objects if o.name.startswith("Immeuble_voisin")]:
    bb = [o.matrix_world @ Vector(v) for v in o.bound_box]
    x0 = min(v.x for v in bb); x1 = max(v.x for v in bb); y0 = min(v.y for v in bb); y1 = max(v.y for v in bb); h = max(v.z for v in bb)
    zf = 3.2
    while zf + 1.4 < h:
        u = x0 + 1.0
        while u + 1.2 < x1 - 0.5:
            if random.random() < 0.3: clim.box(u + 0.1, y0 - 0.35, zf - 0.75, u + 0.95, y0, zf - 0.2)
            u += 2.6
        v = y0 + 1.0
        while v + 1.2 < y1 - 0.5:
            if random.random() < 0.25: clim.box(x1, v + 0.1, zf - 0.75, x1 + 0.35, v + 0.95, zf - 0.2)
            if random.random() < 0.25: clim.box(x0 - 0.35, v + 0.1, zf - 0.75, x0, v + 0.95, zf - 0.2)
            v += 2.6
        zf += 3.1
    u = x0 + 0.4
    while u + 2.6 < x1:
        if random.random() < 0.75: rid.box(u, y0 - 0.06, 0.05, u + 2.5, y0, 2.7)
        u += 3.0
    for k in range(random.randint(1, 5)):
        px_, py_ = random.uniform(x0 + 1, x1 - 1), random.uniform(y0 + 1, y1 - 1)
        para.box(px_ - 0.03, py_ - 0.03, h, px_ + 0.03, py_ + 0.03, h + 1.0)
        bpy.ops.mesh.primitive_cone_add(vertices=24, radius1=0.45, radius2=0.05, depth=0.16, location=(px_, py_ - 0.15, h + 1.15),
                                        rotation=(math.radians(random.uniform(45, 60)), 0, math.radians(random.choice([170, 180, 190]))))
        d_ = bpy.context.active_object; d_.name = "Parabole"; d_.data.materials.append(M["parabole"])
        for cc in d_.users_collection: cc.objects.unlink(d_)
        C_CTX.objects.link(d_)
clim.build(); para.build(); rid.build()

# biseaux sur la tour (accroche la lumière sur les arêtes)
for o in list(C_LOTS.objects) + [o for o in C_TOUR.objects if o.name in ("dalle", "enduit")]:
    bv = o.modifiers.new("biseau", "BEVEL"); bv.width = 0.03; bv.segments = 2; bv.limit_method = "ANGLE"

# brume atmosphérique légère
hz = single("Brume", -6000, -6000, -1, 6000, 6000, 600, mat("tmp", (1, 1, 1)), C_CTX)
mv = bpy.data.materials.new("Brume_vol"); mv.use_nodes = True; nn = mv.node_tree
nn.nodes.remove(nn.nodes["Principled BSDF"])
pv_ = nn.nodes.new("ShaderNodeVolumePrincipled"); pv_.inputs["Density"].default_value = 0.00032
pv_.inputs["Color"].default_value = (0.75, 0.82, 0.92, 1)
nn.links.new(pv_.outputs["Volume"], nn.nodes["Material Output"].inputs["Volume"])
hz.data.materials.clear(); hz.data.materials.append(mv)

# ---------- CIEL & SOLEIL ----------
w = bpy.data.worlds.new("Ciel"); scn.world = w; w.use_nodes = True
nt = w.node_tree; bg = nt.nodes["Background"]
env = nt.nodes.new("ShaderNodeTexEnvironment")
env.image = bpy.data.images.load(os.path.join(ASSETS, "ciel_4k.hdr"))
# trouver le soleil dans le HDRI (pixel le plus lumineux) et l'orienter
import numpy as np
W_, H_ = env.image.size; px = np.empty(W_ * H_ * 4, dtype=np.float32); env.image.pixels.foreach_get(px)
bi = int(np.argmax(px.reshape(-1, 4)[:, :3].sum(axis=1)))
u = (bi % W_ + 0.5) / W_; v = (bi // W_ + 0.5) / H_
az_hdri = (0.5 - u) * 2 * math.pi
SOLEIL_AZ = math.radians(-122)          # direction d'où vient la lumière (façade principale + latérale éclairées)
tcw = nt.nodes.new("ShaderNodeTexCoord"); mpw = nt.nodes.new("ShaderNodeMapping")
mpw.inputs["Rotation"].default_value[2] = az_hdri - SOLEIL_AZ
nt.links.new(tcw.outputs["Generated"], mpw.inputs["Vector"]); nt.links.new(mpw.outputs["Vector"], env.inputs["Vector"])
nt.links.new(env.outputs["Color"], bg.inputs["Color"])
bg.inputs["Strength"].default_value = 1.0
print("SOLEIL HDRI elevation", round(math.degrees((v - 0.5) * math.pi), 1))

# ---------- CAMÉRA ----------
cible = bpy.data.objects.new("Cible", None); scn.collection.objects.link(cible)
cible.location = (LX * 0.55, LY * 0.4, HAUTEUR * 0.43)
bpy.ops.object.camera_add(location=(LX + 34, -62, HAUTEUR * 1.05))
cam = bpy.context.active_object; cam.data.lens = 34; scn.camera = cam
cam.data.sensor_width = 36; cam.data.clip_end = 60000
tc = cam.constraints.new("TRACK_TO"); tc.target = cible; tc.track_axis = "TRACK_NEGATIVE_Z"; tc.up_axis = "UP_Y"

if ANIM:  # orbite lente de 120° sur 8 s (Reel)
    pv = bpy.data.objects.new("Pivot", None); scn.collection.objects.link(pv); pv.location = cible.location
    cam.parent = pv; cam.location = cam.location - pv.location
    scn.frame_start, scn.frame_end = 1, 200; scn.render.fps = 25
    pv.rotation_euler.z = math.radians(-35); pv.keyframe_insert("rotation_euler", frame=1)
    pv.rotation_euler.z = math.radians(55);  pv.keyframe_insert("rotation_euler", frame=200)

# ---------- RENDU ----------
scn.render.engine = "CYCLES"
cy = scn.cycles
try:
    prefs = bpy.context.preferences.addons["cycles"].preferences
    for dt in ("OPTIX", "CUDA", "HIP", "ONEAPI", "METAL"):
        try:
            prefs.compute_device_type = dt; prefs.get_devices()
            gpus = [d for d in prefs.devices if d.type != "CPU"]
            if gpus:
                for d in prefs.devices: d.use = True
                cy.device = "GPU"; break
        except TypeError: pass
except Exception: pass
cy.samples = 32 if TEST else (SAMPLES if not ANIM else 48)
cy.use_denoising = True
cy.max_bounces = 12; cy.glossy_bounces = 6; cy.transmission_bounces = 8
cy.sample_clamp_indirect = 8.0; cy.caustics_reflective = False; cy.caustics_refractive = False
scn.render.resolution_x, scn.render.resolution_y = RES
scn.render.resolution_percentage = 50 if TEST else (100 if (ANIM or WEB) else 150)   # rendu 1,5x puis réduit en post
vt = [i.identifier for i in scn.view_settings.bl_rna.properties["view_transform"].enum_items]
scn.view_settings.view_transform = "AgX" if "AgX" in vt else "Filmic"
for look in ("AgX - Medium High Contrast", "Medium High Contrast"):
    try: scn.view_settings.look = look; break
    except TypeError: pass
scn.view_settings.exposure = -0.4


if WEB:
    import json
    bpy.data.objects.remove(bpy.data.objects["Brume"])
    # matériaux texturés -> UV en boîte à l'échelle réelle + matériau glTF simple
    simples = {}
    def simple(m):
        if m.name in simples: return simples[m.name]
        tid, t = m["tex"], m["taille"]
        n = bpy.data.materials.new(m.name + "_web"); n.use_nodes = True; nt_ = n.node_tree; b = nt_.nodes["Principled BSDF"]
        if tid == "white_plaster_02": pin(b, ["Base Color"], (0.86, 0.86, 0.85, 1))
        else:
            im = nt_.nodes.new("ShaderNodeTexImage"); im.image = bpy.data.images.load(os.path.join(ASSETS, "tex", f"{tid}_diff.jpg"), check_existing=True)
            nt_.links.new(im.outputs["Color"], b.inputs["Base Color"])
        nm_ = nt_.nodes.new("ShaderNodeNormalMap"); ni = nt_.nodes.new("ShaderNodeTexImage")
        ni.image = bpy.data.images.load(os.path.join(ASSETS, "tex", f"{tid}_nor.jpg"), check_existing=True); ni.image.colorspace_settings.name = "Non-Color"
        nt_.links.new(ni.outputs["Color"], nm_.inputs["Color"]); nt_.links.new(nm_.outputs["Normal"], b.inputs["Normal"])
        pin(b, ["Roughness"], 0.85); simples[m.name] = (n, t); return simples[m.name]
    for o in list(bpy.data.objects):
        if o.type != "MESH" or not o.data.materials or "tex" not in o.data.materials[0]: continue
        nmat, t = simple(o.data.materials[0])
        if o.name == "Terrain": t = 40.0
        bm = bmesh.new(); bm.from_mesh(o.data); uv = bm.loops.layers.uv.verify()
        for f in bm.faces:
            a = max(range(3), key=lambda i: abs(f.normal[i]))
            for lp in f.loops:
                c = lp.vert.co
                lp[uv].uv = ((c.y, c.z) if a == 0 else (c.x, c.z) if a == 1 else (c.x, c.y))
                lp[uv].uv = (lp[uv].uv[0] / t, lp[uv].uv[1] / t)
        bm.to_mesh(o.data); bm.free()
        o.data.materials[0] = nmat
    # vitrages : intérieur par fenêtre -> couleurs de sommets (lisibles par le web)
    fen_web = {}
    for o in list(bpy.data.objects):
        if o.type != "MESH" or not o.data.materials or not o.data.materials[0] or "fen" not in o.data.materials[0]: continue
        src = o.data.materials[0]; cfg = json.loads(src["fen"]); pal = cfg["palette"]; me = o.data
        def teinte(v):
            c = pal[0][1]
            for p, col in pal:
                if v >= p: c = col
            return c
        rnd = me.attributes.get("rnd")
        ca = me.color_attributes.new("Col", "BYTE_COLOR", "CORNER")
        for poly in me.polygons:
            if cfg["par_fenetre"] and rnd: v = rnd.data[poly.index].value
            else:
                cc = poly.center; cl = cfg["cell"]
                v = random.Random(hash((int(cc.x // cl[0]), int(cc.y // cl[1]), int(cc.z // cl[2])))).random()
            col = teinte(v)
            for li in poly.loop_indices: ca.data[li].color = (*col, 1.0)
        if src.name not in fen_web:
            n = bpy.data.materials.new(src.name + "_web"); n.use_nodes = True; nt_ = n.node_tree; b = nt_.nodes["Principled BSDF"]
            vc = nt_.nodes.new("ShaderNodeVertexColor"); vc.layer_name = "Col"; nt_.links.new(vc.outputs["Color"], b.inputs["Base Color"])
            pin(b, ["Roughness"], cfg["rough"]); pin(b, ["Coat Weight", "Clearcoat"], cfg["coat"]); pin(b, ["Coat Roughness", "Clearcoat Roughness"], 0.0)
            if cfg["emis"]:
                pin(b, ["Emission Color"], (1.0, 0.86, 0.66, 1)); pin(b, ["Emission Strength"], cfg["emis"] * 0.5)
            fen_web[src.name] = n
        me.materials[0] = fen_web[src.name]
    # Terrain raisonnable pour le web
    tr_ = bpy.data.objects["Terrain"]; tr_.scale = (0.03, 0.03, 1)
    # ciel allégé pour le web
    env.image.scale(2048, 1024); env.image.filepath_raw = os.path.join(ASSETS, "ciel_web.hdr"); env.image.file_format = "HDR"; env.image.save()
    json.dump({"soleil_az": SOLEIL_AZ, "soleil_el": (v - 0.5) * math.pi, "u_soleil": u, "hauteur": HAUTEUR},
              open(os.path.join(OUT, "tour_web.json"), "w"))
    bpy.ops.export_scene.gltf(filepath=os.path.join(OUT, "tour_web.glb"), export_extras=True, export_apply=True,
        export_cameras=False, export_lights=False, export_animations=False, export_image_format="JPEG", export_jpeg_quality=85)
    open(os.path.join(OUT, "done.txt"), "w").write("ok web")
    raise SystemExit

os.makedirs(OUT, exist_ok=True)
bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "tour_pro.blend"))
if ANIM:
    scn.render.image_settings.file_format = "FFMPEG"
    scn.render.ffmpeg.format = "MPEG4"; scn.render.ffmpeg.codec = "H264"; scn.render.ffmpeg.constant_rate_factor = "HIGH"
    scn.render.filepath = os.path.join(OUT, "reel_orbite.mp4")
    bpy.ops.render.render(animation=True)
else:
    scn.render.filepath = os.path.join(OUT, "rendu_pro.png")
    bpy.ops.render.render(write_still=True)
open(os.path.join(OUT, "done.txt"), "w").write(f"ok device={cy.device} hauteur={HAUTEUR:.1f}")

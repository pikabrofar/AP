# chars_v2.py - polished Roblox-style character kit for the Blender Shorts (wall / village story), 12-09.
# Standalone: blender -b --factory-startup --python anim_work/chars_v2.py -- [demo|quick|audit]
# Import:     import chars_v2 as CV
#             ch = CV.build_character("Tom", "kid")            # outfits: kid grandpa grandma guard villager_m villager_f elder
#             CV.set_expression(ch, "sad", 1.0, frame=12)       # neutral happy sad scared shocked angry determined tearful worried awe
#             CV.set_viseme(ch, "open", 1.0, frame=14)          # closed open o ee (None = rest);  CV.blink(ch, 1.0, frame=20)
#             CV.pose(ch, head=(rx,ry,rz), RA=(..), LA=(..), RL=(..), LL=(..))   degrees, R6 joints
# Space = bshort R6: feet z 0, torso x+-1 y+-0.5 z2..4, neck z 4, face +Y, char right = +X. Root empty "<name>", parts <name>_Torso/_Head/_RightArm/_LeftArm/_RightLeg/_LeftLeg.
# Face = one mesh "<name>_Face" (child of the head): modeled eyeballs + lids + brows + nose + lipped mouth with teeth/tongue, tears, sweat, blush.
#   Shape keys: x_<expression>, v_<viseme>, blink. No decals.
# Facial-hair safety (old-pipeline bug: rigid moustache boxes at hard-coded z vs a mouth whose top moves per expression):
#   every mouth vertex is clamped into a protected band [vm - LO_MAX, vm + UP_MAX] for every key AND every expression+viseme sum (audit()),
#   moustache is rigid on the head strictly above vm + UP_MAX, beard strictly below vm - LO_MAX. Same parent (head) -> immune to head rotation/scale.
import bpy, bmesh, math, os, sys, random
from mathutils import Vector, Matrix

R = math.radians
AW = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(AW, "out", "char_models")
EXPRESSIONS = ["neutral", "happy", "sad", "scared", "shocked", "angry", "determined", "tearful", "worried", "awe"]
VISEMES = ["closed", "open", "o", "ee"]
CHARS = {}

# ---------------- head shape (head-local: origin at the neck, +Y = face, +Z up) ----------------
HC, HR, HH, HCR = 0.62, 0.62, 0.62, 0.22      # centre height, radius, half height, corner radius (rounded Roblox cylinder)
UP_MAX, LO_MAX = 0.12, 0.26                     # protected mouth band around vm (upper / lower reach of any lip vertex, any key sum)
BUD = {"e": (0.05, 0.13), "v": (0.02, 0.07)}    # per-key (up, down) displacement budget from the neutral curve: expression + viseme sum fits the band

def prof(z):
    a = abs(z); s = 1 if z >= 0 else -1; k = HH - HCR
    if a <= k: return HR, 1.0, 0.0
    dz = min(a - k, HCR); rr = math.sqrt(max(HCR * HCR - dz * dz, 0.0))
    return HR - HCR + rr, rr / HCR, s * dz / HCR

def surf(u, v, off=0.0):
    """point on the head surface at (u = +X, v = up from head centre), pushed `off` along the normal; returns (pos, normal)"""
    r, nr, nz = prof(v)
    x = max(-0.985 * r, min(0.985 * r, u)); y = math.sqrt(max(r * r - x * x, 1e-9))
    n = Vector((x / r * nr, y / r * nr, nz)).normalized()
    return Vector((x, y, v + HC)) + n * off, n

def prof_s(s):
    """(r, z, nr, nz) along the head profile, s 0 = top centre .. 1 = bottom centre"""
    k = HH - HCR; a = HR - HCR; L = [a, math.pi / 2 * HCR, 2 * k, math.pi / 2 * HCR, a]; d = max(0.0, min(1.0, s)) * sum(L)
    if d <= L[0]: return d, HH, 0.0, 1.0
    d -= L[0]
    if d <= L[1]: t = d / HCR; return a + HCR * math.sin(t), k + HCR * math.cos(t), math.sin(t), math.cos(t)
    d -= L[1]
    if d <= L[2]: return HR, k - d, 1.0, 0.0
    d -= L[2]
    if d <= L[3]: t = d / HCR; return a + HCR * math.cos(t), -k - HCR * math.sin(t), math.cos(t), -math.sin(t)
    d -= L[3]; return max(a - d, 0.0), -HH, 0.0, -1.0

def head_pt(phi, s, off=0.0):   # phi 0 = face (+Y), +90 deg = +X
    r, z, nr, nz = prof_s(s); n = Vector((nr * math.sin(phi), nr * math.cos(phi), nz))
    return Vector((r * math.sin(phi), r * math.cos(phi), z + HC)) + n * off, n

# ---------------- materials ----------------
_MATS = {}
def _sock(node, ident):
    for s_ in node.inputs:
        if s_.identifier == ident: return s_
def mat(name, col, rough=0.5, metal=0.0, bump=None, sss=0.0, emit=0.0, alpha=1.0, coat=0.0, sheen=0.0, spec=0.5, var=0.0):
    """bump = (scale xyz, strength[, 'noise'|'wave']); var = colour variation from the same noise"""
    if name in _MATS: return _MATS[name]
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    def si(k, v):
        if k in b.inputs: b.inputs[k].default_value = v
    si("Base Color", (*col, 1)); si("Roughness", rough); si("Metallic", metal); si("Specular IOR Level", spec)
    if sss: si("Subsurface Weight", sss); si("Subsurface Radius", (1.0, 0.4, 0.25)); si("Subsurface Scale", 0.06)
    if emit: si("Emission Color", (*col, 1)); si("Emission Strength", emit)
    if coat: si("Coat Weight", coat); si("Coat Roughness", 0.06)
    if sheen: si("Sheen Weight", sheen)
    if alpha < 1:
        si("Alpha", alpha)
        try: m.surface_render_method = "BLENDED"
        except Exception: m.blend_method = "BLEND"
    if bump:
        tc = nt.nodes.new("ShaderNodeTexCoord"); mp = nt.nodes.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = bump[0]
        nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
        if len(bump) > 2 and bump[2] == "wave":
            tx = nt.nodes.new("ShaderNodeTexWave"); tx.inputs["Distortion"].default_value = 3.0; tx.inputs["Detail"].default_value = 4.0
        else:
            tx = nt.nodes.new("ShaderNodeTexNoise"); tx.inputs["Detail"].default_value = 8.0
        tx.inputs["Scale"].default_value = 1.0
        nt.links.new(mp.outputs["Vector"], tx.inputs["Vector"])
        bp = nt.nodes.new("ShaderNodeBump"); bp.inputs["Strength"].default_value = bump[1]; bp.inputs["Distance"].default_value = 0.02
        nt.links.new(tx.outputs["Fac"], bp.inputs["Height"]); nt.links.new(bp.outputs["Normal"], b.inputs["Normal"])
        if var:
            mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"
            _sock(mx, "A_Color").default_value = (*[c * (1 - var) for c in col], 1); _sock(mx, "B_Color").default_value = (*col, 1)
            nt.links.new(tx.outputs["Fac"], _sock(mx, "Factor_Float"))
            out = next(o for o in mx.outputs if o.identifier == "Result_Color"); nt.links.new(out, b.inputs["Base Color"])
    _MATS[name] = m
    return m

def cloth(name, col, kind):
    return {"wool": lambda: mat(name, col, 0.85, bump=((70, 70, 70), 0.22), sheen=0.5, var=0.12),
            "linen": lambda: mat(name, col, 0.8, bump=((110, 110, 110), 0.14), sheen=0.3, var=0.08),
            "knit": lambda: mat(name, col, 0.9, bump=((40, 40, 40), 0.35, "wave"), sheen=0.6, var=0.15),
            "leather": lambda: mat(name, col, 0.42, bump=((28, 28, 28), 0.16), coat=0.15, var=0.18),
            "metal": lambda: mat(name, col, 0.26, metal=1.0, bump=((3, 3, 90), 0.05), var=0.06),
            "brass": lambda: mat(name, col, 0.3, metal=1.0),
            "wood": lambda: mat(name, col, 0.6, bump=((6, 6, 60), 0.3), var=0.25),
            "hair": lambda: mat(name, col, 0.42, bump=((90, 90, 4), 0.14), sheen=0.4, var=0.2, spec=0.6),
            "rope": lambda: mat(name, col, 0.9, bump=((10, 10, 10), 0.5, "wave"), var=0.2)}[kind]()

# ---------------- mesh builder ----------------
class MB:
    def __init__(s): s.V = []; s.F = []
    def v(s, p): s.V.append(Vector(p)); return len(s.V) - 1
    def f(s, idx, m, ref=None): s.F.append((tuple(idx), m, ref))
    def strip(s, A, B, m, ref=None, closed=False):
        n = len(A)
        for j in range(n if closed else n - 1):
            k = (j + 1) % n; s.f((A[j], A[k], B[k], B[j]), m, ref)
    def rows(s, rows, m, ref=None, closed=False, mats=None):
        for i in range(len(rows) - 1): s.strip(rows[i], rows[i + 1], mats[i] if mats else m, ref, closed)
    def fan(s, ring, centre, m, ref=None):
        for j in range(len(ring)): s.f((centre, ring[j], ring[(j + 1) % len(ring)]), m, ref)

def mb_mesh(name, mb, orient=None):
    """faces oriented away from their ref point (evaluated on `orient` positions); material index = m"""
    P = orient or mb.V; faces, mi = [], []
    for idx, m, ref in mb.F:
        u = []
        for i in idx:
            if i not in u: u.append(i)
        if len(u) < 3: continue
        if ref is not None:
            n = Vector()
            for i in range(len(u)): n += P[u[i]].cross(P[u[(i + 1) % len(u)]])
            c = sum((P[i] for i in u), Vector()) / len(u)
            if n.length > 1e-12 and n.dot(c - Vector(ref)) < 0: u.reverse()
        faces.append(u); mi.append(m)
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in mb.V], [], faces)
    me.polygons.foreach_set("material_index", mi); me.polygons.foreach_set("use_smooth", [True] * len(faces))
    return me

def tube_rings(mb, pts, radii, upv, segs=8, off=None):
    """rings around a polyline; upv: fixed vector or callable(i) -> preferred 'up'; off: centre shift along up (sits on a surface)"""
    rings = []
    for i, p in enumerate(pts):
        a, b = pts[max(0, i - 1)], pts[min(len(pts) - 1, i + 1)]; T = (b - a).normalized() if (b - a).length > 1e-9 else Vector((0, 0, 1))
        up = upv(i) if callable(upv) else Vector(upv)
        n = (up - T * up.dot(T)); n = n.normalized() if n.length > 1e-9 else T.orthogonal().normalized(); bn = T.cross(n)
        r = radii(i) if callable(radii) else radii; c = p + n * ((off(i) if callable(off) else off) if off is not None else 0.0)
        rings.append([mb.v(c + (n * math.sin(2 * math.pi * k / segs) + bn * math.cos(2 * math.pi * k / segs)) * r) for k in range(segs)])
    return rings

def tube_mesh(pts, radii, upv=(0, 0, 1), segs=8, cap=True):
    mb = MB(); pts = [Vector(p) for p in pts]; rings = tube_rings(mb, pts, radii, upv, segs)
    mb.rows(rings, 0, None, closed=True)
    if cap:
        for ring, p in ((rings[0], pts[0]), (rings[-1], pts[-1])): mb.fan(ring, mb.v(p), 0)
    me = mb_mesh("tube", mb)
    _fix_normals(me); return me

def _fix_normals(me):
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()

def ell_mesh(c, rad, segs=16, rings=10, rot=None):
    bm = bmesh.new(); bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=1.0)
    M = (rot.to_matrix() if rot else Matrix.Identity(3)) @ Matrix.Diagonal(Vector(rad))
    for v in bm.verts: v.co = Vector(c) + M @ v.co
    for f in bm.faces: f.smooth = True
    me = bpy.data.meshes.new("ell"); bm.to_mesh(me); bm.free(); return me

def rbox(x0, x1, y0, y1, z0, z1, r=0.1, cuts=4, fold=None, flare=None, bulge=None):
    """bevelled (rounded) box; fold(p, n) -> normal displacement; flare=(amount, ztop, zbot) widens x/y about the z axis toward zbot;
    bulge(p) -> extra +Y offset for front faces"""
    bm = bmesh.new(); bmesh.ops.create_cube(bm, size=1.0)
    if cuts: bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=cuts, use_grid_fill=True)
    ext = lambda v: sum(abs(abs(c) - 0.5) < 1e-5 for c in v.co)
    E = [e for e in bm.edges if ext(e.verts[0]) >= 2 and ext(e.verts[1]) >= 2]
    sx, sy, sz = x1 - x0, y1 - y0, z1 - z0
    for v in bm.verts: v.co = Vector(((v.co.x + 0.5) * sx + x0, (v.co.y + 0.5) * sy + y0, (v.co.z + 0.5) * sz + z0))
    r = min(r, 0.45 * min(sx, sy, sz))
    if r > 0.004:
        bmesh.ops.bevel(bm, geom=E + list({v for e in E for v in e.verts}), offset=r, offset_type="OFFSET", profile_type="SUPERELLIPSE",
                        segments=3, profile=0.5, affect="EDGES", clamp_overlap=True)
    bm.normal_update()
    if flare:
        a, zt, zb = flare
        for v in bm.verts:
            t = max(0.0, min(1.0, (zt - v.co.z) / (zt - zb))); k = 1 + a * t; v.co.x *= k; v.co.y *= k
    if bulge:
        for v in bm.verts:
            if v.normal.y > 0.2: v.co.y += bulge(v.co) * v.normal.y
    if fold:
        bm.normal_update(); D = [(v, fold(v.co.copy(), v.normal.copy())) for v in bm.verts]
        for v, d in D: v.co += v.normal * d
    for f in bm.faces: f.smooth = True
    me = bpy.data.meshes.new("rb"); bm.to_mesh(me); bm.free(); return me

def revolve(profile, segs=48, phi_open=None, ref=Vector((0, 0, 0.6))):
    """surface of revolution around head-local Z; profile [(r, z)] top->bottom; phi_open(z) -> half-angle of a front opening (rad)"""
    mb = MB(); rows = []
    for r, z in profile:
        a = phi_open(z) if phi_open else 0.0
        rows.append([mb.v((r * math.sin(a + (2 * math.pi - 2 * a) * k / segs), r * math.cos(a + (2 * math.pi - 2 * a) * k / segs), z)) for k in range(segs + 1)])
    mb.rows(rows, 0, None)
    me = mb_mesh("rev", mb); _fix_normals(me); return me

def metaball_mesh(tag, balls, res=0.028):
    """balls: [(co, radius)]; returns a smooth mesh (visible radius ~0.65 x radius for a lone ball)"""
    mbd = bpy.data.metaballs.new("MB" + tag); mbd.resolution = res; mbd.render_resolution = res; mbd.threshold = 0.6
    for co, r in balls:
        e = mbd.elements.new(); e.co = co; e.radius = r
    ob = bpy.data.objects.new("MB" + tag, mbd); bpy.context.scene.collection.objects.link(ob)
    dg = bpy.context.evaluated_depsgraph_get(); dg.update()
    me = bpy.data.meshes.new_from_object(ob.evaluated_get(dg))
    bpy.data.objects.remove(ob); bpy.data.metaballs.remove(mbd)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    return me

# ---------------- fold patterns (displacement along the normal) ----------------
def fold_fn(kind, seed=1):
    rnd = random.Random(seed); ph = [rnd.uniform(0, 6.283) for _ in range(8)]; S = math.sin
    def f(p, n):
        side = 1.0 - min(1.0, abs(n.z) * 1.4)
        if side <= 0: return 0.0
        if kind == "shirt":
            q = p.z + 0.75 * abs(p.x); w = max(0.15, 1.0 - (p.z - 1.9) / 2.1)
            d = 0.02 * w * S(9 * q + ph[0] + 0.8 * S(3 * p.x + ph[1])) + 0.006 * S(17 * p.z + 5 * p.x + ph[2])
        elif kind == "pants":
            w = math.exp(-((p.z - 1.05) / 0.22) ** 2) + 0.9 * math.exp(-((p.z - 0.72) / 0.12) ** 2) + 0.25
            d = 0.026 * w * S(17 * p.z + 2.5 * S(4 * p.x + ph[3]) + ph[4]) + 0.005 * S(13 * p.z + 7 * p.y)
        elif kind == "sleeve":
            w = math.exp(-((p.z - 3.0) / 0.22) ** 2) + 0.9 * math.exp(-((p.z - 2.72) / 0.12) ** 2) + 0.25
            d = 0.024 * w * S(19 * p.z + 2.0 * S(5 * p.y + ph[5]) + ph[6])
        elif kind == "quilt":
            d = 0.024 * abs(S(math.pi * p.z / 0.24)) ** 0.6 + 0.008 * abs(S(math.pi * (p.x + p.y) / 0.34)) - 0.016
        elif kind in ("skirt", "robe"):
            ang = math.atan2(p.y, p.x); t = max(0.0, min(1.0, (2.1 - p.z) / 1.9))
            d = (0.012 + 0.035 * t) * S(12 * ang + 1.5 * S(3 * p.z + ph[1]) + ph[0])
            if kind == "robe": d += 0.01 * S(9 * (p.z + 0.5 * abs(p.x)) + ph[2])
        else: d = 0.0
        return d * side
    return f

# ---------------- face: parametric generator with fixed topology -> shape keys ----------------
NEUT = dict(Eu=38, tu=0, cu=0, El=34, tl=0, cl=0, ps=1.0, gx=0.0, gy=0.0, hl=1.0, bi=0.0, bo=0.0, ba=0.012, bsq=0.0,
            mc=0.012, mwm=1.0, ou=0.005, ol=0.006, mp=1.0, tlo=0.0, wave=0.0, mv=0.0, tears=0.0, stream=0.0, sweat=0.0, blush=0.0)
EXPR = {
    "neutral": {},
    "happy": dict(Eu=40, El=66, cl=14, bi=0.035, bo=0.03, ba=0.025, mc=0.07, mwm=1.15, ou=0.018, ol=0.08, mp=0.8, blush=1.0),
    "sad": dict(Eu=50, tu=-20, El=40, gy=-0.12, bi=0.075, bo=-0.03, ba=-0.01, mc=-0.055, mwm=0.85, ou=0.005, ol=0.01, tears=0.8, stream=0.3),
    "scared": dict(Eu=22, El=30, ps=0.62, bi=0.085, bo=0.035, bsq=0.03, mc=-0.02, mwm=1.05, ou=0.03, ol=0.05, mp=0.55, tlo=1.0, wave=0.01, sweat=1.0),
    "shocked": dict(Eu=14, El=26, ps=0.5, hl=0.8, bi=0.1, bo=0.09, ba=0.03, mc=0.0, mwm=0.55, ou=0.06, ol=0.12, mp=0.5),
    "angry": dict(Eu=60, tu=32, El=46, ps=0.85, bi=-0.085, bo=0.035, bsq=0.04, mc=-0.035, ou=0.03, ol=0.035, mp=0.35, tlo=1.0),
    "determined": dict(Eu=52, tu=18, El=52, bi=-0.05, bo=0.012, bsq=0.02, mc=-0.008, mwm=0.9, ou=0.003, ol=0.004, mv=0.0),
    "tearful": dict(Eu=30, tu=-14, El=42, cl=6, ps=1.2, hl=1.6, gy=0.0, bi=0.09, bo=-0.02, bsq=0.02, mc=-0.045, mwm=0.9, ou=0.02, ol=0.055, mp=0.7,
                    wave=0.008, tears=1.0, stream=1.0, blush=0.6),
    "worried": dict(Eu=40, tu=-8, El=36, gx=0.16, bi=0.07, bsq=0.02, mwm=0.6, mc=-0.015, ou=0.012, ol=0.022, mp=0.8, wave=0.007, sweat=0.7),
    "awe": dict(Eu=24, El=30, ps=1.35, hl=1.9, gy=0.14, bi=0.08, bo=0.06, ba=0.03, mwm=0.7, mc=0.025, ou=0.03, ol=0.075, mp=0.7, blush=0.5),
}
VIS = {"closed": dict(ou=0.002, ol=0.002, mwm=0.95), "open": dict(ou=0.032, ol=0.075, mp=0.75), "o": dict(mwm=0.55, ou=0.05, ol=0.07, mp=0.5),
       "ee": dict(mwm=1.22, mc=0.02, ou=0.016, ol=0.03, mp=0.4)}
BLINK = dict(Eu=100, El=82)
(M_SCL, M_IRIS, M_IRISD, M_PUP, M_HL, M_SKIN, M_LASH, M_LIDL, M_BROW, M_MOUTH, M_TEETH, M_TONGUE, M_LIP, M_TEAR, M_BLUSH, M_WRINK) = range(16)
HCV = Vector((0, 0, HC))

def _eye_frame(fid, s):
    u = s * fid["ue"]; c0, n = surf(u, fid["ve"], 0)
    f = n; up = (Vector((0, 0, 1)) - f * f.z).normalized(); a = up.cross(f).normalized()
    if a.x * u > 0: a = -a                     # +a = toward the nose
    c = c0 - f * fid["edep"]
    M = Matrix((a * fid["ex"], up * fid["ey"], f * fid["ez"])).transposed()
    return c, M, a

def _lid_edge(P, upper, th):
    E0, t, cu = (P["Eu"], P["tu"], P["cu"]) if upper else (P["El"], P["tl"], P["cl"])
    return R(E0 + t * math.cos(th) + cu * math.sin(th) ** 2)

def _cap(mb, c, M, g, amax, rad, nr, nseg, mats, ref, bup=Vector((0, 1, 0))):
    g = g.normalized(); b1 = bup.cross(g).normalized(); b2 = g.cross(b1)
    ctr = mb.v(c + M @ (g * rad)); rows = []
    for i in range(1, nr + 1):
        al = amax * i / nr
        rows.append([mb.v(c + M @ ((g * math.cos(al) + (b1 * math.cos(2 * math.pi * k / nseg) + b2 * math.sin(2 * math.pi * k / nseg)) * math.sin(al)) * rad)) for k in range(nseg)])
    mb.fan(rows[0], ctr, mats[0], ref)
    for i in range(nr - 1): mb.strip(rows[i], rows[i + 1], mats[min(i + 1, len(mats) - 1)], ref, closed=True)

def _eye(mb, fid, P, s):
    c, M, a = _eye_frame(fid, s); sx = 1 if a.x > 0 else -1   # unit-space +x == world +x when sx = 1
    _cap(mb, c, M, Vector((0, 0, 1)), R(118), 1.0, 9, 28, [M_SCL], c)
    g = Vector((P["gx"] * sx, P["gy"], 1.0))
    _cap(mb, c, M, g, R(36), 1.004, 4, 28, [M_IRIS, M_IRIS, M_IRIS, M_IRISD], c)
    _cap(mb, c, M, g, R(15) * P["ps"], 1.008, 2, 20, [M_PUP], c)
    gn = g.normalized()
    _cap(mb, c, M, gn + Vector((-0.30 * sx, 0.36, 0)), R(7.5) * P["hl"], 1.013, 2, 12, [M_HL], c)
    _cap(mb, c, M, gn + Vector((0.26 * sx, -0.26, 0)), R(3.2) * P["hl"], 1.013, 1, 8, [M_HL], c)
    TH = [R(7 + 166 * k / 15) for k in range(16)]; back = R(-58)
    for upper in (True, False):
        sg = 1 if upper else -1
        def pt(th, ps_, rad): return c + M @ (Vector((math.cos(th), sg * math.sin(th) * math.cos(ps_), math.sin(th) * math.sin(ps_))) * rad)
        E = [_lid_edge(P, upper, th) for th in TH]; rows = []
        for fr in (0, 0.45, 0.75, 0.9, 1.0): rows.append([mb.v(pt(th, back + (e - back) * fr, 1.075)) for th, e in zip(TH, E)])
        rows.append([mb.v(pt(th, e + R(4), 1.05)) for th, e in zip(TH, E)])
        rows.append([mb.v(pt(th, e + R(1), 1.016)) for th, e in zip(TH, E)])
        rows.append([mb.v(pt(th, back, 1.016)) for th in TH])
        edge = M_LASH if upper else M_LIDL
        mb.rows(rows, None, c, mats=[M_SKIN, M_SKIN, M_SKIN, edge if upper else M_SKIN, edge, edge, M_SKIN])

def _brow(mb, fid, P, s):
    ui, uo = fid["ue"] - 0.125 - P["bsq"], fid["ue"] + 0.15; n = 11; segs = 8; rings = []
    for i in range(n):
        t = i / (n - 1); u = ui + (uo - ui) * t
        v = fid["bv"] + P["bi"] * (1 - t) + P["bo"] * t + P["ba"] * math.sin(math.pi * t) + fid["bv_s"] * (1 - t)
        h = fid["bh"] * (1.0 - 0.5 * t) * (0.35 if i in (0, n - 1) else 1.0); bt = fid["bt"] * (0.5 if i in (0, n - 1) else 1.0)
        rings.append([mb.v(surf(s * u, v + 0.5 * h * math.cos(2 * math.pi * k / segs), 0.006 + bt * max(-0.3, math.sin(2 * math.pi * k / segs)))[0]) for k in range(segs)])
    mb.rows(rings, M_BROW, HCV, closed=True)
    mb.fan(rings[0], mb.v(surf(s * ui, fid["bv"] + P["bi"] + fid["bv_s"], 0.01)[0]), M_BROW, HCV)
    mb.fan(rings[-1], mb.v(surf(s * uo, fid["bv"] + P["bo"], 0.01)[0]), M_BROW, HCV)

def mouth_band(fid): return fid["vm"] - LO_MAX, fid["vm"] + UP_MAX

def _mouth(mb, fid, P):
    N = 18; w = fid["mw"] * P["mwm"]; vm = fid["vm"] + P["mv"]; p = P["mp"]
    bu, bd = BUD[P.get("_bud", "e")]; v0 = fid["vm"]
    up0 = lambda t: v0 + NEUT["mc"] * t * t + NEUT["ou"] * (1 - t * t)     # neutral curves: every key's lips stay within budget of these
    lo0 = lambda t: v0 + NEUT["mc"] * t * t - NEUT["ol"] * (1 - t * t)
    T = [-math.cos(math.pi * k / N) for k in range(N + 1)]
    mid = lambda t: vm + P["mc"] * t * t + P["wave"] * math.sin(3 * math.pi * t)
    g = lambda t: max(0.0, 1 - t * t) ** p
    up = lambda t: min(up0(t) + bu, mid(t) + P["ou"] * g(t))
    lo = lambda t: max(lo0(t) - bd, min(up(t) - 0.002, mid(t) - P["ol"] * g(t)))
    gap = lambda t: up(t) - lo(t)
    S = lambda u, v, off: surf(u, v, off)[0]
    mb.rows([[mb.v(S(w * t, lo(t) + gap(t) * k / 4, 0.006 - 0.003 * math.sin(math.pi * k / 4))) for t in T] for k in range(5)], M_MOUTH, HCV)
    T2 = [0.62 * t for t in T]
    mb.rows([[mb.v(S(w * t, lo(t) + gap(t) * (0.05 + 0.4 * (k / 2) * math.sqrt(max(0, 1 - (t / 0.62) ** 2))), 0.0085 + 0.003 * (k == 1))) for t in T2] for k in range(3)], M_TONGUE, HCV)
    T3 = [0.84 * t for t in T]
    mb.rows([[mb.v(S(w * t, up(t) + 0.003 - min(0.034, 0.42 * gap(t)) * k / 2, 0.011 + 0.003 * (k == 1))) for t in T3] for k in range(3)], M_TEETH, HCV)
    mb.rows([[mb.v(S(w * t, lo(t) - 0.002 + min(0.034 * P["tlo"], 0.42 * gap(t)) * k / 2, 0.011 + 0.002 * (k == 1))) for t in T3] for k in range(3)], M_TEETH, HCV)
    pts = [(w * t, up(t), t, True) for t in T] + [(w * t, lo(t), t, False) for t in reversed(T)]
    rings = [[], [], [], []]; n = len(pts)
    for i, (u, v, t, top) in enumerate(pts):
        a, b = pts[i - 1], pts[(i + 1) % n]; tx, ty = b[0] - a[0], b[1] - a[1]; L = math.hypot(tx, ty) or 1.0
        nx, ny = -ty / L, tx / L
        if (ny < 0) == top and abs(t) < 0.97: nx, ny = -nx, -ny
        nx += 0.8 * t * (1 - g(t)); L = math.hypot(nx, ny) or 1.0; nx, ny = nx / L, ny / L
        lw = (0.02 if top else 0.028) * (0.35 + 0.65 * g(t) ** 0.5)
        for k, (f, off) in enumerate(((0, 0.0075), (0.45, 0.02), (1.0, 0.015), (1.7, 0.0))):
            rings[k].append(mb.v(S(u + nx * lw * f, v + ny * lw * f, off)))
    mb.rows(rings, None, HCV, closed=True, mats=[M_LIP, M_LIP, M_SKIN])

def _nose(mb, fid):
    c0, n = surf(0, fid["nv"], 0); c = c0 - n * fid["nose"][2] * 0.45
    M = Matrix((Vector((1, 0, 0)) * fid["nose"][0], Vector((0, 0, 1)) * fid["nose"][1], n * fid["nose"][2])).transposed()
    _cap(mb, c, M, Vector((0, -0.15, 1)), R(175), 1.0, 9, 18, [M_SKIN], c)

def _tears(mb, fid, P, s):
    c, M, a = _eye_frame(fid, s); amt = P["tears"]
    TH = [R(28 + 124 * k / 9) for k in range(10)]
    def lp(th, d, rad):
        ps_ = _lid_edge(P, False, th) + R(d); return c + M @ (Vector((math.cos(th), -math.sin(th) * math.cos(ps_), math.sin(th) * math.sin(ps_))) * rad)
    rows = [[mb.v(c + (lp(th, d, r) - c) * amt) for th in TH] for d, r in ((-6, 1.08), (2, 1.13), (9, 1.075))]
    mb.rows(rows, M_TEAR, c)
    L = P["stream"]; u0 = fid["ue"] + 0.035; v0 = fid["ve"] - fid["ey"] * 0.8; NS = 10
    anchor = surf(s * u0, v0, -0.06)[0]; k_ = min(1.0, L * 4)
    path = [(s * (u0 + 0.045 * f + 0.015 * math.sin(4 * f)), v0 - 0.34 * f) for f in [L * i / (NS - 1) for i in range(NS)]]
    rad = [0.012 + 0.008 * i / (NS - 1) for i in range(NS)]; rad[-3:] = [0.03, 0.033, 0.0]
    pts = [surf(u, v, 0)[0] for u, v in path]; nrm = [surf(u, v, 0)[1] for u, v in path]
    rings = tube_rings(mb, [anchor + (p - anchor) * k_ for p in pts], lambda i: rad[i] * k_, lambda i: nrm[i], 8, off=lambda i: rad[i] * k_ * 0.45)
    mb.rows(rings, M_TEAR, HCV, closed=True)

def _sweat(mb, fid, P):
    amt = P["sweat"]; c0, n = surf(-0.47, 0.25, 0.035); anchor = surf(-0.47, 0.25, -0.06)[0]; h = Vector((0, 0, 1)).cross(n).normalized()
    top = mb.v(anchor + (c0 + Vector((0, 0, 0.075)) - anchor) * amt); rows = []
    for i in range(1, 9):
        al = math.pi * i / 9; r = 0.04 * math.sin(al) * (1 - 0.5 * max(math.cos(al), 0)); z = 0.04 * math.cos(al) * (1.7 if math.cos(al) > 0 else 1)
        rows.append([mb.v(anchor + (c0 + n * r * math.sin(2 * math.pi * k / 10) + h * r * math.cos(2 * math.pi * k / 10) + Vector((0, 0, z)) - anchor) * amt) for k in range(10)])
    bot = mb.v(anchor + (c0 - Vector((0, 0, 0.04)) - anchor) * amt)
    mb.fan(rows[0], top, M_TEAR, c0); mb.rows(rows, M_TEAR, c0, closed=True); mb.fan(rows[-1], bot, M_TEAR, c0)

def _blush(mb, fid, P, s):
    b = P["blush"]; cu, cv = s * 0.34, fid["ve"] - 0.16
    ctr = mb.v(surf(cu, cv, 0.005)[0])
    rings = [[mb.v(surf(cu + 0.1 * b * f * math.cos(2 * math.pi * k / 16), cv + 0.055 * b * f * math.sin(2 * math.pi * k / 16), 0.0045 - 0.002 * f)[0]) for k in range(16)] for f in (0.55, 1.0)]
    mb.fan(rings[0], ctr, M_BLUSH, HCV); mb.strip(rings[0], rings[1], M_BLUSH, HCV, closed=True)

def _wrinkles(mb, fid):
    lines = []
    for v0, wd in ((0.47, 0.2), (0.53, 0.15)): lines.append([(x, v0 + 0.012 * math.cos(x * 9)) for x in [wd * (i / 6 - 0.5) * 2 for i in range(7)]])
    for s in (-1, 1):
        for k in (-1, 0, 1): lines.append([(s * (fid["ue"] + fid["ex"] + 0.03 + 0.06 * i / 3), fid["ve"] + k * 0.03 * i / 3) for i in range(4)])
        lines.append([(s * (0.15 + 0.07 * i / 5), fid["nv"] - 0.06 - 0.17 * i / 5) for i in range(6)])
    for ln in lines:
        P = [surf(u, v, 0)[0] for u, v in ln]; N = [surf(u, v, 0)[1] for u, v in ln]; n = len(P)
        rings = tube_rings(mb, P, lambda i: 0.008 * math.sin(math.pi * (i + 0.5) / n), lambda i: N[i], 6, off=0.0)
        mb.rows(rings, M_WRINK, HCV, closed=True)

def face_build(fid, e):
    P = dict(NEUT); P.update(e); mb = MB()
    for s in (1, -1): _eye(mb, fid, P, s); _brow(mb, fid, P, s); _tears(mb, fid, P, s); _blush(mb, fid, P, s)
    _mouth(mb, fid, P); _nose(mb, fid); _sweat(mb, fid, P)
    if fid.get("age"): _wrinkles(mb, fid)
    return mb

def _mouth_ids(fid):
    """vertex index range of the mouth (constant topology)"""
    P = dict(NEUT); mb = MB()
    for s in (1, -1): _eye(mb, fid, P, s); _brow(mb, fid, P, s); _tears(mb, fid, P, s); _blush(mb, fid, P, s)
    a = len(mb.V); _mouth(mb, fid, P); return a, len(mb.V)

def face_mesh(name, fid, mats):
    mo = face_build(fid, dict(tears=1, stream=1, sweat=1, blush=1, ou=0.05, ol=0.05, tlo=1))
    me = mb_mesh(name, mo); [me.materials.append(m) for m in mats]
    ob = bpy.data.objects.new(name, me)
    base = face_build(fid, {}).V
    me.vertices.foreach_set("co", [c for v in base for c in v])
    ob.shape_key_add(name="Basis", from_mix=False)
    for k, spec in [("x_" + e, EXPR[e]) for e in EXPRESSIONS[1:]] + [("v_" + v, dict(VIS[v], _bud="v")) for v in VISEMES] + [("blink", BLINK)]:
        kb = ob.shape_key_add(name=k, from_mix=False); kb.data.foreach_set("co", [c for v in face_build(fid, spec).V for c in v])
    for kb in ob.data.shape_keys.key_blocks[1:]: kb.value = 0.0          # Blender 5.2 creates new keys at 1.0
    try: ob.visible_shadow = False   # tiny face parts: skip shadow-map noise; the head itself still shadows
    except Exception: pass
    return ob

def audit(fid, verbose=False):
    """worst-case mouth extent over every expression x viseme superposition (shape keys add deltas); must stay inside the protected band"""
    a, b = _mouth_ids(fid); base = face_build(fid, {}).V
    keys = {e: face_build(fid, EXPR[e]).V for e in EXPRESSIONS}; vis = {v: face_build(fid, dict(VIS[v], _bud="v")).V for v in VISEMES}; vis[None] = base
    lo_b, up_b = mouth_band(fid); worst = [9, -9]
    for e, ke in keys.items():
        for v, kv in vis.items():
            for i in range(a, b):
                z = (ke[i] + kv[i] - base[i]).z - HC; worst[0] = min(worst[0], z); worst[1] = max(worst[1], z)
    ok = worst[0] >= lo_b - 1e-4 and worst[1] <= up_b + 1e-4
    if verbose: print("mouth band", round(lo_b, 3), round(up_b, 3), "worst", [round(x, 3) for x in worst], "OK" if ok else "FAIL")
    return ok, worst

# ---------------- outfits ----------------
SKIN = dict(light=(0.98, 0.72, 0.54), warm=(0.95, 0.68, 0.5), tan=(0.78, 0.5, 0.32), brown=(0.5, 0.3, 0.18), old=(0.94, 0.7, 0.56))
FID0 = dict(ue=0.205, ve=0.05, ex=0.112, ey=0.138, ez=0.105, edep=0.078, iris=(0.3, 0.2, 0.1), bv=0.255, bv_s=0.0, bh=0.05, bt=0.03,
            vm=-0.26, mw=0.155, nv=-0.075, nose=(0.065, 0.055, 0.06), age=0, lash=(0.07, 0.045, 0.035))
OUTFITS = {
    "kid": dict(scale=0.8, hs=1.2, skin="light", hair=("kid", (0.62, 0.3, 0.1)), brow=(0.45, 0.2, 0.07),
                fid=dict(ex=0.13, ey=0.158, ez=0.118, ue=0.215, iris=(0.22, 0.45, 0.2), bh=0.048, vm=-0.27, mw=0.15, nose=(0.05, 0.042, 0.045))),
    "grandpa": dict(scale=0.97, hs=1.0, skin="old", hair=("grandpa", (0.93, 0.92, 0.9)), brow=(0.95, 0.94, 0.92), stache=True, glasses=True,
                    fid=dict(ex=0.108, ey=0.13, iris=(0.35, 0.5, 0.62), bh=0.075, bt=0.045, bv=0.27, vm=-0.3, mw=0.16, nv=-0.045, nose=(0.09, 0.075, 0.085), age=1)),
    "grandma": dict(scale=0.9, hs=1.02, skin="warm", hair=("grandma", (0.84, 0.83, 0.82)), brow=(0.6, 0.58, 0.56),
                    fid=dict(ex=0.108, ey=0.13, iris=(0.38, 0.24, 0.12), bh=0.04, bt=0.025, vm=-0.26, mw=0.14, nose=(0.065, 0.055, 0.065), age=1)),
    "guard": dict(scale=1.06, hs=1.0, skin="tan", hair=("guard", (0.12, 0.08, 0.05)), brow=(0.1, 0.07, 0.05),
                  fid=dict(ex=0.105, ey=0.12, iris=(0.25, 0.16, 0.08), bh=0.065, bt=0.04, vm=-0.27, mw=0.16, nose=(0.075, 0.06, 0.07))),
    "villager_m": dict(scale=1.0, hs=1.0, skin="brown", hair=("villager_m", (0.1, 0.07, 0.05)), brow=(0.08, 0.06, 0.04), beard="short",
                       fid=dict(ex=0.108, ey=0.128, iris=(0.2, 0.12, 0.06), bh=0.06, bt=0.038, vm=-0.25, mw=0.16, nose=(0.072, 0.06, 0.068))),
    "villager_f": dict(scale=0.95, hs=1.02, skin="light", hair=("villager_f", (0.55, 0.22, 0.1)), brow=(0.42, 0.18, 0.08),
                       fid=dict(ex=0.118, ey=0.142, iris=(0.25, 0.45, 0.65), bh=0.042, bt=0.026, vm=-0.26, mw=0.145, nose=(0.058, 0.048, 0.055), lash=(0.03, 0.02, 0.02))),
    "elder": dict(scale=1.0, hs=1.0, skin="old", hair=("elder", (0.86, 0.86, 0.84)), brow=(0.88, 0.88, 0.86), beard="long", hood=True, staff=True,
                  fid=dict(ex=0.1, ey=0.115, iris=(0.5, 0.6, 0.68), bh=0.075, bt=0.045, bv=0.26, vm=-0.235, mw=0.15, nv=-0.06, nose=(0.095, 0.08, 0.09), age=1)),
}
PIV = {"Torso": (0, 0, 3), "Head": (0, 0, 4.0), "RightArm": (1.5, 0, 3.5), "LeftArm": (-1.5, 0, 3.5), "RightLeg": (0.5, 0, 2.0), "LeftLeg": (-0.5, 0, 2.0)}

class Part:
    def __init__(s, name, key): s.name, s.key = name, key; s.bm = bmesh.new(); s.slots = []
    def add(s, me, m, at=(0, 0, 0)):
        """me: mesh in char rest space (or head-local when at = neck); m: one material or a list indexed by me's material_index"""
        ms = m if isinstance(m, (list, tuple)) else [m]
        for mm in ms:
            if mm not in s.slots: s.slots.append(mm)
        remap = [s.slots.index(mm) for mm in ms]
        me.polygons.foreach_set("material_index", [remap[min(p.material_index, len(remap) - 1)] for p in me.polygons])
        if any(at): me.transform(Matrix.Translation(at))
        s.bm.from_mesh(me); bpy.data.meshes.remove(me)
    def finish(s, col, parent, ppiv):
        piv = Vector(PIV[s.key]); bmesh.ops.translate(s.bm, verts=s.bm.verts, vec=-piv)
        me = bpy.data.meshes.new(s.name); s.bm.to_mesh(me); s.bm.free()
        for m in s.slots: me.materials.append(m)
        o = bpy.data.objects.new(s.name, me); col.objects.link(o); o.parent = parent; o.location = piv - Vector(ppiv); o.rotation_mode = "XYZ"
        return o

NECK = Vector((0, 0, 4.0))
def _hair_balls(style, fid):
    B = []
    def cap(hf, hs_, hb, r=0.17, off=0.02, sp=0.1, smax=0.86, skip=None):
        s = 0.0
        while s <= smax:
            rr, z, _, _ = prof_s(s); n = max(1, round(2 * math.pi * rr / sp))
            for k in range(n):
                phi = 2 * math.pi * (k + 0.5 * (round(s * 100) % 2)) / n; fw = math.cos(phi)
                hl = hs_ + (hf - hs_) * fw ** 1.5 if fw >= 0 else hs_ + (hb - hs_) * (-fw)
                if z >= hl and not (skip and skip(phi, z)): B.append((head_pt(phi, s, off)[0], r))
            s += sp / 2.2
    def chain(p0, d, n, r0, r1, step):
        d = Vector(d).normalized()
        for i in range(n): B.append((Vector(p0) + d * step * i, r0 + (r1 - r0) * i / max(1, n - 1)))
    if style == "kid":
        cap(0.43, 0.14, -0.28, r=0.16, off=0.0)
        for k, u in enumerate((-0.38, -0.2, -0.02, 0.17, 0.35)):     # fringe clumps swept to one side
            p, n = surf(u, 0.47 + 0.02 * (k % 2), 0.07); chain(p, n * 0.4 + Vector((0.35, 0, -1)), 3, 0.15, 0.08, 0.06)
        for k in range(7):                                             # crown spikes
            phi = R(-150 + 50 * k); p, n = head_pt(phi, 0.06 + 0.06 * (k % 2), 0.0); chain(p, n * 0.25 + Vector((0.15 * math.sin(phi), -1.0, 0.12)), 7, 0.15, 0.06, 0.05)
        for sx in (-1, 1): p, n = head_pt(sx * R(85), 0.42, 0.04); chain(p, n * 0.5 + Vector((0, -0.3, -1)), 3, 0.13, 0.07, 0.07)
    elif style == "grandpa":     # bald crown, fluffy side/back fringe
        cap(9, -0.18, -0.32, r=0.15, smax=0.86, skip=lambda phi, z: z > 0.22 or abs(math.cos(phi)) > 0.62 and math.cos(phi) > 0)
        for sx in (-1, 1):
            for k in range(3): p, n = head_pt(sx * R(70 + 18 * k), 0.4, 0.06); B.append((p + n * 0.05, 0.16))
    elif style == "grandma":
        cap(0.42, 0.0, -0.3, r=0.17)
        for i in range(10):                                            # centre-parted waves
            for sx in (-1, 1): p, n = head_pt(sx * R(12 + 16 * i), 0.16 + 0.02 * (i % 2), 0.08); B.append((p, 0.13))
        bc = Vector((0, -0.48, 1.1)); [B.append((bc + Vector(d) * 0.12, 0.27)) for d in ((0, 0, 0), (1, 0, 0.5), (-1, 0, 0.5), (0, -1, 0.6), (0, 0, 1.4))]
    elif style == "guard":
        cap(9, 0.12, -0.3, r=0.13, skip=lambda phi, z: z > 0.3 or math.cos(phi) > 0.3)
    elif style == "villager_m":
        cap(0.42, 0.1, -0.28, r=0.15)
        for k in range(6): p, n = surf(-0.36 + 0.14 * k, 0.46, 0.05); B.append((p, 0.12))
    elif style == "villager_f":
        cap(0.44, -0.05, -0.35, r=0.17)
        for i in range(9):
            for sx in (-1, 1): p, n = head_pt(sx * R(10 + 17 * i), 0.15 + 0.02 * (i % 2), 0.08); B.append((p, 0.13))
        p0 = Vector((0.45, -0.35, 0.3))                                # braid over the right shoulder
        for i in range(11): B.append((p0 + Vector((0.12 + 0.05 * (i % 2) - 0.025, 0.06 * i + 0.03 * (i % 2), -0.1 * i)), 0.15 - 0.005 * i))
    return B

def _beard_balls(kind, fid):
    B = []; lo = fid["vm"] - LO_MAX - (0.1 if kind == "long" else 0.075)   # beard top stays below the protected mouth band
    for i in range(23):
        u = -0.5 + 1.0 * i / 22; v = lo - (0.03 if kind == "long" else 0.055) + 0.24 * (abs(u) / 0.5) ** 2.2
        B.append((surf(u, v, 0.03)[0], 0.13 if kind == "long" else 0.115))
    if kind == "long":
        for k in range(15):
            z = lo - 0.08 - 0.075 * k + HC; w = 0.3 * (1 - k / 17)
            for sx in (-1, -0.5, 0, 0.5, 1): B.append((Vector((sx * w, 0.6 + 0.015 * k - 0.05 * abs(sx), z)), (0.15 - 0.006 * k) * (1 - 0.2 * abs(sx))))
    else:
        for i in range(15):                                            # fill under the jaw line
            u = -0.42 + 0.84 * i / 14; B.append((surf(u, lo - 0.09 + 0.18 * (abs(u) / 0.42) ** 2.2, 0.03)[0], 0.12))
    return B, lo

def _stache_balls(fid):
    """walrus moustache: strictly between the nose and the top of the protected mouth band"""
    top_mouth = fid["vm"] + UP_MAX; B = []
    for sx in (-1, 1):
        for k in range(6):
            t = k / 5; u = sx * (0.03 + 0.2 * t); v = top_mouth + 0.05 - 0.012 * t * t
            B.append((surf(u, v, 0.04)[0], 0.068 - 0.016 * t))
    return B, top_mouth

def _face_mats(key, O, fid, skin_m, hair_col):
    sk = SKIN[O["skin"]]
    lip = tuple(0.7 * a + 0.3 * b for a, b in zip(sk, (0.85, 0.35, 0.38)))
    return [mat("cv_sclera", (0.95, 0.95, 0.93), 0.2, coat=0.6), mat("cv_iris_" + key, fid["iris"], 0.25, coat=1.0),
            mat("cv_irisd_" + key, tuple(c * 0.35 for c in fid["iris"]), 0.3, coat=1.0), mat("cv_pupil", (0.012, 0.012, 0.016), 0.15, coat=1.0),
            mat("cv_hl", (1, 1, 1), 0.2, emit=4.0), skin_m, mat("cv_lash_" + key, fid["lash"], 0.6),
            mat("cv_lidl_" + key, tuple(c * 0.78 for c in sk), 0.5, sss=0.1), cloth("cv_brow_" + key, O["brow"], "hair"),
            mat("cv_mouth", (0.17, 0.035, 0.04), 0.9), mat("cv_teeth", (0.96, 0.95, 0.9), 0.25, coat=0.3), mat("cv_tongue", (0.82, 0.34, 0.36), 0.4, coat=0.3),
            mat("cv_lip_" + key, lip, 0.4, sss=0.15), mat("cv_tear", (0.72, 0.9, 1.0), 0.03, coat=1.0, emit=0.35),
            mat("cv_blush_" + key, (0.95, 0.38, 0.4), 0.6, alpha=0.5), mat("cv_wrink_" + key, tuple(c * 0.8 for c in sk), 0.6)]

def build_character(name, outfit=None, loc=(0, 0, 0), yaw=0.0, col=None):
    """build one character; returns dict(root, parts{Torso,Head,RightArm,LeftArm,RightLeg,LeftLeg}, face, outfit)"""
    key = outfit or name.lower(); O = OUTFITS[key]; fid = dict(FID0); fid.update(O["fid"])
    col = col or bpy.context.scene.collection
    sk = SKIN[O["skin"]]; skin = mat("cv_skin_" + key, sk, 0.45, sss=0.12, spec=0.4, bump=((90, 90, 90), 0.05))
    P = {k: Part("%s_%s" % (name, k), k) for k in PIV}
    T, H, RA, LA, RL, LL = (P[k] for k in ("Torso", "Head", "RightArm", "LeftArm", "RightLeg", "LeftLeg"))
    sides = ((1, RA, RL), (-1, LA, LL))
    # ---- head (rounded Roblox cylinder) ----
    H.add(revolve([(prof_s(i / 40)[0], prof_s(i / 40)[1] + HC) for i in range(41)], 56), skin, NECK)
    T.add(tube_mesh([(0, 0, 3.86), (0, 0, 4.12)], 0.3, segs=20), skin)
    # ---- hands / sleeves / legs / boots (shared) ----
    leather = cloth("cv_leather_" + key, O.get("leather", (0.36, 0.22, 0.12)), "leather")
    dark = mat("cv_sole", (0.08, 0.06, 0.05), 0.7)
    brass = cloth("cv_brass", (0.85, 0.62, 0.3), "brass")
    for s, A, L in sides:
        x0, x1 = sorted((s * 1.0, s * 2.0))
        hand = leather if key == "guard" else skin
        A.add(rbox(x0 + 0.08, x1 - 0.08, -0.42, 0.42, 2.0, 2.66, 0.16, 2), hand)
        tx = s * 1.06 if s > 0 else -1.06
        A.add(rbox(min(tx, tx + s * 0.18) - 0.0, max(tx, tx + s * 0.18), 0.12, 0.42, 2.25, 2.55, 0.08, 1), hand)       # thumb
        lx0, lx1 = sorted((s * 0.02, s * 0.98))
        L.add(rbox(lx0 + 0.02, lx1 - 0.02, -0.53, 0.64, 0.0, 0.11, 0.045, 2), dark)                              # sole
        L.add(rbox(lx0 + 0.04, lx1 - 0.04, -0.5, 0.6, 0.06, 0.66, 0.15, 3, fold=fold_fn("pants", 5 + s)), leather)   # boot
        L.add(rbox(lx0 + 0.01, lx1 - 0.01, -0.52, 0.52, 0.58, 0.76, 0.07, 2), leather)                           # boot cuff
    # ---- outfit specifics ----
    if key == "kid":
        tun = cloth("cv_tunic_kid", (0.72, 0.17, 0.12), "wool"); trim = cloth("cv_trim_kid", (0.88, 0.66, 0.24), "wool")
        pants = cloth("cv_pants_kid", (0.42, 0.31, 0.2), "linen")
        _torso(T, tun, trim, hem=1.78); _belt(T, leather, brass)
        T.add(rbox(-0.5, 0.5, -0.53, 0.53, 3.94, 4.02, 0.035, 1), trim)
        strap = tube_mesh([(-0.95, 0.53, 3.95), (0.0, 0.57, 3.05), (0.92, 0.55, 2.3)], 0.06, (0, 1, 0), 6); T.add(strap, leather)
        T.add(rbox(0.72, 1.18, 0.38, 0.72, 1.75, 2.3, 0.08, 2), leather); T.add(rbox(0.74, 1.16, 0.62, 0.75, 2.02, 2.3, 0.05, 1), leather)
        for s, A, L in sides: _sleeve(A, s, tun, trim); _leg(L, s, pants)
        for s, A, L in sides: L.add(ell_mesh((s * 0.5, 0.5, 1.12), (0.26, 0.04, 0.2)), cloth("cv_patch_kid", (0.55, 0.42, 0.28), "linen")) if s < 0 else None
    elif key == "grandpa":
        shirt = cloth("cv_shirt_gp", (0.86, 0.8, 0.66), "linen"); vest = cloth("cv_vest_gp", (0.28, 0.33, 0.22), "wool")
        pants = cloth("cv_pants_gp", (0.36, 0.34, 0.33), "wool"); wood = cloth("cv_button", (0.45, 0.3, 0.16), "wood")
        _torso(T, shirt, shirt, hem=1.85)
        for sx in (-1, 1):
            a, b = sorted((sx * 0.13, sx * 1.05)); T.add(rbox(a, b, 0.0, 0.58, 1.75, 3.98, 0.1, 5, fold=fold_fn("shirt", 3 + sx)), vest)
            for k in range(4): T.add(ell_mesh((sx * 0.2, 0.6, 2.2 + 0.42 * k), (0.06, 0.03, 0.06)), wood)
        T.add(rbox(-1.05, 1.05, -0.58, 0.0, 1.75, 3.98, 0.1, 5), vest)
        for sx in (-1, 1): T.add(rbox(min(sx * 0.04, sx * 0.3), max(sx * 0.04, sx * 0.3), 0.5, 0.6, 3.78, 4.01, 0.035, 1), shirt)   # collar points
        for s, A, L in sides: _sleeve(A, s, shirt, shirt, rolled=True, skin=skin); _leg(L, s, pants)
    elif key == "grandma":
        dress = cloth("cv_dress_gm", (0.45, 0.2, 0.33), "wool"); shawl = cloth("cv_shawl_gm", (0.8, 0.52, 0.3), "knit")
        apron = cloth("cv_apron_gm", (0.93, 0.9, 0.82), "linen"); lace = mat("cv_lace", (0.98, 0.97, 0.95), 0.7, bump=((60, 60, 60), 0.4, "wave"))
        _torso(T, dress, dress, hem=2.0); _skirt(T, dress, 0.3)
        T.add(rbox(-0.72, 0.72, 0.58, 0.64, 0.5, 2.6, 0.05, 6, flare=(0.24, 2.15, 0.3)), apron)
        T.add(rbox(-0.74, 0.74, 0.57, 0.65, 0.42, 0.56, 0.04, 2, flare=(0.24, 2.15, 0.3)), lace)
        T.add(rbox(-1.1, 1.1, -0.6, 0.6, 3.25, 4.02, 0.2, 5, fold=fold_fn("quilt", 9)), shawl)
        T.add(ell_mesh((0, 0.66, 3.3), (0.16, 0.09, 0.13)), shawl)
        for sx in (-1, 1): T.add(tube_mesh([(sx * 0.08, 0.66, 3.25), (sx * 0.2, 0.68, 2.85), (sx * 0.18, 0.66, 2.6)], 0.07, (0, 1, 0), 8), shawl)
        for s, A, L in sides: _sleeve(A, s, dress, lace); _leg(L, s, dress)
    elif key == "guard":
        gamb = cloth("cv_gamb", (0.55, 0.47, 0.34), "linen"); steel = cloth("cv_steel", (0.72, 0.74, 0.78), "metal")
        tab = cloth("cv_tabard", (0.62, 0.1, 0.1), "wool"); gold = cloth("cv_gold", (0.9, 0.7, 0.25), "brass"); pants = cloth("cv_pants_g", (0.25, 0.22, 0.2), "wool")
        T.add(rbox(-1.0, 1.0, -0.5, 0.5, 1.7, 4.0, 0.14, 7, fold=fold_fn("quilt", 4)), gamb)
        T.add(rbox(-1.08, 1.08, -0.6, 0.6, 2.45, 4.02, 0.2, 6, bulge=lambda p: 0.1 * max(0, 1 - p.x * p.x) * max(0, min(1, (p.z - 2.4) / 0.8))), steel)
        T.add(rbox(-0.06, 0.06, 0.66, 0.76, 2.55, 3.85, 0.03, 2), steel)
        for k, z in enumerate((2.18, 1.96)): T.add(rbox(-1.1 - 0.03 * k, 1.1 + 0.03 * k, -0.62 - 0.03 * k, 0.62 + 0.03 * k, z, z + 0.3, 0.06, 2, flare=(0.06, z + 0.3, z)), steel)
        T.add(rbox(-0.5, 0.5, 0.7, 0.78, 0.95, 2.1, 0.04, 4, fold=fold_fn("skirt", 2)), tab)
        T.add(rbox(-0.53, 0.53, 0.69, 0.79, 0.92, 1.02, 0.03, 1), gold)
        T.add(ell_mesh((0, 0.82, 1.55), (0.2, 0.03, 0.22)), gold)
        _belt(T, leather, brass, z=2.3, w=1.16, y=0.66)
        for k in range(9): T.add(ell_mesh((-0.9 + 0.225 * k, 0.69 if abs(-0.9 + 0.225 * k) < 0.8 else 0.6, 3.92), (0.035,) * 3), steel)
        for s, A, L in sides:
            x0, x1 = sorted((s * 0.95, s * 2.08))
            _sleeve(A, s, gamb, gamb, fold="quilt")
            A.add(rbox(x0, x1, -0.6, 0.6, 3.5, 4.18, 0.22, 4, bulge=None), steel)
            A.add(rbox(x0 + 0.04, x1 - 0.04, -0.57, 0.57, 3.22, 3.56, 0.12, 2), steel)
            A.add(rbox(x0 + 0.06, x1 - 0.06, -0.52, 0.52, 2.6, 3.0, 0.12, 2), steel)
            _leg(L, s, pants)
            lx0, lx1 = sorted((s * 0.08, s * 0.92))
            L.add(rbox(lx0, lx1, 0.25, 0.6, 0.62, 1.55, 0.12, 3), steel); L.add(ell_mesh((s * 0.5, 0.58, 1.1), (0.24, 0.08, 0.16)), steel)
    elif key == "villager_m":
        shirt = cloth("cv_shirt_vm", (0.8, 0.72, 0.56), "linen"); pants = cloth("cv_pants_vm", (0.3, 0.35, 0.44), "wool")
        apr = cloth("cv_apron_vm", (0.42, 0.26, 0.14), "leather"); rope = cloth("cv_rope", (0.72, 0.6, 0.38), "rope")
        _torso(T, shirt, shirt, hem=1.8)
        T.add(rbox(-0.82, 0.82, 0.5, 0.6, 1.05, 3.6, 0.06, 6, fold=fold_fn("skirt", 6)), apr)
        T.add(rbox(-0.3, 0.3, 0.58, 0.64, 2.55, 2.95, 0.04, 2), apr)
        for sx in (-1, 1): T.add(tube_mesh([(sx * 0.7, 0.57, 3.6), (sx * 0.62, 0.55, 3.95), (sx * 0.4, 0.0, 4.06), (sx * 0.5, -0.52, 3.7), (sx * 0.95, -0.53, 2.3)], 0.045, (0, 0, 1), 6), leather)
        ring = [(1.07 * math.cos(a), 0.6 * math.sin(a) + (0.02 if math.sin(a) > 0 else 0), 2.2) for a in [2 * math.pi * k / 40 for k in range(41)]]
        T.add(tube_mesh(ring, 0.05, (0, 0, 1), 8, cap=False), rope)
        T.add(tube_mesh([(0.35, 0.62, 2.2), (0.42, 0.66, 1.85), (0.38, 0.66, 1.55)], 0.045, (0, 1, 0), 8), rope)
        for s, A, L in sides: _sleeve(A, s, shirt, shirt, rolled=True, skin=skin); _leg(L, s, pants)
    elif key == "villager_f":
        dress = cloth("cv_dress_vf", (0.22, 0.38, 0.6), "wool"); blouse = cloth("cv_blouse", (0.93, 0.91, 0.86), "linen")
        bod = cloth("cv_bodice", (0.3, 0.18, 0.1), "leather"); apron = cloth("cv_apron_vf", (0.9, 0.86, 0.74), "linen"); lace = cloth("cv_lace_vf", (0.95, 0.85, 0.6), "rope")
        _torso(T, blouse, blouse, hem=2.0); _skirt(T, dress, 0.32)
        T.add(rbox(-1.05, 1.05, -0.56, 0.56, 2.1, 3.45, 0.12, 5), bod)
        for k in range(5):
            z = 2.25 + 0.24 * k
            for sx in (-1, 1): T.add(tube_mesh([(sx * 0.14, 0.58, z), (-sx * 0.14, 0.58, z + 0.24)], 0.022, (0, 1, 0), 6), lace)
        T.add(rbox(-0.68, 0.68, 0.6, 0.66, 0.5, 2.15, 0.05, 6, flare=(0.24, 2.15, 0.32), fold=fold_fn("skirt", 8)), apron)
        for s, A, L in sides: _sleeve(A, s, blouse, blouse, puff=True); _leg(L, s, dress)
    elif key == "elder":
        robe = cloth("cv_robe", (0.2, 0.23, 0.21), "wool"); trim = cloth("cv_trim_el", (0.62, 0.48, 0.22), "brass")
        rope = cloth("cv_rope_el", (0.6, 0.5, 0.34), "rope")
        T.add(rbox(-1.02, 1.02, -0.52, 0.52, 1.8, 4.0, 0.14, 7, fold=fold_fn("robe", 3)), robe); _skirt(T, robe, 0.1, kind="robe", seed=12)
        ring = [(1.08 * math.cos(a), 0.6 * math.sin(a), 2.2 + 0.03 * math.sin(3 * a)) for a in [2 * math.pi * k / 40 for k in range(41)]]
        T.add(tube_mesh(ring, 0.055, (0, 0, 1), 8, cap=False), rope)
        for sx in (-1, 1): T.add(tube_mesh([(sx * 0.3, 0.62, 2.2), (sx * 0.34, 0.68, 1.7), (sx * 0.3, 0.68, 1.3)], 0.045, (0, 1, 0), 8), rope); T.add(ell_mesh((sx * 0.3, 0.68, 1.26), (0.07, 0.07, 0.11)), rope)
        T.add(rbox(-0.08, 0.08, 0.52, 0.58, 0.1, 4.0, 0.03, 3, flare=(0.24, 2.15, 0.1)), trim)
        for s, A, L in sides: _sleeve(A, s, robe, trim, bell=True); _leg(L, s, robe)
    # ---- head: hair / hats / facial hair / glasses ----
    hair_m = cloth("cv_hair_" + key, O["hair"][1], "hair")
    hb = _hair_balls(O["hair"][0], fid)
    if hb: H.add(metaball_mesh(key + "hair", hb), hair_m, NECK)
    _ok, (lo_b, up_b) = audit(fid); lo_b -= 0.01; up_b += 0.01          # measured worst mouth extent (all expression x viseme sums) + clearance
    assert _ok, ("mouth band audit failed", key)
    if O.get("stache"):
        sb, _ = _stache_balls(fid); me = metaball_mesh(key + "stache", sb, 0.016)
        zmin = min((v.co.z - HC for v in me.vertices if abs(v.co.x) < 0.3), default=9); assert zmin >= up_b, ("moustache enters mouth band", zmin, up_b)
        H.add(me, hair_m, NECK)
    if O.get("beard"):
        bb, _ = _beard_balls(O["beard"], fid); me = metaball_mesh(key + "beard", bb, 0.024)
        zmax = max((v.co.z - HC for v in me.vertices if abs(v.co.x) < 0.3 and v.co.y > 0.3), default=-9); assert zmax <= lo_b, ("beard enters mouth band", zmax, lo_b)
        H.add(me, cloth("cv_beard_" + key, O["brow"], "hair"), NECK)
    if key == "guard": _helmet(H)
    if O.get("hood"): _hood(H, cloth("cv_hood", (0.17, 0.2, 0.18), "wool"), cloth("cv_trim_el", (0.62, 0.48, 0.22), "brass"))
    if O.get("glasses"): _glasses(H, fid, cloth("cv_brass", (0.85, 0.62, 0.3), "brass"))
    if O.get("staff"):
        RA.add(tube_mesh([(1.5, 0.5, -0.4), (1.52, 0.5, 2.3), (1.47, 0.5, 4.6), (1.5, 0.5, 5.4)], lambda i: 0.075 - 0.005 * i, (1, 0, 0), 10), cloth("cv_staff", (0.4, 0.26, 0.14), "wood"))
        RA.add(ell_mesh((1.5, 0.5, 5.62), (0.16, 0.16, 0.26)), mat("cv_gem", (0.35, 0.8, 1.0), 0.05, emit=2.0, coat=1.0))
        RA.add(tube_mesh([(1.5, 0.5, 2.15), (1.5, 0.5, 2.6)], 0.11, (1, 0, 0), 10), leather)
    # ---- objects ----
    root = bpy.data.objects.new(name, None); col.objects.link(root); root.location = loc; root.rotation_euler = (0, 0, R(yaw)); root.scale = (O["scale"],) * 3
    root.empty_display_size = 1.0
    to = T.finish(col, root, (0, 0, 0)); parts = {"Torso": to}
    for k in ("Head", "RightArm", "LeftArm", "RightLeg", "LeftLeg"): parts[k] = P[k].finish(col, to, PIV["Torso"])
    parts["Head"].scale = (O["hs"],) * 3
    fm = _face_mats(key, O, fid, skin, O["hair"][1])
    face = face_mesh(name + "_Face", fid, fm); col.objects.link(face); face.parent = parts["Head"]
    CHARS[name] = dict(root=root, parts=parts, face=face, outfit=key, fid=fid)
    root["cv2"] = name
    return CHARS[name]

def _torso(T, m, trim, hem=1.8):
    T.add(rbox(-1.0, 1.0, -0.5, 0.5, hem + 0.1, 4.0, 0.15, 7, fold=fold_fn("shirt", 1)), m)
    T.add(rbox(-1.04, 1.04, -0.54, 0.54, hem, hem + 0.2, 0.07, 3, flare=(0.05, hem + 0.2, hem)), trim)
def _belt(T, leather, brass, z=2.08, w=1.05, y=0.55):
    T.add(rbox(-w, w, -y, y, z, z + 0.22, 0.05, 4), leather)
    for a, b, c, d in ((-0.15, 0.15, z - 0.02, z + 0.02), (-0.15, 0.15, z + 0.2, z + 0.24), (-0.15, -0.11, z - 0.02, z + 0.24), (0.11, 0.15, z - 0.02, z + 0.24)):
        T.add(rbox(a, b, y, y + 0.06, c, d, 0.012, 0), brass)
    T.add(rbox(-0.015, 0.015, y + 0.02, y + 0.07, z, z + 0.22, 0.008, 0), brass)
def _sleeve(A, s, m, trim, rolled=False, skin=None, puff=False, bell=False, fold="sleeve"):
    x0, x1 = sorted((s * 1.0, s * 2.0))
    if rolled:
        A.add(rbox(x0, x1, -0.5, 0.5, 3.12, 4.0, 0.15, 4, fold=fold_fn("sleeve", 2 + s)), m)
        A.add(rbox(x0 - 0.04, x1 + 0.04, -0.54, 0.54, 3.0, 3.22, 0.09, 2, fold=fold_fn("quilt", 3)), trim)
        A.add(rbox(x0 + 0.06, x1 - 0.06, -0.44, 0.44, 2.55, 3.1, 0.15, 2), skin)
        return
    if bell:
        A.add(rbox(x0 + 0.02, x1 - 0.02, -0.5, 0.5, 2.5, 4.0, 0.15, 5, flare=None, fold=fold_fn("sleeve", 2 + s)), m)
        A.add(rbox(x0 - 0.12, x1 + 0.12, -0.62, 0.62, 2.35, 3.0, 0.12, 4, fold=fold_fn("skirt", 4 + s)), m)
        A.add(rbox(x0 - 0.14, x1 + 0.14, -0.64, 0.64, 2.3, 2.42, 0.05, 2), trim); return
    if puff:
        A.add(rbox(x0 - 0.05, x1 + 0.05, -0.56, 0.56, 3.2, 4.02, 0.3, 4, fold=fold_fn("quilt", 7)), m)
        A.add(rbox(x0 + 0.02, x1 - 0.02, -0.5, 0.5, 2.62, 3.3, 0.14, 4, fold=fold_fn("sleeve", 5)), m)
    else:
        A.add(rbox(x0, x1, -0.5, 0.5, 2.62, 4.0, 0.15, 5, fold=fold_fn(fold, 2 + s)), m)
    A.add(rbox(x0 - 0.03, x1 + 0.03, -0.53, 0.53, 2.56, 2.72, 0.07, 2), trim)
def _leg(L, s, m):
    x0, x1 = sorted((s * 0.0, s * 1.0))
    L.add(rbox(x0 + 0.02, x1 - 0.02, -0.49, 0.49, 0.6, 2.0, 0.13, 5, fold=fold_fn("pants", 3 + s)), m)
def _skirt(T, m, zb, kind="skirt", seed=5):
    T.add(rbox(-1.05, 1.05, -0.56, 0.56, zb, 2.2, 0.16, 8, flare=(0.24, 2.15, zb), fold=fold_fn(kind, seed)), m)
def _helmet(H):
    steel = cloth("cv_steel", (0.72, 0.74, 0.78), "metal"); dome = []
    for i in range(18):
        r, z, nr, nz = prof_s(i / 17 * 0.5)
        if z + HC < 0.98 and i: break
        dome.append((r + nr * 0.075 + 0.01, z + nz * 0.075 + HC))
    zr = dome[-1][1]
    prof = dome + [(0.76, zr - 0.04), (0.86, zr - 0.09), (0.9, zr - 0.13), (0.85, zr - 0.11), (0.73, zr - 0.06)]
    H.add(revolve(prof, 56), steel, NECK)
    H.add(tube_mesh([(0.89 * math.cos(a), 0.89 * math.sin(a), zr - 0.12 + HH * 0 + 4.0) for a in [2 * math.pi * k / 56 for k in range(57)]], 0.03, (0, 0, 1), 8, cap=False), steel)
    H.add(tube_mesh([(0.72 * math.cos(a), 0.72 * math.sin(a), zr + 0.06 + 4.0) for a in [2 * math.pi * k / 56 for k in range(57)]], 0.04, (0, 0, 1), 8, cap=False), steel)
    crest = [(0, 0.62 * math.cos(a), 4.0 + HC + 0.62 * math.sin(a) * 0.95 + 0.08) for a in [R(20 + 140 * k / 16) for k in range(17)]]
    H.add(tube_mesh(crest, 0.04, (0, 0, 1), 8), steel)
    for k in range(16): a = 2 * math.pi * k / 16; H.add(ell_mesh((0.74 * math.cos(a), 0.74 * math.sin(a), zr + 0.06 + 4.0), (0.035,) * 3, 8, 6), steel)
def _hood(H, wool, trim):
    pr = [(0.0, 0.74), (0.3, 0.74), (0.6, 0.66), (0.74, 0.5), (0.79, 0.25), (0.8, 0.0), (0.8, -0.3), (0.82, -0.55), (0.98, -0.76), (1.2, -0.92), (1.3, -0.98)]
    zs = [p[1] for p in pr]; rows = []
    for i in range(len(pr) - 1):
        for k in range(4): t = k / 4; rows.append((pr[i][0] + (pr[i + 1][0] - pr[i][0]) * t, pr[i][1] + (pr[i + 1][1] - pr[i][1]) * t))
    rows.append(pr[-1])
    zc, zr, ph = -0.06, 0.57, R(64)
    def po(z):
        z -= HC
        if z >= zc: return ph * math.sqrt(max(0.0, 1 - ((z - zc) / zr) ** 2))
        return ph
    H.add(revolve([(r, z + HC) for r, z in rows], 64, po), wool, NECK)
    def rz(z):
        for (r0, z0), (r1, z1) in zip(rows, rows[1:]):
            if z1 <= z <= z0: return r0 + (r1 - r0) * (z0 - z) / max(1e-6, z0 - z1)
        return rows[-1][0]
    edge = []
    for k in range(41):
        a = math.pi * k / 40
        if k == 0 or k == 40: pass
        z = zc + zr * math.sin(a); phi = ph * math.cos(a); edge.append((phi, z))
    path = [(-ph, z) for z in [-0.98 + (zc + 0.98) * k / 6 for k in range(6)]] + [(-p, z) for p, z in edge] + [(ph, z) for z in [zc - (zc + 0.98) * k / 6 for k in range(1, 7)]]
    pts = [(rz(z) * math.sin(p), rz(z) * math.cos(p), z + HC + 4.0) for p, z in path]
    H.add(tube_mesh(pts, 0.045, (0, 1, 0.3), 8), trim)
def _glasses(H, fid, brass):
    for s in (1, -1):
        c, n = surf(s * fid["ue"], fid["ve"], 0.075); a = Vector((0, 0, 1)).cross(n).normalized()
        ring = [c + a * 0.16 * math.cos(t) + Vector((0, 0, 1)) * 0.14 * math.sin(t) for t in [2 * math.pi * k / 32 for k in range(33)]]
        H.add(tube_mesh([p + NECK for p in ring], 0.014, n, 6, cap=False), brass)
        o = c + a * 0.16 * (1 if (a.x * s) > 0 else -1)
        H.add(tube_mesh([p + NECK for p in (o, surf(s * 0.62, fid["ve"] + 0.02, 0.03)[0], Vector((s * 0.66, -0.2, fid["ve"] + HC - 0.05)))], 0.014, (0, 0, 1), 6), brass)
    l, _ = surf(-fid["ue"] + 0.16, fid["ve"] + 0.02, 0.075); r, _ = surf(fid["ue"] - 0.16, fid["ve"] + 0.02, 0.075)
    H.add(tube_mesh([p + NECK for p in (l, (l + r) / 2 + Vector((0, 0.025, 0.04)), r)], 0.014, (0, 0, 1), 6), brass)

# ---------------- runtime API ----------------
def _face(ch):
    if isinstance(ch, dict): return ch["face"]
    if isinstance(ch, str): return CHARS[ch]["face"]
    if ch.type == "MESH" and ch.data.shape_keys and "x_happy" in ch.data.shape_keys.key_blocks: return ch
    nm = ch.get("cv2") if hasattr(ch, "get") else None
    if nm: return CHARS[nm]["face"]
    o = ch
    while o is not None:
        for c in o.children_recursive:
            if c.type == "MESH" and c.data.shape_keys and "x_happy" in c.data.shape_keys.key_blocks: return c
        o = o.parent
    raise KeyError("no chars_v2 face under %s" % ch)

def _setk(face, pre, name, weight, frame, exclusive):
    kb = face.data.shape_keys.key_blocks
    for k in kb:
        if not k.name.startswith(pre): continue
        if k.name == pre + str(name): k.value = weight
        elif exclusive: k.value = 0.0
        else: continue
        if frame is not None: k.keyframe_insert("value", frame=frame)

def set_expression(ch, name, weight=1.0, frame=None, exclusive=True):
    """ch: build_character dict / root / any part / face / name. 'neutral' clears all expression keys."""
    assert name in EXPRESSIONS, name
    _setk(_face(ch), "x_", name, weight if name != "neutral" else 0.0, frame, exclusive)

def set_viseme(ch, name, weight=1.0, frame=None):
    """closed | open | o | ee ; None = mouth rest. Adds on top of the expression (mouth stays inside the protected band)."""
    assert name is None or name in VISEMES, name
    _setk(_face(ch), "v_", name, weight, frame, True)

def blink(ch, weight=1.0, frame=None):
    k = _face(ch).data.shape_keys.key_blocks["blink"]; k.value = weight
    if frame is not None: k.keyframe_insert("value", frame=frame)

def pose(ch, **rot):
    """Torso/Head/RightArm/LeftArm/RightLeg/LeftLeg (or head/RA/LA/RL/LL) = (rx, ry, rz) degrees about the R6 joint"""
    al = {"head": "Head", "RA": "RightArm", "LA": "LeftArm", "RL": "RightLeg", "LL": "LeftLeg", "torso": "Torso"}
    for k, v in rot.items(): CHARS[ch if isinstance(ch, str) else _name(ch)]["parts"][al.get(k, k)].rotation_euler = [R(a) for a in v]
def _name(ch): return ch["root"].name if isinstance(ch, dict) else ch.get("cv2")

# ---------------- demo / contact sheets ----------------
def _scene_setup(res):
    sc = bpy.context.scene
    for o in list(bpy.data.objects): bpy.data.objects.remove(o)
    try: sc.render.engine = "BLENDER_EEVEE_NEXT"
    except TypeError: sc.render.engine = "BLENDER_EEVEE"
    sc.eevee.taa_render_samples = 32
    sc.render.resolution_x, sc.render.resolution_y = res; sc.render.resolution_percentage = 100
    sc.render.image_settings.file_format = "PNG"; sc.render.film_transparent = False
    sc.view_settings.view_transform = "AgX"
    for lk in ("AgX - Punchy", "Punchy", "AgX - Medium High Contrast"):
        try: sc.view_settings.look = lk; break
        except Exception: pass
    w = bpy.data.worlds.new("cvw"); w.use_nodes = True; bg = w.node_tree.nodes["Background"]
    bg.inputs[0].default_value = (0.36, 0.42, 0.5, 1); bg.inputs[1].default_value = 0.55; sc.world = w
    cd = bpy.data.cameras.new("cvcam"); cam = bpy.data.objects.new("cvcam", cd); sc.collection.objects.link(cam); sc.camera = cam
    L = {}
    for nm, e, sz, colr in (("key", 1.0, 1.0, (1.0, 0.93, 0.85)), ("fill", 0.3, 1.6, (0.8, 0.88, 1.0)), ("rim", 1.6, 0.8, (1.0, 0.95, 0.9))):
        ld = bpy.data.lights.new("cv_" + nm, "AREA"); ld.size = sz; ld.color = colr; lo = bpy.data.objects.new("cv_" + nm, ld); sc.collection.objects.link(lo); L[nm] = (lo, e)
    fl = bpy.data.objects.new("cv_floor", bpy.data.meshes.new("fl")); fl.data.from_pydata([(-200, -200, 0), (200, -200, 0), (200, 200, 0), (-200, 200, 0)], [], [(0, 1, 2, 3)])
    fl.data.materials.append(mat("cv_floor", (0.4, 0.44, 0.48), 0.8)); sc.collection.objects.link(fl)
    return sc, cam, L

def _aim(o, target):
    o.rotation_euler = (Vector(target) - o.location).to_track_quat("-Z", "Y").to_euler()

def _shot(sc, cam, L, target, dist, lens=85, vdir=(0.22, 1.0, 0.1), k=1.0):
    t = Vector(target); d = Vector(vdir).normalized(); cam.data.lens = lens; cam.location = t + d * dist; _aim(cam, t)
    for nm, off in (("key", (-0.9, 1.1, 0.8)), ("fill", (1.2, 0.8, 0.0)), ("rim", (0.5, -1.3, 0.9))):
        lo, e = L[nm]; lo.location = t + Vector(off) * 2.6 * k; lo.data.size = (1.0 if nm != "fill" else 1.8) * k; lo.data.energy = e * 160 * k * k; _aim(lo, t)

def _render(sc, path):
    sc.render.filepath = path; bpy.ops.render.render(write_still=True)

def _head_c(ch):
    h = ch["parts"]["Head"]; bpy.context.view_layer.update(); return h.matrix_world @ Vector((0, 0, HC))

def demo(quick=False):
    sc, cam, L = _scene_setup((360, 360))
    os.makedirs(OUT, exist_ok=True); tiles = os.path.join(OUT, "_tiles"); os.makedirs(tiles, exist_ok=True)
    order = ["kid", "grandpa", "grandma", "guard", "villager_m", "villager_f", "elder"]
    names = {"kid": "Tom", "grandpa": "Grandpa", "grandma": "Grandma", "guard": "Guard", "villager_m": "Bram", "villager_f": "Elsa", "elder": "Elder"}
    chars = {}
    for i, k in enumerate(order):
        chars[k] = build_character(names[k], k, loc=(i * 40.0, 0, 0))
        print("built", k, "audit", audit(chars[k]["fid"], True))
    for _ in range(2): _shot(sc, cam, L, _head_c(chars["kid"]), 4.0); _render(sc, os.path.join(tiles, "_warm.png"))   # 5.2 2nd-render warm-up
    if quick: order = ["kid", "grandpa"]
    for k in order:
        ch = chars[k]; hc = _head_c(ch); dist = 1.4 * 1.45 * ch["root"].scale[0] * OUTFITS[k]["hs"] / 0.4236 * 1.25
        seq = [(e, None) for e in EXPRESSIONS] + [("neutral", "open"), ("happy", "ee")]
        if quick: seq = [("neutral", None), ("shocked", None), ("tearful", None), ("shocked", "open")]
        for j, (e, v) in enumerate(seq):
            set_expression(ch, e); set_viseme(ch, v)
            _shot(sc, cam, L, hc, dist); _render(sc, os.path.join(tiles, "%s_%02d.png" % (k, j)))
        set_expression(ch, "neutral"); set_viseme(ch, None)
    # close-ups 720
    sc.render.resolution_x = sc.render.resolution_y = 720
    for k, e, v in (("grandpa", "sad", None), ("grandpa", "tearful", None), ("kid", "shocked", None), ("grandpa", "shocked", "open"), ("elder", "shocked", "open")):
        ch = chars[k]; set_expression(ch, e); set_viseme(ch, v); hc = _head_c(ch)
        _shot(sc, cam, L, hc, 1.4 * 1.3 * ch["root"].scale[0] * OUTFITS[k]["hs"] / 0.4236 * 1.15)
        _render(sc, os.path.join(OUT, "closeup_%s_%s%s.png" % (k, e, "_" + v if v else ""))); set_expression(ch, "neutral"); set_viseme(ch, None)
    # lineup 1280x720
    sc.render.resolution_x, sc.render.resolution_y = 1280, 720
    xs = [-9.0, -6.0, -3.0, 0.0, 3.0, 6.0, 9.0]; exprs = ["determined", "happy", "worried", "angry", "awe", "happy", "neutral"]
    for i, k in enumerate(["kid", "grandpa", "grandma", "guard", "villager_m", "villager_f", "elder"]):
        ch = chars[k]; ch["root"].location = (xs[i], 0, 0); set_expression(ch, exprs[i])
    pose(chars["grandpa"], head=(8, 0, 0)); pose(chars["kid"], RA=(0, -14, 0), LA=(0, 14, 0)); pose(chars["elder"], head=(6, 0, -8))
    _shot(sc, cam, L, (0, 0, 3.0), 25, lens=40, vdir=(0.0, 1.0, 0.16), k=5)
    _render(sc, os.path.join(OUT, "lineup.png"))
    return tiles

if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    mode = a[0] if a else "demo"
    if mode == "audit":
        bad = [k for k in OUTFITS if not audit(dict(FID0, **OUTFITS[k]["fid"]), True)[0]]
        assert not bad, bad; print("AUDIT OK")
    else:
        bad = [k for k in OUTFITS if not audit(dict(FID0, **OUTFITS[k]["fid"]))[0]]
        assert not bad, ("mouth band audit failed", bad)
        demo(quick=(mode == "quick"))

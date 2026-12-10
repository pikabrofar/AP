"""simplekit.py - simple-shape AP Bio cast: pac-man enzyme (disc with a wedge mouth = active site), pie-slice substrate/inhibitor
(tip fits the wedge), round pellets (products, spiky = noncompetitive inhibitor). Faces = chars_v2 modeled faces (all expression +
viseme shape keys); on flat fronts the face is unrolled from its cylinder (arc length -> x, radial offset -> y), on spheres it is
mapped onto the sphere. Run: blender -b --factory-startup --python simplekit.py -- simple out.png
"""
import bpy, bmesh, math, os, sys
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import chars_v2 as CV, molkit as MK
R = math.radians; HC = CV.HC; HR = CV.HR

def _setco(face, fn):
    for kb in face.data.shape_keys.key_blocks:
        co = [0.0] * (3 * len(kb.data)); kb.data.foreach_get("co", co)
        for i in range(0, len(co), 3): co[i:i + 3] = fn(co[i], co[i + 1], co[i + 2])
        kb.data.foreach_set("co", co)
    co = [0.0] * (3 * len(face.data.vertices)); face.data.shape_keys.key_blocks[0].data.foreach_get("co", co)
    face.data.vertices.foreach_set("co", co)

def unroll(face, at, k=1.0):
    ax, ay, az = at
    def fn(x, y, z):
        return [ax + k * HR * math.atan2(x, y), ay + k * (math.hypot(x, y) - HR), az + k * (z - HC)]
    _setco(face, fn)

def onto_sphere(face):
    def fn(x, y, z):
        s = math.sqrt(max(HR * HR - (z - HC) ** 2, 0.0)) / HR
        return [x * s, y * s, z]
    _setco(face, fn)

def pie_mesh(Rr, a0, a1, depth, segs=96):
    """disc sector in XZ (angle from +Z toward +X, degrees), extruded along Y, front at +depth/2, apex at the origin"""
    n = max(3, int(segs * (a1 - a0) / 360.0))
    ring = [(Rr * math.sin(R(a0 + (a1 - a0) * i / n)), Rr * math.cos(R(a0 + (a1 - a0) * i / n))) for i in range(n + 1)]
    ring = [(0.0, 0.0)] + ring
    m = len(ring); h = depth / 2
    V = [(x, h, z) for x, z in ring] + [(x, -h, z) for x, z in ring]
    F = [tuple(range(m)), tuple(range(m, 2 * m))[::-1]] + [(i, (i + 1) % m, m + (i + 1) % m, m + i) for i in range(m)]
    me = bpy.data.meshes.new("pie"); me.from_pydata(V, [], F)
    b = bmesh.new(); b.from_mesh(me); bmesh.ops.recalc_face_normals(b, faces=b.faces); b.to_mesh(me); b.free()
    for p in me.polygons: p.use_smooth = len(p.vertices) == 4 and abs(p.normal.y) < 0.5
    return me

def _bevel(o, w=0.07):
    b = o.modifiers.new("bev", "BEVEL"); b.width = w; b.segments = 5; b.limit_method = "ANGLE"; b.angle_limit = R(30)
    try: b.harden_normals = True
    except Exception: pass

def _root(name, loc, yaw, size, coll):
    root = bpy.data.objects.new(name, None); coll.objects.link(root); root.location = loc; root.rotation_euler = (0, 0, R(yaw)); root.scale = (size,) * 3
    return root

def _face(name, col, iris, parent, coll):
    face = CV.face_mesh(name + "_Face", MK.FID, MK.face_mats(name, col, iris)); coll.objects.link(face); face.parent = parent; return face

def _reg(m):
    CV.CHARS[m["name"]] = dict(root=m["root"], parts=m["parts"], face=m["face"], outfit=None, fid=MK.FID); m["root"]["cv2"] = m["name"]; return m

GAP = (-1.0, 51.0)   # mouth (active site), degrees from +Z toward +X (local); jaw 51..143 rotates about the disc centre; body 143..359
RD, DEPTH = 0.85, 0.75
def pac(name, col, size, loc=(0, 0, 0), yaw=180, iris=(0.95, 0.7, 0.15), coll=None):
    coll = coll or bpy.context.scene.collection
    root = _root(name, loc, yaw, size, coll); sk = MK.skin(name, col)
    body = MK._obj(name + "_body", pie_mesh(RD, 143, 359, DEPTH), sk, root, coll); body.location = (0, 0, RD); _bevel(body)
    jaw = MK._obj(name + "_jaw", pie_mesh(RD, 51, 143, DEPTH), sk, body, coll); _bevel(jaw)
    face = _face(name, col, iris, body, coll); unroll(face, (-0.36, DEPTH / 2 + 0.004, -0.2), 1.0)
    site = MK._obj(name + "_site", pie_mesh(0.2, GAP[0] + 3, GAP[1] - 3, DEPTH * 0.6), CV.mat("mk_site", (1.0, 0.65, 0.1), 0.3, emit=2.5), body, coll)
    ring = CV.tube_mesh([(-RD - 0.01, 0.16 * math.cos(a), -0.1 + 0.16 * math.sin(a)) for a in [2 * math.pi * k / 24 for k in range(25)]], 0.035, (1, 0, 0), 8, cap=False)
    allo = MK._obj(name + "_allo", ring, CV.mat("mk_allo", (1.0, 0.35, 0.75), 0.3, emit=2.5), body, coll)
    dk = MK.skin(name + "a", tuple(0.8 * c for c in col))
    arms = {s: MK._ell("%s_arm%s" % (name, s), (sx * (RD + 0.1), 0.05, -0.42), (0.15, 0.15, 0.24), dk, body, coll,
                       piv=(sx * (RD - 0.05), 0.05, -0.25), rot=(0, sx * -12, 0)) for s, sx in (("R", 1), ("L", -1))}
    return _reg(dict(root=root, body=body, face=face, arms=arms, parts=dict(body=body, jaw=jaw, site=site, allo=allo), name=name))

def slice_(name, col, size, loc=(0, 0, 0), yaw=180, iris=(0.1, 0.25, 0.6), coll=None, half=21.0, Rs=1.0, depth=0.5):
    """pie slice: tip at the origin, crust arc on top (+Z); tip-first it fits the pac-man mouth"""
    coll = coll or bpy.context.scene.collection
    root = _root(name, loc, yaw, size, coll)
    body = MK._obj(name + "_body", pie_mesh(Rs, -half, half, depth), MK.skin(name, col), root, coll); _bevel(body, 0.04)
    arc = [(Rs * 0.97 * math.sin(R(a)), 0, Rs * 0.97 * math.cos(R(a))) for a in range(int(-half), int(half) + 1, 3)]
    crust = MK._obj(name + "_crust", CV.tube_mesh(arc, depth * 0.5, (0, 1, 0), 16), MK.skin(name + "c", tuple(min(1.0, 0.6 + 0.5 * c) for c in col)), body, coll)
    face = _face(name, col, iris, body, coll); unroll(face, (0.0, depth / 2 + 0.004, Rs * 0.6), 0.34)
    return _reg(dict(root=root, body=body, face=face, arms={}, parts=dict(body=body), name=name))

def pellet(name, col, size, loc=(0, 0, 0), yaw=180, iris=(0.1, 0.25, 0.6), coll=None, spikes=0):
    coll = coll or bpy.context.scene.collection
    root = _root(name, loc, yaw, size, coll)
    me = CV.ell_mesh(Vector((0, 0, HC)), (HR, HR, HR), 48, 32); me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    body = MK._obj(name + "_body", me, MK.skin(name, col), root, coll)
    face = _face(name, col, iris, body, coll); onto_sphere(face)
    if spikes:
        spk = CV.mat("mk_spike_" + name, tuple(0.6 * c for c in col), 0.35, coat=0.5)
        for k in range(spikes):
            a = R(-100 + 200 * k / (spikes - 1)); d = Vector((math.sin(a), -0.3, math.cos(a))).normalized()
            base = Vector((0, 0, HC)) + d * 0.56
            MK._obj("%s_spk%d" % (name, k), CV.tube_mesh([tuple(base), tuple(base + d * 0.3)], lambda i: 0.1 * (1 - i), (0, 1, 0), 10), spk, body, coll)
    return _reg(dict(root=root, body=body, face=face, arms={}, parts=dict(body=body), name=name))

ENZ = (0.1, 0.32, 1.0); SUB = (0.25, 0.85, 0.3); INH = (0.95, 0.2, 0.15); SNEAK = (0.7, 0.2, 0.9); PROD = ((1.0, 0.8, 0.15), (0.25, 0.85, 0.3))
SUB_SIZE = 1.5; DOCK_ROT = 25.0   # slice rotation (deg about local Y) that lines it up with the mouth

def lineup(out):
    sc, cam, L = CV._scene_setup((1080, 1080))
    e = pac("Enzo", ENZ, 2.3); CV.set_expression(e, "happy")
    s = slice_("Sub", SUB, SUB_SIZE, (0, 0, RD * 2.3)); s["root"].rotation_euler = (0, R(DOCK_ROT), R(180)); CV.set_expression(s, "happy")
    i = slice_("Inh", INH, SUB_SIZE, (-4.4, 0, 0)); CV.set_expression(i, "determined")
    p1 = pellet("P1", PROD[0], 0.6, (4.0, 0, 0)); CV.set_expression(p1, "happy")
    p2 = pellet("P2", PROD[1], 0.6, (5.0, 0, 0)); CV.set_expression(p2, "awe")
    n = pellet("Sneak", SNEAK, 0.8, (6.6, 0, 0), spikes=9); CV.set_expression(n, "determined")
    CV._shot(sc, cam, L, (1.2, 0, 1.9), 26, lens=40, vdir=(0, -1, 0.12), k=5)
    for _ in range(2): CV._render(sc, out + ".warm.png")
    os.remove(out + ".warm.png"); CV._render(sc, out); print("SIMPLE OK", out)

if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if a and a[0] == "simple": lineup(os.path.abspath(a[1]))

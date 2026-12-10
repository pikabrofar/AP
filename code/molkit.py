"""molkit.py - molecule/organelle characters with the chars_v2 modeled face (eyes+lids, brows, lipped mouth, visemes, blink).
Body = the chars_v2 head surface (face sits exactly on it) domed into a gumdrop blob, glossy candy material, stub arms.
API: m = mol(name, col, size, loc, yaw, kind)  -> dict(root, body, face, arms{L,R}, parts{...}); CV.set_expression(m, "happy"); CV.set_viseme(m, "open"); CV.blink(m)
kinds: "plain", "enzyme" (jaw lobes = active site on top, allosteric socket on its left side), "spiky" (noncompetitive inhibitor)
Run: blender -b --factory-startup --python molkit.py -- lineup out.png
"""
import bpy, math, os, sys
from mathutils import Vector, Matrix, Euler
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import chars_v2 as CV
R = math.radians
HC = CV.HC
FID = dict(CV.FID0, ex=0.135, ey=0.165, ez=0.12, ue=0.215, bh=0.05, vm=-0.25, mw=0.16, nose=(0.03, 0.025, 0.03), lash=(0.03, 0.02, 0.02))

def skin(key, col):
    return CV.mat("mk_skin_" + key, col, 0.28, sss=0.2, coat=0.8, spec=0.55, bump=((40, 40, 40), 0.02))

def face_mats(key, col, iris):
    lip = tuple(0.55 * c for c in col); dk = tuple(0.35 * c for c in col)
    return [CV.mat("cv_sclera", (0.95, 0.95, 0.93), 0.2, coat=0.6), CV.mat("mk_iris_" + key, iris, 0.25, coat=1.0),
            CV.mat("mk_irisd_" + key, tuple(c * 0.35 for c in iris), 0.3, coat=1.0), CV.mat("cv_pupil", (0.012, 0.012, 0.016), 0.15, coat=1.0),
            CV.mat("cv_hl", (1, 1, 1), 0.2, emit=4.0), skin(key, col), CV.mat("mk_lash", (0.03, 0.02, 0.03), 0.6),
            CV.mat("mk_lidl_" + key, tuple(c * 0.85 for c in col), 0.4, coat=0.5), CV.mat("mk_brow_" + key, dk, 0.5),
            CV.mat("cv_mouth", (0.17, 0.035, 0.04), 0.9), CV.mat("cv_teeth", (0.96, 0.95, 0.9), 0.25, coat=0.3), CV.mat("cv_tongue", (0.82, 0.34, 0.36), 0.4, coat=0.3),
            CV.mat("mk_lip_" + key, lip, 0.4, coat=0.5), CV.mat("cv_tear", (0.72, 0.9, 1.0), 0.03, coat=1.0, emit=0.35),
            CV.mat("cv_blush", (0.95, 0.38, 0.4), 0.6, alpha=0.5), CV.mat("mk_wr_" + key, dk, 0.6)]

def body_mesh(dome=0.3, back=0.18):
    me = CV.revolve([(CV.prof_s(i / 48)[0], CV.prof_s(i / 48)[1] + HC) for i in range(49)], 64)
    for v in me.vertices:   # face zone (front, |z-HC|<0.42) is untouched -> face stays glued to the surface
        x, y, z = v.co; dz = z - HC; r = math.hypot(x, y)
        if abs(dz) > 0.3: v.co.z += math.copysign(dome * max(0.0, 1 - (r / CV.HR) ** 2) * min(1, (abs(dz) - 0.3) / 0.32), dz)
        if y < 0: v.co.x *= 1 + back * (-y / CV.HR) * 0.5; v.co.y *= 1 + back * (-y / CV.HR)
    return me

def _obj(name, me, mats, parent, col):
    o = bpy.data.objects.new(name, me); col.objects.link(o)
    for m in (mats if isinstance(mats, (list, tuple)) else [mats]): o.data.materials.append(m)
    o.parent = parent; return o

def _ell(name, c, rad, m, parent, col, piv=None, rot=(0, 0, 0)):
    """ellipsoid whose object origin = piv (rotation pivot)"""
    piv = Vector(piv or c); me = CV.ell_mesh(Vector(c) - piv, rad, 24, 16)
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    o = _obj(name, me, m, parent, col); o.location = piv; o.rotation_euler = [R(a) for a in rot]; return o

def mol(name, col, size=1.0, loc=(0, 0, 0), yaw=0.0, kind="plain", iris=(0.15, 0.1, 0.05), coll=None):
    coll = coll or bpy.context.scene.collection
    root = bpy.data.objects.new(name, None); coll.objects.link(root); root.location = loc; root.rotation_euler = (0, 0, R(yaw)); root.scale = (size,) * 3
    sk = skin(name, col)
    body = _obj(name + "_body", body_mesh(), sk, root, coll)
    face = CV.face_mesh(name + "_Face", FID, face_mats(name, col, iris)); coll.objects.link(face); face.parent = body
    dk = tuple(0.8 * c for c in col)
    arms = {s: _ell("%s_arm%s" % (name, s), (sx * 0.7, 0.1, HC - 0.3), (0.15, 0.15, 0.26), skin(name + "a", dk), body, coll,
                    piv=(sx * 0.6, 0.1, HC - 0.1), rot=(0, sx * -12, 0)) for s, sx in (("R", 1), ("L", -1))}
    parts = dict(body=body)
    if kind == "enzyme":
        lob = skin(name + "lobe", tuple(0.9 * c for c in col))
        for s, sx in (("R", 1), ("L", -1)):   # jaws: rotate about Y (inward = toward 0) for induced fit
            piv = Vector((sx * 0.12, 0.0, 1.45))   # C-shaped claw: rises from the dome, curls inward at the tip -> the two make a cup
            pts = [Vector((sx * x, 0.0, z)) - piv for x, z in ((0.1, 1.42), (0.36, 1.5), (0.5, 1.72), (0.48, 1.96), (0.34, 2.1), (0.2, 2.12))]
            me = CV.tube_mesh([tuple(q) for q in pts], lambda i: (0.24, 0.23, 0.21, 0.18, 0.15, 0.11)[min(i, 5)], (0, 1, 0), 20)
            me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
            o = _obj(name + "_jaw" + s, me, lob, body, coll); o.location = piv; o.rotation_euler = (0, R(sx * 8), 0)
            sub = o.modifiers.new("sub", "SUBSURF"); sub.levels = sub.render_levels = 1
            parts["jaw" + s] = o
        parts["site"] = _ell(name + "_site", (0, 0.0, 1.5), (0.16, 0.26, 0.06), CV.mat("mk_site", (1.0, 0.65, 0.1), 0.3, emit=2.0), body, coll)
        ring = CV.tube_mesh([(-0.66 + 0.02 * math.sin(a) * 0, 0.12 * math.cos(a), HC + 0.12 + 0.12 * math.sin(a)) for a in [2 * math.pi * k / 24 for k in range(25)]], 0.025, (1, 0, 0), 8, cap=False)
        parts["allo"] = _obj(name + "_allo", ring, CV.mat("mk_allo", (1.0, 0.35, 0.75), 0.3, emit=2.0), body, coll)
        parts["allo"].location.x = -0.02
    if kind == "spiky":
        spk = CV.mat("mk_spike_" + name, tuple(0.6 * c for c in col), 0.35, coat=0.5)
        for k in range(9):
            a = R(-80 + 160 * k / 8)
            d = Vector((math.sin(a), -0.05, math.cos(a))).normalized()
            base = Vector((0, -0.1, HC + 0.15)) + Vector((d.x * 0.6, d.y, d.z * 0.75))
            me = CV.tube_mesh([tuple(base), tuple(base + d * 0.33)], lambda i: 0.11 * (1 - i), (0, 1, 0), 10)
            _obj("%s_spk%d" % (name, k), me, spk, body, coll)
    m = dict(root=root, body=body, face=face, arms=arms, parts=parts, name=name)
    CV.CHARS[name] = dict(root=root, parts=parts, face=face, outfit=None, fid=FID); root["cv2"] = name
    return m

CAST = {  # name: (colour, size, kind, iris)
    "Enzo": ((0.1, 0.32, 1.0), 2.3, "enzyme", (0.95, 0.7, 0.15)),
    "SubTop": ((0.25, 0.85, 0.3), 0.62, "plain", (0.1, 0.25, 0.6)),
    "SubBot": ((1.0, 0.8, 0.15), 0.5, "plain", (0.1, 0.25, 0.6)),
    "InhTop": ((0.95, 0.2, 0.15), 0.62, "plain", (0.15, 0.08, 0.02)),
    "InhBot": ((1.0, 0.5, 0.1), 0.5, "plain", (0.15, 0.08, 0.02)),
    "Sneak": ((0.7, 0.2, 0.9), 0.75, "spiky", (0.9, 0.9, 0.2)),
}

if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if a and a[0] == "lineup":
        out = os.path.abspath(a[1]); sc, cam, L = CV._scene_setup((1080, 1080))
        xs = {"Enzo": 0, "SubTop": 4.2, "SubBot": 4.2, "InhTop": -4.2, "InhBot": -4.2, "Sneak": 7.2}
        zs = {"SubTop": 0.9, "InhTop": 0.9, "Sneak": 0.0}
        ex = {"Enzo": "happy", "SubTop": "awe", "SubBot": "happy", "InhTop": "angry", "InhBot": "determined", "Sneak": "worried"}
        for n, (c, s, k, ir) in CAST.items():
            m = mol(n, c, s, (xs[n], 0, zs.get(n, 0)), 180, k, ir); CV.set_expression(m, ex[n])
        CV.set_viseme(CV.CHARS["Enzo"], "open", 0.8)
        CV._shot(sc, cam, L, (1.5, 0, 1.8), 26, lens=40, vdir=(0, -1, 0.12), k=5)
        for _ in range(2): CV._render(sc, out + ".warm.png")
        os.remove(out + ".warm.png"); CV._render(sc, out); print("MOLKIT OK", out)

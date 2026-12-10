# ap_scene.py - AP Bio "enzyme vs inhibitors" Short: builds the cell set + molkit cast, keys the story to narration word times, renders.
#   blender -b --factory-startup --python ap_scene.py -- words.json OUTDIR [stills|anim] [WxH] [samples] [frame_from frame_to]
#   stills: one jpg per shot (mid frame) -> OUTDIR/shot_NN.jpg ; anim: OUTDIR/f_####.png
import bpy, json, math, os, sys, random
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import chars_v2 as CV, molkit as MK
R = math.radians
a = sys.argv[sys.argv.index("--") + 1:]
WORDS = json.load(open(a[0])); OUTD = os.path.abspath(a[1]); MODE = a[2] if len(a) > 2 else "stills"
RES = tuple(map(int, a[3].split("x"))) if len(a) > 3 else (1080, 1920); SAMPLES = int(a[4]) if len(a) > 4 else 24
FPS = 60
sc = bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)

# ---------- timing: script lines -> (start, end) seconds ----------
LINES = [l.strip() for l in open(os.environ.get("AP_SCRIPT", os.path.join(HERE, "..", "script.txt")), encoding="utf8") if l.strip()]
LT, k = [], 0
for l in LINES:
    n = len(l.split()); LT.append((WORDS[k][1], WORDS[k + n - 1][2])); k += n
END = WORDS[-1][2] + 0.25
def T(i, f=0.0):  # time at fraction f through line i (f may be <0 / >1)
    s, e = LT[i]; return s + (e - s) * f
def F(t): return max(1, int(round(t * FPS)) + 1)

# ---------- render settings ----------
try: sc.render.engine = "BLENDER_EEVEE_NEXT"
except TypeError: sc.render.engine = "BLENDER_EEVEE"
sc.eevee.taa_render_samples = SAMPLES
sc.render.resolution_x, sc.render.resolution_y = RES; sc.render.resolution_percentage = 100
sc.render.fps = FPS; sc.frame_start = 1; sc.frame_end = F(END)
sc.view_settings.view_transform = "AgX"
for lk in ("AgX - Punchy", "Punchy"):
    try: sc.view_settings.look = lk; break
    except Exception: pass
try: sc.eevee.use_shadows = True
except Exception: pass

import env as ENV
E = ENV.build_env()

# ---------- cast (simple shapes: pac-man enzyme, pie-slice substrate/inhibitor, round pellets) ----------
import simplekit as SK
enzo = SK.pac("Enzo", SK.ENZ, 2.3)
J = enzo["parts"]; BODY = enzo["body"]; JAW = J["jaw"]
RDW = SK.RD * 2.3                                   # disc radius (world) = height of its centre
DOCK = Vector((0, 0, RDW))                          # mouth apex = disc centre
GDIR = Vector((-math.sin(R(SK.DOCK_ROT)), 0, math.cos(R(SK.DOCK_ROT))))   # mouth direction in world (yaw 180 flips x)
def D(k): return tuple(DOCK + GDIR * k)
SITE_Z = RDW + 1.0                                  # height of a docked slice's middle (camera targets)

def key(o, path, frame, val, idx=None):
    setattr(o, path, val) if idx is None else getattr(o, path).__setitem__(idx, val)
    o.keyframe_insert(path, frame=frame, index=-1 if idx is None else idx)
def move(o, t0, t1, p0, p1):
    key(o, "location", F(t0), Vector(p0)); key(o, "location", F(t1), Vector(p1))
def hold(o, t, p): key(o, "location", F(t), Vector(p))
def vanish(o, t, p): key(o, "location", F(t), Vector(p)); key(o, "location", F(t) + 1, Vector(OFF))
def tilt(o, t, deg): key(o, "rotation_euler", F(t), R(deg), 1)     # rotation about local Y (0 = upright, DOCK_ROT = lined up with the mouth)

OFF = (0, 60, -30)
def S_(name, col): return SK.slice_(name, col, SK.SUB_SIZE, OFF)
sub = S_("Sub", SK.SUB); inh = S_("Inh", SK.INH); inh_iris = None
extras = [S_("X%d" % i, SK.SUB) for i in range(6)]
p1 = SK.pellet("P1", SK.PROD[0], 0.6, OFF); p2 = SK.pellet("P2", SK.PROD[1], 0.6, OFF)
sneak = SK.pellet("Sneak", SK.SNEAK, 0.8, OFF, spikes=9)

LASTX = {}
def expr(m, t, name, w=1.0):
    prev = LASTX.get(m["name"])
    if prev and F(t) - 8 > prev[0]: CV.set_expression(m, prev[1], prev[2], frame=F(t) - 8)
    CV.set_expression(m, name, w, frame=F(t)); LASTX[m["name"]] = (F(t), name, w)

def jaw(t, deg, twist=None):
    key(JAW, "rotation_euler", F(t), R(deg), 1)
    if twist is not None: key(JAW, "rotation_euler", F(t), R(twist), 0)

# ---------- energy hill hologram (activation energy) ----------
def hill_mesh(h):
    pts = [(x / 10.0, 0, 0.15 + h * math.exp(-(x / 10.0) ** 2 / 0.6)) for x in range(-30, 31)]
    return pts
hm = CV.tube_mesh(hill_mesh(2.6), 0.09, (0, 1, 0), 10, cap=True)
hill = bpy.data.objects.new("hill", hm); sc.collection.objects.link(hill)
hill.data.materials.append(CV.mat("hillm", (1.0, 0.55, 0.15), 0.3, emit=4.0))
hill.shape_key_add(name="Basis", from_mix=False); kb = hill.shape_key_add(name="low", from_mix=False)
low = CV.tube_mesh(hill_mesh(0.9), 0.09, (0, 1, 0), 10, cap=True)
kb.data.foreach_set("co", [c for v in low.vertices for c in v.co]); bpy.data.meshes.remove(low); kb.value = 0
base = CV.tube_mesh([(-3, 0, 0.15), (3, 0, 0.15)], 0.06, (0, 1, 0), 8)
hb = bpy.data.objects.new("hillbase", base); sc.collection.objects.link(hb); hb.parent = hill
hb.data.materials.append(CV.mat("hillb", (1, 1, 1), 0.3, emit=2.0))
hill.location = OFF

# ---------- story ----------
A = SK.DOCK_ROT
# L0 hook: Enzo alone, proud; mouth relaxed open
expr(enzo, 0, "happy"); jaw(0, 0, 0)
expr(enzo, T(1), "neutral")
# L1 pocket: arm points at the mouth, mouth gapes a bit wider
arm = enzo["arms"]["L"]; arml = enzo["arms"]["R"]        # yaw 180: local L arm is on screen left, next to the mouth
key(arm, "rotation_euler", F(T(1)), R(12), 1); key(arm, "rotation_euler", F(T(1, 0.3)), R(140), 1)
key(arm, "rotation_euler", F(T(2, 0.1)), R(140), 1); key(arm, "rotation_euler", F(T(2, 0.4)), R(12), 1)
jaw(T(1, 0.1), 0); jaw(T(1, 0.35), 10); jaw(T(2, 0.6), 10); jaw(T(3, 0.9), 4)
expr(enzo, T(1, 0.2), "awe", 0.8)
# L2 substrate slice flies in from the right, upright
Sb = sub["root"]; key(Sb, "location", F(T(2)) - 1, Vector(OFF)); move(Sb, T(2), T(2, 0.7), (6, -1, 4.5), D(3.2)); tilt(Sb, T(2), 0)
expr(sub, T(2), "happy"); expr(enzo, T(2, 0.4), "happy")
# L3 shape + charge match: hovers over the mouth, turns to line up tip-first
tilt(Sb, T(3), 0); tilt(Sb, T(3, 0.85), A); move(Sb, T(3), T(3, 0.95), D(3.2), D(1.4))
expr(sub, T(3), "awe")
# L4 docks; induced fit: the jaw squeezes shut around it
move(Sb, T(4), T(4, 0.3), D(1.4), D(0.0))
jaw(T(4, 0.35), 4); jaw(T(4, 0.55), -7)
expr(enzo, T(4, 0.3), "determined"); expr(sub, T(4, 0.3), "shocked")
# L5 activation energy hill lowers (hologram behind Enzo)
HILL_AT = (0, 4.0, 6.2)
key(hill, "location", F(T(5)) - 1, Vector(OFF)); hold(hill, T(5), HILL_AT); vanish(hill, T(6, 0.05), HILL_AT)
kb.value = 0; kb.keyframe_insert("value", frame=F(T(5, 0.3))); kb.value = 1; kb.keyframe_insert("value", frame=F(T(5, 0.75)))
expr(enzo, T(5), "determined")
# L6 snap: slice pops into two round pellets that fly out; mouth springs open
key(Sb, "scale", F(T(6, 0.05)), Vector((SK.SUB_SIZE,) * 3)); key(Sb, "scale", F(T(6, 0.1)), Vector((0.01,) * 3))
vanish(Sb, T(6, 0.1), D(0.0))
for p, end in ((p1, (-3.0, -1.6, 0.0)), (p2, (2.6, -1.8, 0.0))):
    key(p["root"], "location", F(T(6, 0.08)) - 1, Vector(OFF)); move(p["root"], T(6, 0.08), T(6, 0.55), D(1.0), end)
    expr(p, T(6, 0.08), "happy")
jaw(T(6, 0.05), -7); jaw(T(6, 0.25), 14); jaw(T(6, 0.45), 2)
expr(enzo, T(6), "shocked", 0.7)
# L7 unchanged, Next!
expr(enzo, T(7), "happy"); key(arml, "rotation_euler", F(T(7, 0.5)), R(-12), 1); key(arml, "rotation_euler", F(T(7, 0.7)), R(-120), 1)
key(arml, "rotation_euler", F(T(8, 0.1)), R(-120), 1); key(arml, "rotation_euler", F(T(8, 0.3)), R(-12), 1)
for p in (p1, p2): vanish(p["root"], T(8), (-3.0, -1.6, 0.0) if p is p1 else (2.6, -1.8, 0.0))
# L8 thousands per second: 4 slices zip in and out of the mouth, the jaw chomps each time
d = (T(8, 1.0) - T(8)) / 4
for i, x in enumerate(extras[:4]):
    t0 = T(8) + i * d; X = x["root"]
    key(X, "location", F(t0) - 1, Vector(OFF)); tilt(X, t0, A)
    move(X, t0, t0 + d * 0.4, D(4.0), D(0.0)); move(X, t0 + d * 0.55, t0 + d * 0.95, D(0.0), (-5, -1, 5)); key(X, "location", F(t0 + d * 0.95) + 1, Vector(OFF))
    jaw(t0 + d * 0.4, 2); jaw(t0 + d * 0.48, -7); jaw(t0 + d * 0.6, 8)
    expr(x, t0, "happy")
expr(enzo, T(8), "happy")
# L9 the inhibitor slice slides in from the left, smug
I = inh["root"]; key(I, "location", F(T(9)) - 1, Vector(OFF)); tilt(I, T(9), 0); move(I, T(9), T(9, 0.8), (-7, -1, 0.0), (-3.0, -1.2, 0.0))
expr(inh, T(9), "determined"); expr(enzo, T(9, 0.3), "worried"); jaw(T(9), 6)
# L10 looks just like the substrate: side by side
X5 = extras[4]["root"]; key(X5, "location", F(T(10)) - 1, Vector(OFF)); tilt(X5, T(10), 0); move(X5, T(10), T(10, 0.4), (6, -1, 0.0), (3.0, -1.2, 0.0))
expr(extras[4], T(10), "happy")
# L11 inhibitor jumps into the mouth and blocks it; the substrate bounces off
tilt(I, T(11), 0); tilt(I, T(11, 0.3), A); move(I, T(11), T(11, 0.35), (-3.0, -1.2, 0.0), D(0.0))
move(X5, T(11, 0.35), T(11, 0.6), (3.0, -1.2, 0.0), D(2.3)); tilt(X5, T(11, 0.35), 0); tilt(X5, T(11, 0.6), 40)
move(X5, T(11, 0.62), T(11, 0.95), D(2.3), (3.2, -1.2, 0.0)); tilt(X5, T(11, 0.95), 0)
expr(enzo, T(11, 0.3), "angry"); expr(extras[4], T(11, 0.6), "sad"); expr(inh, T(11, 0.4), "happy")
expr(enzo, T(12), "worried")
# L13 add way more substrate: a crowd of slices lands around Enzo
crowd = [(-3.4, -1.5), (3.5, -1.0), (-2.2, -3.4), (2.4, -3.2), (-4.6, 0.8), (4.8, 1.0)]
for i, x in enumerate(extras):
    X = x["root"]; cx, cy = crowd[i]; t0 = T(13, 0.2 + 0.08 * i)
    key(X, "location", F(t0) - 1, Vector(OFF if i != 4 else (3.2, -1.2, 0.0))); tilt(X, t0, 0)
    move(X, t0, t0 + 0.4, (cx, cy, 9), (cx, cy, 0.0)); expr(x, t0, "determined")
expr(enzo, T(13, 0.4), "awe")
# L14 substrate wins: inhibitor knocked out, a substrate slice docks, jaw hugs it
move(I, T(14, 0.15), T(14, 0.45), D(0.0), (-6, -2, 3)); key(I, "location", F(T(14, 0.45)) + 1, Vector(OFF))
W = extras[1]["root"]; move(W, T(14, 0.2), T(14, 0.5), (crowd[1][0], crowd[1][1], 0.0), D(0.0)); tilt(W, T(14, 0.2), 0); tilt(W, T(14, 0.45), A)
jaw(T(14, 0.15), 10); jaw(T(14, 0.5), 4); jaw(T(14, 0.65), -7)
expr(enzo, T(14, 0.4), "happy"); expr(inh, T(14, 0.15), "shocked")
for i, x in enumerate(extras):   # clear the stage for the cousin
    vanish(x["root"], T(15) - 0.05, D(0.0) if i == 1 else (crowd[i][0], crowd[i][1], 0.0))
jaw(T(15), 4)
# L15 the spiky cousin creeps in from behind
N = sneak["root"]; NP = (2.43, -0.15, 1.23)
key(N, "location", F(T(15)) - 1, Vector(OFF)); move(N, T(15), T(15, 0.9), (5.5, 4.5, 0.2), (3.4, 1.4, 0.4))
expr(sneak, T(15), "determined"); expr(enzo, T(15, 0.3), "shocked")
# L16 grabs the allosteric site (Enzo's side, the pink ring)
move(N, T(16), T(16, 0.4), (3.4, 1.4, 0.4), NP)
key(N, "rotation_euler", F(T(16)), R(180), 2); key(N, "rotation_euler", F(T(16, 0.4)), R(150), 2)
expr(sneak, T(16, 0.4), "happy"); expr(enzo, T(16, 0.4), "scared")
# L17 shape bends: disc squashes + tilts, the jaw jams into the mouth and twists -> wrong shape
key(BODY, "scale", F(T(17)), Vector((1, 1, 1))); key(BODY, "scale", F(T(17, 0.5)), Vector((1.1, 1.0, 0.86)))
key(BODY, "rotation_euler", F(T(17)), 0.0, 1); key(BODY, "rotation_euler", F(T(17, 0.5)), R(-9), 1)
jaw(T(17, 0.1), 4, 0); jaw(T(17, 0.6), -30, 14)
expr(enzo, T(17, 0.2), "scared")
expr(enzo, T(18), "sad")
# L19 substrate slices bounce off the warped mouth
for i, x in enumerate(extras[:3]):
    X = x["root"]; t0 = T(19, 0.15 + 0.22 * i); sx = (-1) ** i
    key(X, "location", F(t0) - 1, Vector(OFF)); tilt(X, t0, A)
    move(X, t0, t0 + 0.3, D(4.0), D(1.6)); tilt(X, t0 + 0.32, A); tilt(X, t0 + 0.65, A + 120 * sx)
    move(X, t0 + 0.31, t0 + 0.65, D(1.6), (-sx * 4.5, -1.5, 0.0)); expr(x, t0 + 0.3, "shocked")
expr(enzo, T(19), "sad")
# L20 summary: inhibitor back in the mouth (competitive) AND the cousin on the side (noncompetitive)
key(I, "location", F(T(20)) - 1, Vector(OFF)); hold(I, T(20), D(0.0)); tilt(I, T(20), A); expr(inh, T(20), "happy")
expr(enzo, T(20), "determined")
# L21 echo: deadpan
expr(enzo, T(21), "neutral"); expr(enzo, T(21, 0.62), "worried")

# Enzo talks the whole time: visemes per word, mouth closed in gaps; blinks every ~2.8 s
for i, (w, s, e) in enumerate(WORDS):
    v = "o" if any(c in w.lower() for c in "ou") else "ee" if "e" in w.lower() or "i" in w.lower() else "open"
    CV.set_viseme(enzo, v, 0.9, frame=F(s + 0.02)); CV.set_viseme(enzo, v, 0.5, frame=F(max(s + 0.05, e - 0.04)))
    nxt = WORDS[i + 1][1] if i + 1 < len(WORDS) else e + 1
    if nxt - e > 0.12: CV.set_viseme(enzo, None, 0, frame=F(e + 0.03))
t = 1.3
rnd = random.Random(3)
while t < END:
    for m in (enzo, sub, inh, sneak):
        CV.blink(m, 0, frame=F(t) - 2); CV.blink(m, 1, frame=F(t) + 2); CV.blink(m, 0, frame=F(t) + 6)
    t += 2.4 + rnd.random() * 1.2

# ---------- idle life: noise bob on every character body ----------
def fcurves(o):
    act = o.animation_data.action
    try: return list(act.fcurves)
    except AttributeError: return [fc for l in act.layers for st in l.strips for cb in st.channelbags for fc in cb.fcurves]
def idle(o, amp, period, seed, path="location", idx=2):
    key(o, path, 1, getattr(o, path)[idx], idx)
    fc = next(f for f in fcurves(o) if f.data_path == path and f.array_index == idx)
    m = fc.modifiers.new("NOISE"); m.strength = amp; m.scale = period; m.phase = seed; m.blend_in = 0
rs = random.Random(11)
for m in [sub, inh, sneak, p1, p2] + extras:
    idle(m["body"], 0.22, 22 + rs.random() * 10, rs.random() * 100)
idle(BODY, 0.08, 40, 3.0, "location", 2)
for s_ in ("R", "L"): idle(enzo["arms"][s_], 0.25, 28, rs.random() * 100, "rotation_euler", 0)

# ---------- camera ----------
cd = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
tg = bpy.data.objects.new("tgt", None); sc.collection.objects.link(tg)
con = cam.constraints.new("TRACK_TO"); con.target = tg; con.track_axis = "TRACK_NEGATIVE_Z"; con.up_axis = "UP_Y"
cd.dof.use_dof = True; cd.dof.focus_object = tg; cd.dof.aperture_fstop = 2.8
FACE = (0.83, -0.95, 1.5)
POCKET = D(0.9)
PLAN = [  # (t0, cam_from, cam_to, tgt_from, tgt_to, lens)
    (0.0, (3.4, -4.6, 6.2), (1.2, -6.2, 4.0), (0, 0, 2.2), (0, 0, 2.0), 24),          # spiral-ish descent, Enzo big + cell around
    (T(0, 0.55), (1.2, -6.4, 2.6), (0.4, -5.4, 2.2), FACE, FACE, 32),                   # face close-up push-in
    (T(1), (0.4, -7.0, 8.0), (0.2, -6.2, 7.6), POCKET, POCKET, 30),                     # top-down on the pocket
    (T(1, 0.6), (-3.5, -7.5, 6.0), (-2.6, -7.0, 5.6), (0, 0, 3.0), (0, 0, 3.0), 30),
    (T(2), (6.5, -7.5, 5.6), (2.5, -8.5, 5.6), (5.0, -0.8, 5.2), (0.5, 0, 5.4), 32),         # track the substrate coming in
    (T(2, 0.65), (1.5, -5.5, 3.0), (1.0, -5.0, 3.2), FACE, FACE, 32),                  # Enzo reacts
    (T(3), (3.0, -6.5, 6.5), (-1.5, -6.8, 6.5), (0, 0, SITE_Z + 1.2), (0, 0, SITE_Z + 1.0), 30),   # orbit around hovering substrate
    (T(3, 0.55), (0.3, -7.0, 5.6), (0.3, -6.4, 5.8), (0, 0, SITE_Z + 1.3), (0, 0, SITE_Z + 1.2), 30),
    (T(4), (-0.8, -7.5, 6.0), (-0.4, -6.6, 5.6), (0, 0, SITE_Z + 0.7), (0, 0, SITE_Z + 0.6), 30),                  # dock + squeeze
    (T(4, 0.6), (1.4, -6.5, 2.4), (0.9, -5.8, 2.4), FACE, FACE, 32),                   # "that's induced fit!"
    (T(5), (0.0, -9.5, 5.5), (0.0, -8.0, 5.6), (0, 2.5, 5.0), (0, 2.5, 5.0), 28),       # hill hologram behind
    (T(5, 0.55), (2.5, -7.5, 6.5), (1.5, -7.0, 6.2), (0, 3.0, 6.0), (0, 3.0, 5.6), 32),
    (T(6), (0.0, -8.0, 5.0), (0.0, -9.0, 5.3), (0, 0, 4.2), (0, 0, 4.2), 28),         # snap! pull out
    (T(7), (1.0, -5.8, 2.0), (0.6, -5.0, 2.0), FACE, FACE, 32),                        # unchanged, next!
    (T(8), (2.5, -8.5, 6.0), (-2.5, -8.0, 6.0), (0, 0, SITE_Z), (0, 0, SITE_Z), 30),    # fast orbit montage
    (T(8, 0.5), (0.0, -4.5, 7.5), (0.0, -4.0, 7.0), POCKET, POCKET, 30),
    (T(9), (-4.0, -9.5, 2.4), (-3.0, -8.8, 2.0), (-1.2, -0.8, 1.4), (-1.6, -0.9, 1.2), 26),  # inhibitor enters
    (T(9, 0.55), (0.8, -5.8, 2.2), (0.5, -5.2, 2.2), FACE, FACE, 32),
    (T(10), (0.0, -11.0, 2.2), (0.0, -10.0, 2.0), (0, -1.2, 1.2), (0, -1.2, 1.2), 30),  # side-by-side compare
    (T(11), (-2.0, -7.5, 6.5), (-1.2, -6.8, 6.2), (0, 0, SITE_Z + 0.6), (0, 0, SITE_Z + 0.6), 30),                  # inhibitor docks
    (T(11, 0.5), (3.0, -6.0, 5.0), (2.5, -5.5, 4.6), (0.5, 0, SITE_Z + 0.8), (0.5, 0, SITE_Z + 0.8), 30),
    (T(12), (0.5, -3.6, 5.2), (0.3, -3.2, 5.0), (0, 0, SITE_Z + 0.9), (0, 0, SITE_Z + 0.9), 35),  # smug inhibitor close
    (T(13), (0.0, -12.0, 9.0), (0.0, -13.0, 8.0), (0, 0, 2.0), (0, 0, 2.0), 26),        # crowd rains in
    (T(14), (-2.0, -7.0, 5.5), (-3.0, -7.5, 5.0), POCKET, POCKET, 30),                  # inhibitor knocked out
    (T(14, 0.55), (1.2, -6.0, 2.6), (0.8, -5.4, 2.6), FACE, FACE, 32),
    (T(15), (7.5, -3.0, 1.8), (5.8, -3.2, 1.6), (5.0, 3.8, 0.9), (3.2, 1.4, 0.9), 30),   # low, sneak creeping
    (T(15, 0.55), (0.6, -5.4, 2.0), (0.4, -5.0, 1.9), FACE, FACE, 32),
    (T(16), (6.0, -6.0, 2.6), (5.2, -5.4, 2.4), (2.2, -0.2, 1.5), (2.2, -0.2, 1.5), 30),   # grabs allosteric site
    (T(17), (0.0, -9.5, 4.0), (1.5, -9.0, 4.0), (0.6, 0, 2.6), (0.6, 0, 2.6), 28),       # shape bends
    (T(17, 0.55), (-1.2, -7.5, 7.5), (-0.8, -7.0, 7.0), (0, 0, 3.6), (0, 0, 3.6), 30),             # pocket warps
    (T(18), (5.5, -7.0, 3.0), (4.5, -7.5, 3.0), (2.2, -0.2, 1.5), (2.2, -0.2, 1.5), 30),   # "noncompetitive"
    (T(19), (2.0, -7.5, 6.0), (1.0, -7.0, 6.5), (0, 0, SITE_Z + 0.8), (0, 0, SITE_Z + 0.8), 30),
    (T(19, 0.55), (0.8, -5.6, 2.0), (0.5, -5.0, 2.0), FACE, FACE, 32),
    (T(20), (3.5, -11.0, 5.0), (1.5, -11.5, 5.0), (0.8, 0, 2.6), (0.8, 0, 2.6), 26),     # two-up summary
    (T(20, 0.5), (-1.5, -11.0, 5.5), (-0.5, -11.5, 5.0), (0.8, 0, 2.6), (0.8, 0, 2.6), 26),
    (T(21), (1.5, -6.8, 2.4), (0.6, -5.6, 2.0), FACE, FACE, 30),                         # echo close-up push
    (T(21, 0.62), (0.0, -9.5, 4.2), (0.0, -10.5, 4.6), (0.8, 0, 2.8), (0.8, 0, 2.8), 26),  # "I just get blocked" reveal
]
PLAN.sort(key=lambda p: p[0])
for i, (t0, p0, p1, g0, g1, lens) in enumerate(PLAN):
    t1 = PLAN[i + 1][0] if i + 1 < len(PLAN) else END
    f0, f1 = F(t0), max(F(t0) + 1, F(t1) - 1)
    for o, v0, v1 in ((cam, p0, p1), (tg, g0, g1)):
        key(o, "location", f0, Vector(v0)); key(o, "location", f1, Vector(v1))
    key(cd, "lens", f0, lens); key(cd, "lens", f1, lens)
SHOTS = [p[0] for p in PLAN]


# ---------- bloom ----------
if hasattr(sc, "node_tree"):
    sc.use_nodes = True; nt = sc.node_tree
    rl = next((n for n in nt.nodes if n.type == "R_LAYERS"), None) or nt.nodes.new("CompositorNodeRLayers")
    co = next((n for n in nt.nodes if n.type == "COMPOSITE"), None) or nt.nodes.new("CompositorNodeComposite")
    gl = nt.nodes.new("CompositorNodeGlare"); gl.glare_type = "BLOOM"; gl.threshold = 0.9; gl.size = 7
    nt.links.new(rl.outputs["Image"], gl.inputs["Image"]); nt.links.new(gl.outputs["Image"], co.inputs["Image"])
else:
    nt = bpy.data.node_groups.new("comp", "CompositorNodeTree"); nt.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = nt.nodes.new("CompositorNodeRLayers"); co = nt.nodes.new("NodeGroupOutput"); gl = nt.nodes.new("CompositorNodeGlare")
    for k_, v in (("Type", "Bloom"), ("Quality", "Medium"), ("Threshold", 0.9), ("Size", 0.35), ("Strength", 0.8)): gl.inputs[k_].default_value = v
    nt.links.new(rl.outputs["Image"], gl.inputs["Image"]); nt.links.new(gl.outputs["Image"], co.inputs[0]); sc.compositing_node_group = nt

os.makedirs(OUTD, exist_ok=True)
json.dump(dict(shots=SHOTS, lines=LT, end=END, frames=sc.frame_end), open(os.path.join(OUTD, "plan.json"), "w"))
sc.render.image_settings.file_format = "JPEG"; sc.render.image_settings.quality = 90
sc.frame_set(F(0.5)); sc.render.filepath = os.path.join(OUTD, "_warm.jpg")
for _ in range(2): bpy.ops.render.render(write_still=True)
if MODE == "stills":
    sel = a[5].split(",") if len(a) > 5 else None
    for i, t0 in enumerate(SHOTS):
        if sel and str(i) not in sel: continue
        t1 = SHOTS[i + 1] if i + 1 < len(SHOTS) else END
        sc.frame_set(F((t0 + t1) / 2)); sc.render.filepath = os.path.join(OUTD, "shot_%02d.jpg" % i); bpy.ops.render.render(write_still=True)
    print("STILLS OK", len(SHOTS))
else:
    if len(a) > 6: sc.frame_start, sc.frame_end = int(a[5]), int(a[6])
    sc.render.image_settings.file_format = "PNG"; sc.render.image_settings.compression = 15
    sc.render.filepath = os.path.join(OUTD, "f_"); bpy.ops.render.render(animation=True)
    print("ANIM OK", sc.frame_start, sc.frame_end)

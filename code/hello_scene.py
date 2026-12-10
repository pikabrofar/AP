# hello_scene.py - smallest correct scene in our style: 2 chars_v2 characters, posed, faces set, sun + fill, bloom, camera, one still.
# Run (headless, from this folder):
#   blender -b --factory-startup --python hello_scene.py -- [out.png] [WxH] [samples]
#   defaults: refs/hello_scene.png 1080x1920 32
# Tested on Blender 5.2 (Windows), EEVEE. Also runs on 4.2-4.5 (EEVEE Next + old compositor path).
import bpy, math, os, sys
from mathutils import Vector
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import chars_v2 as CV

a = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = os.path.abspath(a[0]) if a else os.path.join(HERE, "refs", "hello_scene.png")
RES = tuple(map(int, a[1].split("x"))) if len(a) > 1 else (1080, 1920)
SAMPLES = int(a[2]) if len(a) > 2 else 32
R = math.radians
sc = bpy.context.scene
for o in list(bpy.data.objects): bpy.data.objects.remove(o)

# ---- render settings (same as the video renderer, see WORKED_EXAMPLE.md step 7) ----
try: sc.render.engine = "BLENDER_EEVEE_NEXT"      # Blender 4.2-4.5
except TypeError: sc.render.engine = "BLENDER_EEVEE"   # Blender 5.x
sc.eevee.taa_render_samples = SAMPLES
sc.render.resolution_x, sc.render.resolution_y = RES; sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = "PNG"
sc.view_settings.view_transform = "AgX"
for lk in ("AgX - Punchy", "Punchy"):
    try: sc.view_settings.look = lk; break
    except Exception: pass
try: sc.eevee.use_shadows = True
except Exception: pass

# ---- world: warm-blue golden-hour sky (never pitch black, never flat grey) ----
w = bpy.data.worlds.new("sky"); w.use_nodes = True; bg = w.node_tree.nodes["Background"]
bg.inputs[0].default_value = (0.33, 0.58, 1.0, 1); bg.inputs[1].default_value = 0.5; sc.world = w

# ---- ground: grass with a dirt path (real materials via CV.mat: roughness + bump, not flat colour) ----
def plane(name, x0, x1, y0, y1, z, m):
    me = bpy.data.meshes.new(name); me.from_pydata([(x0, y0, z), (x1, y0, z), (x1, y1, z), (x0, y1, z)], [], [(0, 1, 2, 3)])
    o = bpy.data.objects.new(name, me); sc.collection.objects.link(o); me.materials.append(m); return o
plane("grass", -80, 80, -80, 80, 0.0, CV.mat("grass", (0.24, 0.48, 0.16), 0.9, bump=((40, 40, 40), 0.15)))
plane("path", -2.2, 2.2, -80, 80, 0.01, CV.mat("path", (0.55, 0.42, 0.28), 0.95, bump=((30, 30, 30), 0.2)))
# a house wall behind them so the frame has a setting (one big readable object)
def box(name, x0, x1, y0, y1, z0, z1, m, bevel=0.12):
    bpy.ops.mesh.primitive_cube_add(size=1, location=((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)); o = bpy.context.object
    o.name = name; o.scale = (x1 - x0, y1 - y0, z1 - z0); bpy.ops.object.transform_apply(scale=True)
    b = o.modifiers.new("bev", "BEVEL"); b.width = bevel; b.segments = 3; o.data.materials.append(m); return o
box("house", -9, 1, 9, 11, 0, 9, CV.mat("plaster", (0.86, 0.72, 0.52), 0.8, bump=((60, 60, 60), 0.08)))
box("door", -5, -2.6, 8.7, 9.05, 0, 4.6, CV.mat("door", (0.45, 0.25, 0.12), 0.6, bump=((20, 80, 20), 0.1)), 0.06)
box("roof", -9.6, 1.6, 8.4, 11.6, 9, 9.8, CV.mat("tile", (0.62, 0.22, 0.14), 0.7, bump=((8, 8, 8), 0.3)), 0.1)

# ---- cast: always build_character, never model a person by hand ----
kid = CV.build_character("Mia", "kid", loc=(-1.7, 0, 0), yaw=-125)    # yaw deg about Z; yaw 0 faces +Y, 180 faces the camera at -Y
gp = CV.build_character("Grandpa", "grandpa", loc=(1.9, 0.6, 0), yaw=140)     # turned toward the kid AND the camera (3/4 view)
# pose (degrees about the R6 joints). Small asymmetric angles read as alive; zeros = T-pose look (forbidden in a frame).
CV.pose(kid, head=(-10, 0, 8), RA=(75, 0, 8), LA=(-10, 0, -4), RL=(-6, 0, 0), LL=(5, 0, 0))   # +X = swing forward; kid points at grandpa, looks up
CV.pose(gp, head=(12, 0, -6), RA=(8, 0, 5), LA=(-6, 0, -5), RL=(3, 0, 0), LL=(-3, 0, 0))     # head tipped down to listen, arms relaxed
CV.set_expression(kid, "happy", 1.0); CV.set_viseme(kid, "open", 0.8)      # kid is talking -> mouth open
CV.set_expression(gp, "awe", 0.9); CV.set_viseme(gp, None)                # listener -> mouth at rest

# ---- light: golden-hour sun (key) + soft cool fill + warm rim. Shadows soft (sun angle 3 deg) ----
def light(kind, name, loc, rot, energy, col, **kw):
    ld = bpy.data.lights.new(name, kind); ld.energy = energy; ld.color = col
    for k, v in kw.items(): setattr(ld, k, v)
    lo = bpy.data.objects.new(name, ld); lo.location = loc; lo.rotation_euler = [R(x) for x in rot]; sc.collection.objects.link(lo); return lo
light("SUN", "sun", (0, 0, 20), (55, 0, -30), 4.0, (1.0, 0.76, 0.5), angle=R(3))
light("AREA", "fill", (-6, -9, 6), (60, 0, -35), 900, (0.75, 0.85, 1.0), size=8)
light("AREA", "rim", (4, 8, 7), (-55, 0, 160), 600, (1.0, 0.8, 0.55), size=4)

# ---- camera: 2-shot, slightly low, 40 mm, faces both readable, nobody cut off ----
cd = bpy.data.cameras.new("cam"); cam = bpy.data.objects.new("cam", cd); sc.collection.objects.link(cam); sc.camera = cam
cd.lens = 45
tgt = Vector((0.1, 0.4, 3.9)); cam.location = Vector((0.6, -12.5, 4.4))
cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()

# ---- bloom (compositor). 4.x: scene node_tree; 5.x: compositor node group ----
if hasattr(sc, "node_tree"):   # same test as the video renderer
    sc.use_nodes = True; nt = sc.node_tree
    rl = next((n for n in nt.nodes if n.type == "R_LAYERS"), None) or nt.nodes.new("CompositorNodeRLayers")
    co = next((n for n in nt.nodes if n.type == "COMPOSITE"), None) or nt.nodes.new("CompositorNodeComposite")
    gl = nt.nodes.new("CompositorNodeGlare"); gl.glare_type = "BLOOM"; gl.threshold = 0.9; gl.size = 7
    nt.links.new(rl.outputs["Image"], gl.inputs["Image"]); nt.links.new(gl.outputs["Image"], co.inputs["Image"])
else:
    nt = bpy.data.node_groups.new("comp", "CompositorNodeTree"); nt.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = nt.nodes.new("CompositorNodeRLayers"); co = nt.nodes.new("NodeGroupOutput"); gl = nt.nodes.new("CompositorNodeGlare")
    for k, v in (("Type", "Bloom"), ("Quality", "Medium"), ("Threshold", 0.9), ("Size", 0.35), ("Strength", 0.8)): gl.inputs[k].default_value = v
    nt.links.new(rl.outputs["Image"], gl.inputs["Image"]); nt.links.new(gl.outputs["Image"], co.inputs[0]); sc.compositing_node_group = nt

# ---- 2 throwaway warm-up renders (Blender 5.2: first renders after bloom/fog setup can come out with rainbow/garbage bloom) ----
os.makedirs(os.path.dirname(OUT), exist_ok=True)
warm = OUT + ".warm.png"
for _ in range(2):
    sc.render.filepath = warm; bpy.ops.render.render(write_still=True)
os.remove(warm)
sc.render.filepath = OUT; bpy.ops.render.render(write_still=True)
print("HELLO_SCENE OK", OUT)

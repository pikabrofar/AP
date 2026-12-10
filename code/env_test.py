import bpy, math, os, sys
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import chars_v2 as CV
import molkit as MK
import env as ENV

OUT = os.path.join(HERE, "t003_env.png")
R = math.radians
sc = bpy.context.scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)

try:
    sc.render.engine = "BLENDER_EEVEE_NEXT"
except TypeError:
    sc.render.engine = "BLENDER_EEVEE"
sc.eevee.taa_render_samples = 16
sc.render.resolution_x, sc.render.resolution_y = 540, 960
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = "PNG"
sc.view_settings.view_transform = "AgX"
for lk in ("AgX - Punchy", "Punchy"):
    try:
        sc.view_settings.look = lk
        break
    except Exception:
        pass
try:
    sc.eevee.use_shadows = True
except Exception:
    pass

ENV.build_env()
m = MK.mol("Enzo", (0.22, 0.42, 1.0), 2.3, (0, 0, 0), 180, "enzyme", (0.95, 0.7, 0.15))
CV.set_expression(m, "happy")

cd = bpy.data.cameras.new("cam")
cam = bpy.data.objects.new("cam", cd)
sc.collection.objects.link(cam)
sc.camera = cam
cd.lens = 35
cam.location = Vector((0, -14, 4))
tgt = Vector((0, 0, 2.2))
cam.rotation_euler = (tgt - cam.location).to_track_quat("-Z", "Y").to_euler()

if hasattr(sc, "node_tree"):
    sc.use_nodes = True
    nt = sc.node_tree
    rl = next((n for n in nt.nodes if n.type == "R_LAYERS"), None) or nt.nodes.new("CompositorNodeRLayers")
    co = next((n for n in nt.nodes if n.type == "COMPOSITE"), None) or nt.nodes.new("CompositorNodeComposite")
    gl = nt.nodes.new("CompositorNodeGlare")
    gl.glare_type = "BLOOM"
    gl.threshold = 0.9
    gl.size = 7
    nt.links.new(rl.outputs["Image"], gl.inputs["Image"])
    nt.links.new(gl.outputs["Image"], co.inputs["Image"])
else:
    nt = bpy.data.node_groups.new("comp", "CompositorNodeTree")
    nt.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = nt.nodes.new("CompositorNodeRLayers")
    co = nt.nodes.new("NodeGroupOutput")
    gl = nt.nodes.new("CompositorNodeGlare")
    for k, v in (("Type", "Bloom"), ("Quality", "Medium"), ("Threshold", 0.9), ("Size", 0.35), ("Strength", 0.8)):
        gl.inputs[k].default_value = v
    nt.links.new(rl.outputs["Image"], gl.inputs["Image"])
    nt.links.new(gl.outputs["Image"], co.inputs[0])
    sc.compositing_node_group = nt

warm = OUT + ".warm.png"
for _ in range(2):
    sc.render.filepath = warm
    bpy.ops.render.render(write_still=True)
if os.path.exists(warm):
    os.remove(warm)
sc.render.filepath = OUT
bpy.ops.render.render(write_still=True)
print("ENV_OK", OUT)

"""env.py - warm 'inside a cell' set for the enzyme videos. bpy + chars_v2 only."""
import bpy, math, os, random, sys
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import chars_v2 as CV


def _smooth(me):
    me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))


def _aim(obj, target=(0.0, 0.0, 0.0)):
    d = Vector(target) - obj.location
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def build_env(seed=7):
    sc = bpy.context.scene
    rng = random.Random(seed)

    # 1. warm cell world
    w = bpy.data.worlds.new("cell_world")
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    bg.inputs[0].default_value = (0.95, 0.45, 0.5, 1.0)
    bg.inputs[1].default_value = 0.25
    sc.world = w

    # 2. gradient backdrop, 400 wide x 160 tall at y=95, facing -Y
    me = bpy.data.meshes.new("backdrop")
    me.from_pydata([(-200, 95, -5), (200, 95, -5), (200, 95, 155), (-200, 95, 155)], [], [(0, 1, 2, 3)])
    me.update()
    back = bpy.data.objects.new("backdrop", me)
    sc.collection.objects.link(back)
    bm = bpy.data.materials.new("backdrop")
    bm.use_nodes = True
    nt = bm.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Strength"].default_value = 0.6
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    cr = ramp.color_ramp
    cr.elements[0].position = 0.0
    cr.elements[0].color = (1.0, 0.35, 0.1, 1.0)
    e2 = cr.elements.new(0.35)
    e2.color = (0.9, 0.15, 0.45, 1.0)
    cr.elements[1].position = 1.0
    cr.elements[1].color = (0.25, 0.1, 0.7, 1.0)
    tex = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tex.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], em.inputs["Color"])
    nt.links.new(em.outputs["Emission"], out.inputs["Surface"])
    me.materials.append(bm)

    # 3. cytoplasm floor
    bpy.ops.mesh.primitive_plane_add(size=400, location=(0, 0, 0))
    floor = bpy.context.object
    floor.name = "cyto_floor"
    floor.data.materials.append(
        CV.mat("cyto_floor", (1.0, 0.42, 0.45), 0.55, bump=((6, 6, 6), 0.5), var=0.3)
    )

    bgobjs = [back]

    # 4. seventy background molecules
    cols = [(0.3, 0.9, 0.4), (1.0, 0.8, 0.2), (0.3, 0.6, 1.0),
            (1.0, 0.4, 0.6), (0.7, 0.4, 1.0), (0.2, 0.9, 0.9)]
    for i in range(70):
        x = rng.uniform(-35, 35)
        y = rng.uniform(10, 70)
        z = rng.uniform(0.4, 20)
        r = rng.uniform(0.3, 1.2)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=r,
                                             location=(x, y, z))
        o = bpy.context.object
        o.name = "bgmol_%d" % i
        _smooth(o.data)
        o.data.materials.append(
            CV.mat("bgmol_%d" % i, rng.choice(cols), 0.3, coat=0.8, emit=0.5)
        )
        bgobjs.append(o)

    # 5. four mitochondria in the distance
    for i in range(4):
        x = rng.uniform(-30, 30)
        y = rng.uniform(40, 60)
        z = rng.uniform(3, 12)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=1.0,
                                             location=(x, y, z))
        o = bpy.context.object
        o.name = "mito_%d" % i
        o.scale = (4.0, 1.5, 1.5)
        o.rotation_euler[2] = rng.uniform(0, math.tau)
        _smooth(o.data)
        o.data.materials.append(CV.mat("mito_%d" % i, (1.0, 0.5, 0.2), 0.5, coat=0.4))
        bgobjs.append(o)

    # 6. six long wavy ER ribbons
    er = CV.mat("er", (1.0, 0.35, 0.65), 0.4, coat=0.5, emit=0.3)
    for k in range(6):
        y0 = rng.uniform(48, 62)
        z0 = rng.uniform(5, 12)
        pts = []
        for j in range(14):
            x = -40.0 + 80.0 * j / 13.0
            y = y0 + 3.0 * math.sin(x / 7.0 + k)
            z = z0 + 2.5 * math.sin(x / 9.0 + 2.0 * k)
            pts.append((x, y, z))
        me = CV.tube_mesh(pts, 0.35, (0, 0, 1), 8, True)
        o = bpy.data.objects.new("er_%d" % k, me)
        sc.collection.objects.link(o)
        me.materials.append(er)
        bgobjs.append(o)

    # 7. forty glowing specks
    speck = CV.mat("speck", (1.0, 0.9, 0.6), 0.3, emit=6.0)
    for i in range(40):
        r = rng.uniform(0.06, 0.14)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=r,
                                             location=(rng.uniform(-12, 12),
                                                       rng.uniform(3, 30),
                                                       rng.uniform(0.5, 10)))
        o = bpy.context.object
        o.name = "speck_%d" % i
        _smooth(o.data)
        o.data.materials.append(speck)
        bgobjs.append(o)

    # 8. twenty-five flat floor bumps
    bump = CV.mat("bump", (1.0, 0.55, 0.55), 0.5, coat=0.6)
    for i in range(25):
        r = rng.uniform(1.0, 3.0)
        bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=r,
                                             location=(rng.uniform(-40, 40),
                                                       rng.uniform(9, 45), 0.0))
        o = bpy.context.object
        o.name = "bump_%d" % i
        o.scale = (1.0, 1.0, 0.3)
        _smooth(o.data)
        o.data.materials.append(bump)
        bgobjs.append(o)

    # 9. lights: warm sun, cool fill, pink rim
    ld = bpy.data.lights.new("env_sun", "SUN")
    ld.color = (1.0, 0.78, 0.5)
    ld.energy = 5.0
    ld.angle = math.radians(3)
    sun = bpy.data.objects.new("env_sun", ld)
    sun.location = (0, 0, 20)
    sun.rotation_euler = [math.radians(a) for a in (50, 0, -30)]
    sc.collection.objects.link(sun)

    fd = bpy.data.lights.new("env_fill", "AREA")
    fd.color = (0.75, 0.85, 1.0)
    fd.energy = 800
    fd.size = 10
    fill = bpy.data.objects.new("env_fill", fd)
    fill.location = (-8, -12, 8)
    sc.collection.objects.link(fill)
    _aim(fill)

    rd = bpy.data.lights.new("env_rim", "AREA")
    rd.color = (1.0, 0.7, 0.9)
    rd.energy = 1500
    rd.size = 6
    rim = bpy.data.objects.new("env_rim", rd)
    rim.location = (6, 10, 8)
    sc.collection.objects.link(rim)
    _aim(rim)

    return {"floor": floor, "lights": [sun, fill, rim], "bg": bgobjs}

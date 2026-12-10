# 03 MODEL BUILDING: science objects with faces

## 1. Shape language (the rule that made v4 work)
Three designs were built for the enzyme Short. Only the third read instantly on a phone:

| Version | Enzyme design | Verdict |
|---|---|---|
| v1-v2 | Gumdrop blob (`molkit.mol(kind="enzyme")`) with two ellipsoid "jaw lobes" on top | Lobes read as **mouse ears**, not a pocket (harsh grade 7.5/10) |
| v3 | Same blob with C-shaped tube claws (`refs/11_captions_and_label.jpg`, `refs/12_frame0_final_claw_v3.jpg`) | Better, still "a creature with horns"; the fit was not geometric |
| **v4** | **Pac-man disc with a wedge mouth = active site**, substrate = pie wedge whose tip fits the mouth (`code/simplekit.py`, `refs/09_cast_lineup.jpg`) | Shape = function; the fit is obvious from any angle. Shipped direction. |

**Rule: simple geometric silhouettes whose geometry IS the mechanism.** A viewer must understand "fits / doesn't fit / blocked / warped" from the outline alone, with the sound off. Faces add character; silhouettes carry the science.

| Role | Shape | Color (linear RGB) | Size (root scale) | Why |
|---|---|---|---|---|
| Enzyme (hero) | Disc radius 0.85, depth 0.75, wedge mouth from -1 to 51 deg (from +Z toward +X), separate **jaw** piece 51-143 deg that rotates about the disc centre | blue (0.1,0.32,1.0) | 2.3 | Mouth = active site; jaw closing = induced fit |
| Active site mark | small glowing pie (radius 0.2) inside the mouth | orange (1.0,0.65,0.1), emit 2.5 | - | Eye goes to the site on "active site" |
| Allosteric site mark | glowing ring (r 0.16, tube 0.035) on the disc's side, away from the mouth | pink (1.0,0.35,0.75), emit 2.5 | - | Second binding place, visibly elsewhere |
| Substrate | pie slice, half-angle 21 deg, radius 1.0, depth 0.5, crust tube on the arc | green (0.25,0.85,0.3) | 1.5 | Tip fits the mouth wedge exactly when rotated `DOCK_ROT` = 25 deg |
| Competitive inhibitor | **same pie slice**, different color | red (0.95,0.2,0.15) | 1.5 | "Looks just like my substrate" is literally true |
| Noncompetitive inhibitor | sphere with 9 cone spikes on one side | purple (0.7,0.2,0.9) | 0.8 | Can't fit the mouth; grabs the side ring |
| Products | small spheres (pellets) | yellow (1.0,0.8,0.15) + green | 0.6 | "Two products pop out" = slice becomes 2 pellets |
| Energy hill | glowing tube curve (Gaussian, height 2.6 -> 0.9 via shape key) on a white baseline | orange (1.0,0.55,0.15), emit 4 | - | Activation energy literally lowers |

General mapping for new topics (more in `08_AP_TOPIC_BANK.md`): binding partners = complementary cut-outs (wedge/slot, key/notch, puzzle tab); "same shape different color" = mimic; "blocks" = sits in the cut-out; "changes shape" = squash/twist of the hero + the cut-out deforms; carriers = vehicles/boxes with a hatch; gradients = many small pellets denser on one side; energy = glowing hill/battery; forces = arrows as glowing tubes with arrowheads; quantities = glowing number plates.

## 2. How faces attach (chars_v2 face system)
- `code/chars_v2.py` builds a full modeled face mesh with shape keys: `x_<expression>` (10), `v_<viseme>` (closed/open/o/ee), `blink`. Its natural home is a rounded cylinder head of radius `HR` = 0.62 around height `HC` = 0.62.
- `CV.face_mesh(name, fid, mats)` returns the face object. `fid` = face layout dict (`MK.FID`: larger eyes `ex/ey/ez`, eye height `ue`, mouth height `vm`, brow height `bh`) and `mats` = 16 materials from `MK.face_mats(key, body_col, iris_col)` (lips and brows are darker versions of the body color, so the face belongs to the body).
- Re-mount the face on a non-cylinder body by **rewriting every shape key's coordinates** (`simplekit._setco`):
  - **Flat front** (disc, slice, block): `unroll(face, at=(x,y,z), k=scale)` maps cylinder arc length -> x, radial offset -> y (sticks out of the plane), height -> z. Example: enzyme face at `(-0.36, DEPTH/2 + 0.004, -0.2)` scale 1.0; slice face at `(0, depth/2 + 0.004, 0.6)` scale 0.34.
  - **Sphere**: `onto_sphere(face)` shrinks x/y per height so the face hugs a sphere of radius `HR` centred at `HC`.
- Register every character: `CV.CHARS[name] = dict(root, parts, face, outfit=None, fid)` and `root["cv2"] = name` (`simplekit._reg`). Then the standard API works on it:
```python
CV.set_expression(m, "happy", 1.0, frame=F(t))   # neutral happy sad scared shocked angry determined tearful worried awe
CV.set_viseme(m, "open", 0.9, frame=F(t))        # closed open o ee; None = rest
CV.blink(m, 1, frame=F(t))
```
- Never model eyes/mouths yourself, never use image decals. If a new body type needs a face, write a new coordinate map like `unroll`/`onto_sphere` and test it with a lineup still at all 10 expressions + "open" viseme.

## 3. Materials, bevels, scale
- Body: `MK.skin(key, col)` = `CV.mat(..., rough 0.28, sss 0.2, coat 0.8, spec 0.55, fine bump)` = glossy candy plastic. Accent parts at 0.8-0.9x the body color.
- Glow marks: `CV.mat(name, col, 0.3, emit=2.0-4.0)`; bloom picks them up. Keep emission only on teaching marks.
- Bevel every hard-edged mesh: `BEVEL` modifier width 0.07 (0.04 for small slices), 5 segments, angle limit 30 deg, harden normals. Flat faces flat-shaded, curved sides smooth (`pie_mesh` does this).
- Scale: world units ~ metres. Hero ~2 units tall (disc radius 0.85 x 2.3 = 1.96), partners 0.6-0.8 of the hero's mouth size, villains the same size as what they imitate. Keep 0.5 units between characters unless docking.
- Character roots: an empty `name` (location/yaw/scale), body parented to it, face parented to the body, parts parented to the body. Animate the **root** for travel, the **body** for squash/tilt, **parts** (jaw, arms) for actions.

## 4. Working code: the kit (`code/simplekit.py`, 117 lines)
```python
import simplekit as SK, chars_v2 as CV
enzo  = SK.pac("Enzo", SK.ENZ, 2.3)                         # disc + jaw + face + site + allosteric ring + 2 stub arms
sub   = SK.slice_("Sub", SK.SUB, SK.SUB_SIZE, (0, 0, 2.0))  # pie slice (tip at origin, crust on top)
inh   = SK.slice_("Inh", SK.INH, SK.SUB_SIZE, (-4.4, 0, 0)) # look-alike competitive inhibitor
p1    = SK.pellet("P1", SK.PROD[0], 0.6, (4, 0, 0))         # product
sneak = SK.pellet("Sneak", SK.SNEAK, 0.8, (6.6, 0, 0), spikes=9)   # noncompetitive inhibitor
CV.set_expression(enzo, "happy")
```
Test: `blender -b --factory-startup --python code/simplekit.py -- simple lineup.png` must print `SIMPLE OK lineup.png` (1080x1080 lineup, compare with `refs/09_cast_lineup.jpg`).
Helpers you will reuse for new shapes: `pie_mesh(R, a0, a1, depth)` (any sector/wedge/notch), `CV.tube_mesh(points, radius_or_fn, up, segs, cap)` (ribbons, arrows, rings, spikes, curves), `CV.ell_mesh(centre, radii, segs, rings)` (spheres, capsules), `CV.revolve(profile, segs)` (lathe shapes: flasks, beads), `MK._obj(name, mesh, mats, parent, coll)`, `MK._ell(...)` (arms/stubs with a pivot).

### Pattern for a new character type (untested sketch: copy into your kit with `import bpy, simplekit as SK, molkit as MK, chars_v2 as CV`, then test with a lineup still)
```python
def block(name, col, size, loc=(0, 0, 0), yaw=180, iris=(0.1, 0.25, 0.6), coll=None, w=1.2, h=1.6, d=0.6, notch=None):
    coll = coll or bpy.context.scene.collection
    root = SK._root(name, loc, yaw, size, coll)
    me = CV.rbox(-w/2, w/2, -d/2, d/2, 0, h, r=0.12)            # rounded box body, front face at +Y
    body = MK._obj(name + "_body", me, MK.skin(name, col), root, coll)
    face = SK._face(name, col, iris, body, coll); SK.unroll(face, (0.0, d/2 + 0.004, h * 0.6), 0.5)   # face centre at 60% height, half size
    return SK._reg(dict(root=root, body=body, face=face, arms={}, parts=dict(body=body), name=name))
```
(`rbox` returns a rounded box mesh; check its signature in chars_v2.py line ~170. Tune the `unroll` anchor until the eyes sit in the upper half of the front and nothing clips.)

## 5. Rigging and animating the mechanism
All keys use seconds from narration word times: `T(i, f)` = time at fraction f through script line i; `F(t)` = frame (60 fps, frame 1 = 0 s). Helpers in `ap_scene_s.py`: `key`, `move(o, t0, t1, p0, p1)`, `hold`, `vanish` (jump to `OFF` far away on the next frame), `tilt(o, t, deg)` (rotation about local Y), `jaw(t, deg, twist)`, `expr(m, t, name, w)` (auto-holds the previous face until 8 frames before).
- **Off-stage = teleport to `OFF` = (0, 60, -30)**, never scale to 0 or hide (keeps evaluation simple and avoids pop-in artifacts). Key the off position 1 frame before entering.
- **Docking**: the mouth apex is the disc centre `DOCK = (0, 0, RD*2.3)`, the mouth axis `GDIR` is tilted by `DOCK_ROT`. Approach along the axis: `move(Sb, t0, t1, D(3.2), D(1.4))` then `D(1.4) -> D(0.0)`, while `tilt(Sb, ..., 0 -> DOCK_ROT)` lines the tip up.
- **Induced fit**: jaw rotation about Y: rest 0-4 deg, gape 10-14 deg, squeeze -7 deg, keyed 0.2-0.3 s apart (`jaw(T(4,0.35), 4); jaw(T(4,0.55), -7)`).
- **Reaction / products**: slice scale 1.5 -> 0.01 in 0.05 of the line, then `vanish`; two pellets appear at `D(1.0)` and fly to the floor on either side; jaw springs open (-7 -> 14 -> 2).
- **Fast turnover**: 4 slices zip in and out in one line, the jaw chomps each time (2 -> -7 -> 8 within one slot).
- **Blocking (competitive)**: inhibitor docks exactly like the substrate; a substrate then flies to `D(2.3)`, tilts 40 deg, and bounces away (the boing). Enzyme face angry -> worried.
- **Outcompeting**: a crowd of 6 slices drops from z 9 around the enzyme (staggered 0.08 of a line), the inhibitor is knocked to (-6,-2,3), a substrate docks.
- **Allosteric binding + warp (noncompetitive)**: the spiky ball moves onto the side ring point `NP` and rotates 30 deg; body scale (1,1,1) -> (1.1, 1.0, 0.86) and Y tilt 0 -> -9 deg; jaw jams to -30 deg with a 14 deg twist so the mouth is the wrong shape; substrates then bounce off at `D(1.6)`.
- **Energy hill**: one tube object with a shape key "low"; key value 0 -> 1 across 0.3-0.75 of the line.
- **Talking**: visemes per word for the narrator only: `o` if the word has o/u, `ee` if e/i, else `open`; 0.9 at word start, 0.5 near the end, closed if the next gap > 0.12 s.
- **Blinks**: every 2.4-3.6 s, keyed on all faces (-2, +2, +6 frames).
- **Idle**: NOISE F-curve modifier on body z (amplitude 0.22, scale 22-32 frames) for small characters, 0.08 / 40 for the hero; arms rotate with noise 0.25 / 28.
- Blender 5 actions are layered: to find F-curves use `act.fcurves` or fall back to `act.layers -> strips -> channelbags -> fcurves` (see `fcurves()` in `ap_scene_s.py`).

## 6. Common failures and fixes
| Failure | Fix |
|---|---|
| Parts read as ears/horns, not a site | Make the binding site a cut-out of the main silhouette (v4), not a protrusion |
| Substrate tip doesn't line up with the mouth | Rotate about local Y by `DOCK_ROT`; move along `GDIR`, not world Z |
| Face floats off a flat front / sinks in | `unroll` y anchor = half depth + 0.004; check at "shocked" (widest) and "open" viseme |
| Face stretches on a squashed body | Squash <= 15% and only for the warp beat; face is parented to the body so it squashes with it (accepted) |
| Characters intersect when docking | Dock to `D(0.0)` exactly, depth of slice (0.5) < disc depth (0.75) |
| Glow everywhere | Emission only on the 1-3 parts the current line names |
| Spikes look like hair | 9 cones, radius 0.1 -> 0, length 0.3, darker 0.6x color, only on one hemisphere |
| Tiny products invisible on phone | >= 0.6 scale, saturated, fly toward the camera side (y -1.6..-1.8) |

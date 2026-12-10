# 04 SETS AND CAMERA

## 1. The cell set (`code/env.py`, `build_env(seed=7)`)
Built entirely from numeric specs (a DeepSeek agent wrote it from a numbered spec in 3 tasks). Coordinates: characters stand around the origin on z = 0, camera on -Y looking +Y.

| # | Element | Spec |
|---|---|---|
| 1 | World | color (0.95,0.45,0.5), strength 0.25 (warm pink ambient) |
| 2 | Backdrop | plane 400 wide x 160 tall at y = 95 facing -Y; emission 0.6 through a color ramp: 0.0 orange (1.0,0.35,0.1) -> 0.35 magenta (0.9,0.15,0.45) -> darker purple at the top. **Emission <= 0.6** (AgX turns stronger saturated emission beige) |
| 3 | Cytoplasm floor | plane 400 at z 0, color (1.0,0.42,0.45), roughness 0.55, bump scale 6 strength 0.5, color variation 0.3 |
| 4 | Background molecules | 70 spheres, x -35..35, y 10..70, z 0.4..20, radius 0.3..1.2, pastel teal/lilac/green/yellow, smaller farther away |
| 5 | Mitochondria | 4 capsules far back (y 40..60, z 3..12), orange, random Z rotation |
| 6 | ER ribbons | 6 long wavy pink tubes (14 points each) at y 48..62, z 5..12, thinner when farther |
| 7 | Specks | 40 tiny glowing spheres (r 0.06..0.14) at x -12..12, y 3..30, z 0.5..10 (bokeh sparkle with DOF) |
| 8 | Floor bumps | 25 flat discs r 1..3 at x -40..40, y 9..45 (depth cue) |
| 9 | Lights | SUN warm (1.0,0.78,0.5) energy 5, angle 3 deg, rotation (50,0,-30); AREA fill cool (0.75,0.85,1.0) 800 W size 10 at (-8,-12,8); AREA rim pink (1.0,0.7,0.9) 1500 W size 6 at (6,10,8), both aimed at the origin |

Measured: top-of-frame RGB (150,100,89) (warm), frames 0-2 s luma 123-149, saturation 85-104 (0-255). Test: `blender -b --factory-startup --python code/env_test.py` renders a 540x960 still with the enzyme in the set (edit `OUT` first).
Other sets for other subjects: reuse the recipe (gradient backdrop <= 0.6 emission + textured floor + 3 depth layers of background props + specks + warm/cool/rim lights). Examples: membrane wall (a long bilayer of bead-and-tail lipids as the floor/backdrop), blood vessel (red tube interior), nucleus (purple, DNA strands as ribbons), chemistry beaker (glass cylinder walls, liquid plane), physics lab (grid floor, glowing axes), graph world (glowing axes as the floor, curves as tubes).

## 2. Camera rig (in `ap_scene_s.py`)
- One camera with a TRACK_TO constraint on an empty `tgt` (track -Z, up Y). DOF on, focus object = `tgt`, f/2.8.
- Every shot = one PLAN tuple; position and target are keyed linearly from shot start to 1 frame before the next shot (hard cut between shots).

### PLAN tuple format
```python
(t0, cam_from, cam_to, tgt_from, tgt_to, lens)
#  t0       shot start in seconds, usually T(line, fraction) so it lands on a word
#  cam_*    camera xyz at shot start / end (move = the difference; equal = static)
#  tgt_*    look-at xyz at shot start / end
#  lens     focal length mm (24-35)
```
Named targets in the example: `FACE = (0.83, -0.95, 1.5)` (enzyme face), `POCKET = D(0.9)` (point on the mouth axis), `SITE_Z = RDW + 1.0` (height of a docked slice), `D(k)` = point k units out along the mouth axis.

### Presets (copy and adjust; values from the example, enzyme ~2 units tall at the origin)
| Preset | cam_from -> cam_to | target | lens | Use |
|---|---|---|---|---|
| Opener descent | (3.4,-4.6,6.2) -> (1.2,-6.2,4.0) | (0,0,2.2) -> (0,0,2.0) | 24 | Frame 0, hero big + set around |
| Face push-in | (1.2,-6.4,2.6) -> (0.4,-5.4,2.2) | FACE | 32 | Close-up by 0.75-3 s; reactions |
| Top-down on the site | (0.4,-7.0,8.0) -> (0.2,-6.2,7.6) | POCKET | 30 | "See this pocket?" |
| Track incoming partner | (6.5,-7.5,5.6) -> (2.5,-8.5,5.6) | (5,-0.8,5.2) -> (0.5,0,5.4) | 32 | Substrate/villain flies in |
| Slow orbit over the site | (3.0,-6.5,6.5) -> (-1.5,-6.8,6.5) | (0,0,SITE_Z+1.2) | 30 | Alignment / shape match |
| Mechanism mid | (-0.8,-7.5,6.0) -> (-0.4,-6.6,5.6) | (0,0,SITE_Z+0.7) | 30 | Docking, blocking |
| Pull-out | (0,-8,5) -> (0,-9,5.3) | (0,0,4.2) | 28 | Snap / products / reveal |
| Wide crowd | (0,-12,9) -> (0,-13,8) | (0,0,2) | 26 | "Add way more substrate" |
| Low creep | (7.5,-3,1.8) -> (5.8,-3.2,1.6) | (5,3.8,0.9) -> (3.2,1.4,0.9) | 30 | Sneaky villain from behind |
| Two-up summary | (3.5,-11,5) -> (1.5,-11.5,5) | (0.8,0,2.6) | 26 | Exam tip: both villains in frame |
| Echo reveal | (0,-9.5,4.2) -> (0,-10.5,4.6) | (0.8,0,2.8) | 26 | Last words, slow pull-out |

Cadence rules (from 00_STYLE_BIBLE.md): first cut <= 0.8 s, mean shot 1.2-1.5 s, alternate mechanism wide / face close / mechanism, never two moving shots on the same subject back to back, 1/3 static after 3 s. The example has 37 tuples for 46 s; first 2 lines have 2-3 shots each.

### Choosing numbers
- Distance to fill: Blender's sensor fit AUTO puts the 36 mm sensor on the longer side (height for 9:16). Visible height at distance d = d x 36 / lens; visible width = 0.5625 x that. Example: d 5.5 at 32 mm -> 6.2 high x 3.5 wide, so the ~1.2-wide face fills ~1/3 of the width; d 10 at 26 mm -> 13.8 high, the 2-unit enzyme is ~15% of the height (a set shot; foreground characters make up the rest). For "subject >= 40% of height" use d <= h x lens / 14.
- Camera height: 1.5-2.5 for faces (eye level), 5-8 for mechanism shots (look into the mouth from above), 8+ only for top-down.
- Keep the camera on -Y (in front). Side shots (x > 5) only for the allosteric site.

## 3. Stills first, then patch-range renders
```bash
# one mid-shot still per PLAN tuple, 540x960, 16 samples -> OUT/shot_NN.jpg + OUT/plan.json
blender -b --factory-startup --python ap_scene_s.py -- narration.words.json sts stills 540x960 16
# only some shots (comma list of indices) -> faster review after a fix
blender -b --factory-startup --python ap_scene_s.py -- narration.words.json st21 stills 540x960 16 2,8,9,21,29
# full animation: PNG frames OUT/f_0001.png ...
blender -b --factory-startup --python ap_scene_s.py -- narration.words.json full anim 1080x1920 24
# patch render: only frames a..b (fix one shot without a full re-render)
blender -b --factory-startup --python ap_scene_s.py -- narration.words.json patch17 anim 1080x1920 24 824 919
```
Make a contact sheet of the stills and look at every tile before the full render:
```bash
ffmpeg -y -pattern_type glob -i 'sts/shot_*.jpg' -vf "scale=270:-1,tile=10x4" -frames:v 1 sts_sheet.jpg
```
(On Windows ffmpeg has no glob: use `-framerate 1 -i sts/shot_%02d.jpg`.)
Patch flow: (1) replace exactly one PLAN tuple (old -> new text); (2) render stills of that shot index; (3) render frames a-b of that shot into `patchNN/`; (4) copy `patchNN/f_*.png` over the full render dir (prove with `cmp`); (5) re-encode. Shot frame ranges: `F(t0)` to `F(next t0) - 1`, read `plan.json` `shots`.

## 4. Render cost (measured)
- Mac (Apple silicon, Blender 5.2), 1080x1920, 24 samples EEVEE: ~0.75 s/frame -> 2776 frames ~35 min. Preview 540x960/16: ~0.2 s/frame (181 frames in 41 s).
- Stills pass (37 shots + 2 warm-ups): 1-2 min.
- One Blender at a time per machine (two at once = 2-3x slower each and lock races).

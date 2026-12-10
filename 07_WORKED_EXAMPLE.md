# 07 WORKED EXAMPLE: "I'm an enzyme, and I never get used up"

AP Biology Unit 3 (Cellular Energetics), topics on enzyme catalysis and environmental impacts on enzyme function. 189 words, 22 lines, 46.3 s, 37 shots. Built 2026-12-09 in one evening by a coordinating agent (script, kits, story, camera, finishing) plus a DeepSeek-based agent on a Mac (narration, set, camera fixes, renders, checks) through the task protocol in `09_FREEBUFF_DEEPSEEK_PLAYBOOK.md`.
Real files: `examples/enzyme_inhibitors/` (script, emotions, word times, plan, captions, gate reports, description, notes). Code: `code/`.

## A. Script, facts, emotions
1. `script.txt` (verbatim in `02_SCRIPTING.md`). 189 words.
2. Fact check in `notes.md`: OpenStax *Biology for AP Courses* 6.5 + an AP revision site; independent strict review of all 22 lines -> 22/22 OK (Vmax behaviour, induced-fit wording, turnover hedged with "can").
3. `emotions.json`: hand-set, hook = line 0, twist = line 15, echo = line 21 (values in `02_SCRIPTING.md`).

## B. Narration
```bash
NARR_SPEED=1.35 python narr_mac.py emotions.json narration.mp3   # first try: 52.3 s, 3.46 w/s -> too slow
NARR_SPEED=1.55 python narr_mac.py emotions.json narration_v2.mp3  # NARR_OK 46.0 s, 4.11 w/s, -17.5 LUFS, TP -0.7 (fixed later by the master loudnorm)
```
Transcript check with faster-whisper: 22/22 lines present, 0 substitutions. Word times: `examples/enzyme_inhibitors/narration.words.json`.
Line timing (s): 0 0.00-1.36 | 1 1.52-2.94 | 2 3.32-4.96 | 3 5.30-7.38 | 4 7.66-9.60 | 5 9.94-13.26 | 6 13.72-14.96 | 7 15.32-16.64 | 8 16.98-18.40 | 9 18.70-19.62 | 10 19.96-21.34 | 11 21.70-22.94 | 12 23.06-24.16 | 13 24.44-25.70 | 14 25.92-28.04 | 15 28.56-30.14 | 16 30.52-32.70 | 17 33.06-34.62 | 18 34.78-36.24 | 19 36.72-39.52 | 20 39.82-42.74 | 21 43.34-46.00.

## C. Set, cast, story
- Set: `env.py` (written by the DeepSeek agent from 3 numeric spec tasks: build, fix list, AgX-safe colour pass).
- Cast v4: `simplekit.py` (`pac`, `slice_`, `pellet`), lineup `refs/09_cast_lineup.jpg`.
- Story: `ap_scene_s.py` section "story": 22 blocks, one per script line, every action keyed at `T(line, fraction)`; visemes per word, blinks, idle noise. Full description of each mechanism in `03_MODEL_BUILDING.md` section 5.

## D. Camera: the first 12 PLAN tuples (verbatim from `code/ap_scene_s.py`)
```python
FACE = (0.83, -0.95, 1.5)
POCKET = D(0.9)
(0.0, (3.4, -4.6, 6.2), (1.2, -6.2, 4.0), (0, 0, 2.2), (0, 0, 2.0), 24),          # spiral-ish descent, Enzo big + cell around
(T(0, 0.55), (1.2, -6.4, 2.6), (0.4, -5.4, 2.2), FACE, FACE, 32),                   # face close-up push-in
(T(1), (0.4, -7.0, 8.0), (0.2, -6.2, 7.6), POCKET, POCKET, 30),                     # top-down on the pocket
(T(1, 0.6), (-3.5, -7.5, 6.0), (-2.6, -7.0, 5.6), (0, 0, 3.0), (0, 0, 3.0), 30),
(T(2), (6.5, -7.5, 5.6), (2.5, -8.5, 5.6), (5.0, -0.8, 5.2), (0.5, 0, 5.4), 32),   # track the substrate coming in
(T(2, 0.65), (1.5, -5.5, 3.0), (1.0, -5.0, 3.2), FACE, FACE, 32),                  # Enzo reacts
(T(3), (3.0, -6.5, 6.5), (-1.5, -6.8, 6.5), (0, 0, SITE_Z + 1.2), (0, 0, SITE_Z + 1.0), 30),   # orbit around hovering substrate
(T(3, 0.55), (0.3, -7.0, 5.6), (0.3, -6.4, 5.8), (0, 0, SITE_Z + 1.3), (0, 0, SITE_Z + 1.2), 30),
(T(4), (-0.8, -7.5, 6.0), (-0.4, -6.6, 5.6), (0, 0, SITE_Z + 0.7), (0, 0, SITE_Z + 0.6), 30),  # dock + squeeze
(T(4, 0.6), (1.4, -6.5, 2.4), (0.9, -5.8, 2.4), FACE, FACE, 32),                   # "that's induced fit!"
(T(5), (0.0, -9.5, 5.5), (0.0, -8.0, 5.6), (0, 2.5, 5.0), (0, 2.5, 5.0), 28),       # hill hologram behind
(T(5, 0.55), (2.5, -7.5, 6.5), (1.5, -7.0, 6.2), (0, 3.0, 6.0), (0, 3.0, 5.6), 32),
```
Shot starts (s): 0.00, 0.75, 1.52, 2.37, 3.32, 4.39, 5.30, 6.44, 7.66, 8.82, 9.94, 11.77 (all 37 in `examples/enzyme_inhibitors/plan.json`). Mean shot 1.25 s.

## E. Render, iterate
```bash
blender -b --factory-startup --python ap_scene_s.py -- narration_v2.words.json sts stills 540x960 16       # 37 stills -> refs/10_contact_sheet_v4.jpg
nohup blender -b --factory-startup --python ap_scene_s.py -- narration_v2.words.json full4 anim 1080x1920 24 > full4.log 2>&1 < /dev/null & disown   # 2776 frames
ffmpeg -y -loglevel error -framerate 60 -i full4/f_%04d.png -c:v libx264 -preset medium -crf 14 -pix_fmt yuv420p video.mp4
```
Iterations that mattered:
| Round | Problem seen | Fix |
|---|---|---|
| env v1 | flat brown backdrop, straight pink sticks | numbered fix list: gradient, wavy ER, specks, floor bumps, light energies |
| env v2 | backdrop washed to beige | AgX: emission <= 0.6 and more saturated ramp |
| cams v1 | 7 shots framed empty floor / wrong subject | 7 exact PLAN tuple replacements + stills |
| hook | enzyme ~30% of frame 0 height | camera pushed in for frame 0 |
| v1 shot "snap" | products not visible leaving the pocket | one tuple replaced, frames 824-919 patch-rendered (96 frames) instead of a 35-min full render |
| v2 grade 7.5 | jaw lobes read as "mouse ears" | v3 C-shaped claws (`ap_scene_claw.py` + `molkit.py`), still read as horns |
| v4 | (direction from the channel owner) simple shapes | pac-man disc + pie slices + pellets (`simplekit.py`), new story keys in `ap_scene_s.py` |

## F. Finish and gates
```bash
SFX_DIR=.../sfx2 MUSIC=.../Long_Note_Four.mp3 python finish.py video.mp4 narration_v2.mp3 narration_v2.words.json full/plan.json final.mp4
python gates.py final.mp4 narration.words.json script.txt
```
Measured on the v4 final (`gates.py`, same numbers as the v2/v3 finals since audio and timing are shared): 1080x1920, 60/1, 2776 frames, 46.27 s; **-14.1 LUFS, TP -1.3 dBTP**; 4.11 w/s; first word 0.00 s; max gap 0.60 s (the beat before the echo line); hook frames luma 137 / saturation 117 (0-255); vis_check frames pass. The channel's own gate passed v2 at 86/100 but v4 at only 71/100: its scene-cut detector found the first cut at 18.7 s on v4, because the v4 shots (blue disc, same warm set, similar framing) change too little between cuts to register. Lesson: make every cut visibly different (subject size x2 or more, or a new subject, or a new angle > 45 deg), and check cut detection with `ffmpeg -i final.mp4 -vf "select='gt(scene,0.25)',showinfo" -f null - 2>&1 | grep -c pts_time` (aim: at least half the shot count; v4 gives 6 of 37 at 0.25 and 32 at 0.15, i.e. the cuts exist but are soft). Captions: `examples/enzyme_inhibitors/caps.ass` (2-3 word groups, key terms red, 8 teaching labels).
Upload package: `examples/enzyme_inhibitors/description.md` (title, description with repost CTA, music credit, hashtags, pinned-comment idea). Not uploaded at snapshot time.

## G. Stills (refs/, what to notice)
See `refs/README.md`. Key ones: `01_hook_wide.jpg` (frame-0 style: hero big in the set), `02_face_closeup.jpg` (face >= 1/3 width, readable expression), `04_docked_induced_fit.jpg` (slice tip in the mouth, jaw closed), `06_inhibitor_blocks_site.jpg` (red look-alike in the mouth, angry face), `08_pocket_warped_sad.jpg` (squashed body, twisted jaw, sad face), `10_contact_sheet_v4.jpg` (all 37 shots).

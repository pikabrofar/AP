# AGENT QUICKSTART: make one AP Short

Do these steps in order. Each ends with a check; do not start the next step until it passes. Details live in the numbered docs.

## 0. Setup (once, ~15 min)
1. Install Blender 5.2 (4.2+ works), ffmpeg 6+ (libx264, libass), Python 3.10+ venv with `chatterbox-tts torch faster-whisper soundfile numpy`.
2. Get a reference voice clip you own or may clone (10-20 s, clean) -> `voice/ref_voice.wav` next to `code/narrate_local.py`. Get a CC0 SFX library (LaSonotheque / BigSoundBank) arranged as `sfx2/<category>/<name>.wav`, and one CC BY music bed (e.g. Kevin MacLeod "Long Note Four"). Install Arial Rounded MT Bold or change the font in `finish.py`.
3. Smoke tests:
```bash
blender -b --factory-startup --python code/hello_scene.py -- hello.png 540x960 16 2>&1 | grep -E "HELLO_SCENE OK|Error"
blender -b --factory-startup --python code/chars_v2.py -- audit 2>&1 | grep -E "AUDIT OK|Error"
blender -b --factory-startup --python code/simplekit.py -- simple lineup.png 2>&1 | grep -E "SIMPLE OK|Error"   # compare with refs/09_cast_lineup.jpg
python code/gates.py --selftest                                   # SELFTEST OK
```

## 1. Pick and script (~30 min)
4. Pick a row from `08_AP_TOPIC_BANK.md`. Create `videos/<slug>/`, copy `code/*.py` into `videos/<slug>/src/`, rename `ap_scene_s.py` to `<slug>_scene.py`.
5. Write `script.txt` with the beat sheet in `02_SCRIPTING.md` (180-200 words, line 0 = "I'm a/an ...", exam-tip line, echo-flip). Score it 10/10 on the rubric.
6. Fact check (`01_PEDAGOGY.md`): 2 sources per claim in `notes.md`, then an independent line-by-line review -> 100% OK.
7. `python src/emotion_tags.py tag .` then hand-fix `emotions.json` (hook / twist / echo).

## 2. Voice (~10 min on Apple silicon, ~20 min CPU)
8. `NARR_SPEED=1.55 python src/narr_mac.py emotions.json narration.mp3` -> `NARR_OK ... wps 4.1-4.5`. Run the word check in `05_AUDIO.md` -> `WORDS_OK`. Adjust NARR_SPEED or words until 45-50 s.

## 3. Characters, set, story, camera (~2-3 h)
9. Characters: reuse `simplekit` shapes or add one with the pattern in `03_MODEL_BUILDING.md` section 4. Map each role to a silhouette whose geometry is the mechanism. Render a lineup; check all faces at "shocked" and "open".
10. Set: `env.py` (cell) or a variant built with the same recipe (`04_SETS_AND_CAMERA.md` section 1).
11. Story: in `<slug>_scene.py` replace the cast block and the `# ---------- story ----------` block. One block per script line, every action keyed at `T(line, fraction)`; keep the viseme/blink/idle/camera/bloom/output sections as they are.
12. Camera: write the PLAN list (one tuple per shot, 30-40 shots, presets in `04_SETS_AND_CAMERA.md`). Shot 1 = descent onto the hero, cut by 0.8 s, face close-up by 3 s.
13. Stills: `blender -b --factory-startup --python src/<slug>_scene.py -- narration.words.json sts stills 540x960 16` -> `STILLS OK N`; tile them into `sts_sheet.jpg`; look at every tile against checklist items 23-39. Fix and re-render only the changed shots (comma list) until all pass.

## 4. Render and finish (~1 h, mostly waiting)
14. Full render from a normal terminal (not the agent's tool shell): `nohup blender ... full anim 1080x1920 24 > full.log 2>&1 < /dev/null & disown`. Check with short commands: `ls full | grep -c ^f_`, `grep -E "ANIM OK|Traceback" full.log`.
15. Encode: `ffmpeg -y -loglevel error -framerate 60 -i full/f_%04d.png -c:v libx264 -preset medium -crf 14 -pix_fmt yuv420p video.mp4`.
16. Edit `finish.py`: `RED` (exam terms), `LAB` (4-8 labels: line, fraction, text, color), `sfx` (one real sound per visible action). Run `SFX_DIR=... MUSIC=... python src/finish.py video.mp4 narration.mp3 narration.words.json full/plan.json final.mp4` -> `FINISH OK`.

## 5. Gate and package (~20 min)
17. `python src/gates.py final.mp4 narration.words.json script.txt` -> `GATES PASS`; `vis_check.py <gate dir> --frames` -> pass; make and look at a 1 fps contact sheet of `final.mp4`.
18. Walk the 60-item checklist in `10_MISTAKES_AND_CHECKS.md`. Fix any "no".
19. Write `description.md` (title = line 0 + #subject tag, takeaways that are a subset of the script, CTA with repost, music credit, hashtags). No AI label.
20. Delete `full/ patch*/ sts/` after publishing.

If you are a DeepSeek agent driven by a coordinator, you will receive these steps as small tasks in the formats of `09_FREEBUFF_DEEPSEEK_PLAYBOOK.md`; answer line 1 PASS/FAIL plus the exact grep output.

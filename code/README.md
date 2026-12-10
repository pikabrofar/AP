# code/

| File | Runs in | What it does | Test / OK line |
|---|---|---|---|
| `chars_v2.py` | Blender | Character kit: modeled faces with 10 expressions, 4 visemes, blink (shape keys); mesh helpers (`mat`, `tube_mesh`, `ell_mesh`, `rbox`, `revolve`) | `-- audit` -> `AUDIT OK` |
| `molkit.py` | Blender | Gumdrop molecule bodies with chars_v2 faces (`mol(kind=plain/enzyme/spiky)`), skin/face materials, `_obj`, `_ell` helpers. Used by simplekit and by the v3 claw build | `-- lineup out.png` -> `MOLKIT OK` |
| `simplekit.py` | Blender | **v4 shapes**: `pac` (pac-man enzyme + jaw + active site + allosteric ring), `slice_` (pie slice), `pellet` (sphere, optional spikes); face mounting `unroll` / `onto_sphere` | `-- simple out.png` -> `SIMPLE OK` |
| `env.py` | Blender | `build_env(seed)` the warm cell set | `env_test.py` renders a still (edit `OUT`) |
| `ap_scene_s.py` | Blender | **The v4 enzyme Short**: set + cast + story keyed to word times + visemes/blinks/idle + 37-shot PLAN camera + bloom + stills/anim output | `-- words.json OUT stills 540x960 16` -> `STILLS OK 37`; `... anim 1080x1920 24 [a b]` -> `ANIM OK` |
| `ap_scene_claw.py` | Blender | v3 build with molkit claws (kept as a reference for blob-style characters) | same args |
| `hello_scene.py` | Blender | Smallest correct scene (2 characters, faces, light, bloom, warm-ups) | `-- out.png 540x960 16` -> `HELLO_SCENE OK` |
| `emotion_tags.py` | Python | Tag lines with emotions, emotion -> TTS params, per-line Chatterbox render | `--selftest` |
| `narrate_local.py` | Python (venv) | Chatterbox clone / Kokoro TTS, whisper word timing, alignment | needs `voice/ref_voice.wav` |
| `narr_mac.py` | Python (venv) | Wrapper: per-line emotion render + word timing -> `out.mp3`, `out.words.json` | `NARR_OK ... wps` |
| `finish.py` | Python + ffmpeg | Captions (ASS), teaching labels, SFX cues, music ducking, two-pass loudnorm, grade, encode | `FINISH OK` |
| `gates.py` | Python + ffmpeg | Standalone gates (format, length, pace, gaps, loudness, hook luma/sat, word match) | `--selftest`; `GATES PASS` |
| `vis_check.py` | Python + ffmpeg | Frame-layer visual QA (`--frames`): magenta/missing textures, flat frames, subject off-frame, `vis_sheet.jpg` | `--selftest`; `"pass": true` |
| `fbwait.sh` | bash | Poll the task bridge for a result (`MAC=user@host`) | prints the result or TIMEOUT |

Env vars: `AP_SCRIPT` (script path for the scene files, default `../script.txt`), `SFX_DIR`, `MUSIC` (finish.py), `NARR_SPEED`, `NARR_TAKES`, `BLENDER` (vis_check scene layer, unused for AP).
Notes: `chars_v2.py` was written for the channel's character videos (its header mentions those); for AP Shorts only the face system and mesh helpers are used. `vis_check.py --scene` expects the channel's character renderer (not included); use `--frames` only.

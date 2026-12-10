# AP Shorts in Blender: character-driven science explainers

This repo holds what an AI agent needs to make **45-60 s vertical AP-subject Shorts** in our Blender style: animated 3D science objects (enzymes, molecules, organelles, forces, graphs) with **modeled faces**, a first-person character who *is* the concept, and real on-screen mechanisms rather than talking heads.

It is written for an agent working in Blender (tested with DeepSeek-based agents driven by small exact tasks). If you read only this repo, you should be able to ship a new AP Short at the same quality as the worked example.

**Status:** snapshot of the AP Biology Short *"I'm an enzyme, and I never get used up"* (enzymes + competitive vs noncompetitive inhibition), taken 2026-12-09 23:15. Included: **v4 "simple shapes" build, first finished cut** (pac-man enzyme, pie-slice substrate/inhibitor, pellet products, spiky noncompetitive inhibitor): code, script, emotions, word timings, 37-shot plan, captions, preview stills and frames of the finished v4 video (46.3 s, `code/gates.py` GATES PASS: -14.1 LUFS, -1.3 dBTP, 4.11 w/s). Not yet uploaded and may still get polish passes. `examples/enzyme_inhibitors/gate.json` / `vis_report.json` are the channel gate and frame QA on the v4 final (pass; see the cut-detection note in 07_WORKED_EXAMPLE.md); `caps.ass` is from the v3 finish (same timings; v4 only shrinks the last label to 60 px). See "Refreshing" below.

## Reading order

| # | File | Time | What you get |
|---|---|---|---|
| 1 | `AGENT_QUICKSTART.md` | 5 min | The exact steps to make one AP Short, start to finish |
| 2 | `00_STYLE_BIBLE.md` | 10 min | Binding look/sound/pace numbers |
| 3 | `01_PEDAGOGY.md` | 8 min | How to teach in 45 s: character = concept, conflict = misconception, show the mechanism |
| 4 | `02_SCRIPTING.md` | 10 min | 180-200 word template, beat sheet, the full example script, rubric |
| 5 | `03_MODEL_BUILDING.md` | 15 min | Shape language, faces, kits (`code/simplekit.py`), animating docking/blocking/warping |
| 6 | `04_SETS_AND_CAMERA.md` | 8 min | The cell set, camera presets, PLAN tuple format, patch renders |
| 7 | `05_AUDIO.md` | 8 min | Narration with per-line emotion, word timing, SFX, music, loudness |
| 8 | `06_PIPELINE.md` | 10 min | Every command in order, Mac vs Windows, gates |
| 9 | `07_WORKED_EXAMPLE.md` | 15 min | The enzyme Short end to end with real files |
| 10 | `08_AP_TOPIC_BANK.md` | browse | 70+ ready concepts across AP subjects: cast, shapes, conflict, mechanism, exam tip, hook |
| 11 | `09_FREEBUFF_DEEPSEEK_PLAYBOOK.md` | 8 min | How to drive a DeepSeek agent with small exact tasks |
| 12 | `10_MISTAKES_AND_CHECKS.md` | 10 min | Top mistakes + 60-item pre-publish checklist |

## Layout
```
code/        Blender + audio + finishing scripts (all text, standalone; see code/README.md)
examples/enzyme_inhibitors/   real files of the worked example (script, emotions, word times, plan, captions, gates, description)
examples/freebuff_bridge/     the task protocol, templates and log used to drive the DeepSeek agent
refs/        12 small stills we rendered, captioned in refs/README.md
```

## Not included on purpose
No video, audio, voice reference, music, sound effects, fonts or .blend files. Where a step needs one, the docs name what to use and its license. Everything here is original work of the channel; AP course topics are referred to by unit/topic name only.

## Refreshing the snapshot (for maintainers)
1. Copy the newest `src/*.py` of the AP video over `code/` (keep the `AP_SCRIPT`, `SFX_DIR`, `MUSIC` env edits in `ap_scene_s.py` / `finish.py`).
2. Copy `script.txt`, `emotions.json`, `narration*.words.json`, `plan.json`, `_fin/caps.ass`, `gate/gate.json`, `gate/vis_report.json`, `description.md` into `examples/<slug>/`.
3. Re-grab stills (<= 200 KB each) into `refs/`, update `refs/README.md` and the Status line above.
4. Run the secret/PII scan in `10_MISTAKES_AND_CHECKS.md` section C before committing.

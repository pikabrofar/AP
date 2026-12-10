# notes: AP Bio Short "I'm an enzyme, and I never get used up" (enzymes + competitive vs noncompetitive inhibition)

## Concept
AP Biology Unit 3 (Cellular Energetics), CED topics 3.2 Enzyme Catalysis and 3.3 Environmental Impacts on Enzyme Function.
First-person enzyme "Enzo": active site, shape/charge complementarity, induced fit, lowers activation energy, unchanged + reusable,
competitive inhibitor (active site; beaten by more substrate), noncompetitive inhibitor (allosteric site; shape change; more substrate can't fix).
Ending = echo-flip of line 1 ("...I never get used up. I just get blocked."). No CTA in the video (classic rule); CTA with repost in description.md.

## Fact check
- OpenStax Biology for AP Courses 6.5 Enzymes: https://openstax.org/books/biology-ap-courses/pages/6-5-enzymes (competitive = active site, noncompetitive = allosteric site, induced fit, activation energy)
- Save My Exams AP Bio enzyme inhibition: https://www.savemyexams.com/ap/biology/college-board/20/revision-notes/unit-3-cellular-energetics/enzymes-and-activity/enzyme-inhibition/
- Kinetics: competitive leaves Vmax unchanged (overcome by substrate), noncompetitive lowers Vmax (not overcome) - standard; Freebuff independent strict review (task 013) 22/22 OK.
- Wording choices: "almost like a key in a lock" then corrected by induced fit; "thousands of times a second" = "can" (turnover varies widely).

## Pipeline (who did what)
| step | who | file |
|---|---|---|
| script, emotion tags (emotion_tags.py, hand-set per line), fact check | Claude | script.txt, emotions.json |
| narration: Chatterbox clone (reference voice), per-line emotion params, NARR_SPEED 1.55, whisper word timing | Freebuff ran it on the Mac (tasks 002/004), Claude wrote narr_mac.py wrapper | narration_v2.mp3, narration_v2.words.json |
| narration verification (whisper transcript vs script) | Freebuff (006) | - |
| molecule character kit (chars_v2 face generator on gumdrop bodies; enzyme jaws/active site/allosteric ring; spiky inhibitor) | Claude | src/molkit.py |
| cell set (backdrop gradient, ER ribbons, mitochondria, molecules, specks, floor bumps, lights) | Freebuff wrote env.py from numeric specs (003, 005, 007) | src/env.py |
| story animation, 37-shot drone camera plan, visemes/blinks/expressions keyed to word times | Claude | src/ap_scene.py |
| camera fixes (8 tuple replacements) | Freebuff (008, 009) | src/ap_scene.py |
| hook frames + luma/sat gate, progress sheets | Freebuff (009, 011, 012) | - |
| full render 1080x1920 60 fps EEVEE (Mac Blender 5.2.2, ~0.75 s/frame) | started by Freebuff (010); its background job got killed when its tool returned; Claude resumed over SSH | - |
| encode | Freebuff (014) | video.mp4 |
| captions (2-3 word groups, active word yellow, key terms red), teaching labels, SFX (sfx2 CC0), music bed ducked, -14 LUFS | Claude | src/finish.py |
| review, grades, gates | Claude | contact_sheet.jpg |

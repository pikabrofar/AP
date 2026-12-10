# 06 PIPELINE: exact commands in order

## 0. Tools
| Tool | Version used | Notes |
|---|---|---|
| Blender | 5.2 (Mac 5.2.2, Windows 5.2.x); 4.2+ works (engine name differs, handled in code) | headless `-b --factory-startup` |
| Python 3.10+ venv for audio | `chatterbox-tts`, `torch`, `faster-whisper`, `soundfile`, `numpy` | Blender scripts use Blender's own Python, no extra packages |
| ffmpeg / ffprobe | 6+ with libx264, libass | captions are burned with the `ass` filter |
| Font | Arial Rounded MT Bold (or any heavy rounded sans; change the `Style:` lines in `finish.py`) | not included |

Blender binary: Mac `/Applications/Blender.app/Contents/MacOS/Blender`; Windows `"C:\Program Files\Blender Foundation\Blender 5.2\blender.exe"`. Below, `blender` means that path.

## 1. Folder layout for one video
```
videos/<slug>/
  script.txt  emotions.json  notes.md  description.md
  narration.mp3  narration.words.json
  src/        <- copy of code/*.py (scene file renamed <slug>_scene.py)
  sts/        <- stills (shot_NN.jpg, plan.json)
  full/       <- f_0001.png ... (delete after publish)
  patchNN/    <- patch renders
  video.mp4  final.mp4  _fin/ (caps.ass, mix.wav)
```
`<slug>_scene.py` reads `../script.txt` relative to itself (or `AP_SCRIPT=/path/script.txt`).

## 2. Steps
```bash
cd videos/<slug>
# 1. script + fact check (02_SCRIPTING.md, 01_PEDAGOGY.md)
wc -w script.txt                                   # 180-200
# 2. emotion tags, then hand-fix
python src/emotion_tags.py tag .                   # -> emotions.json
# 3. narration + word timing (audio venv)
NARR_SPEED=1.55 python src/narr_mac.py emotions.json narration.mp3 | grep NARR_OK     # wps 4.1-4.5
# 4. word check (05_AUDIO.md section 2) -> WORDS_OK
# 5. kit lineup still (new character shapes only)
blender -b --factory-startup --python src/simplekit.py -- simple lineup.png 2>&1 | grep -E "SIMPLE OK|Error|Traceback"
# 6. stills, one per shot, then LOOK at every tile
blender -b --factory-startup --python src/<slug>_scene.py -- narration.words.json sts stills 540x960 16 2>&1 | grep -E "STILLS OK|Error|Traceback"
ffmpeg -y -framerate 1 -i sts/shot_%02d.jpg -vf "scale=270:-1,tile=10x4" -frames:v 1 sts_sheet.jpg
# 7. fix shots (edit PLAN tuples / story keys), re-render only those stills (comma list), repeat until every tile passes 10_MISTAKES_AND_CHECKS.md
# 8. full render (35 min on the Mac): LAUNCH OUTSIDE THE AGENT SHELL (see section 3)
nohup blender -b --factory-startup --python src/<slug>_scene.py -- narration.words.json full anim 1080x1920 24 > full.log 2>&1 < /dev/null & disown
ls full | grep -c '^f_'                             # poll; done when = frames in full/plan.json
grep -E "ANIM OK|Error|Traceback" full.log
# 9. (optional) patch one shot: render a..b into patchNN/, copy over full/, cmp to prove
cp patch17/f_*.png full/ && for f in patch17/f_*.png; do cmp -s $f full/$(basename $f) || echo DIFF $f; done
# 10. encode frames
ffmpeg -y -loglevel error -framerate 60 -i full/f_%04d.png -c:v libx264 -preset medium -crf 14 -pix_fmt yuv420p video.mp4
ffprobe -v error -show_entries stream=width,height,r_frame_rate,nb_frames:format=duration -of csv=p=0 video.mp4   # 1080,1920,60/1,<frames>
# 11. captions + labels + SFX + music + loudness -> final.mp4 (edit RED, LAB, sfx list in finish.py first)
SFX_DIR=/path/sfx2 MUSIC=/path/Long_Note_Four.mp3 python src/finish.py video.mp4 narration.mp3 narration.words.json full/plan.json final.mp4   # FINISH OK
# 12. gates
python src/gates.py final.mp4 narration.words.json script.txt          # GATES PASS
mkdir -p gate && cp final.mp4 gate/video.mp4 && cp narration.mp3 narration.words.json script.txt gate/
python src/vis_check.py gate --frames; cat gate/vis_report.json        # "pass": true; look at gate/vis_sheet.jpg
ffmpeg -y -i final.mp4 -vf "fps=1,scale=216:-1,tile=8x6" -frames:v 1 contact_sheet.jpg   # look at it
# 13. description.md (00_STYLE_BIBLE.md section 10) and the 60-item checklist
# 14. after publish: rm -rf full patch* sts   (frames fill disks fast)
```

## 3. Mac vs Windows, and agent shells
| Topic | Mac | Windows |
|---|---|---|
| Blender path | `/Applications/Blender.app/Contents/MacOS/Blender` | `C:\Program Files\Blender Foundation\Blender 5.2\blender.exe` |
| Render speed (1080x1920, 24 samples) | ~0.75 s/frame (Apple silicon) | depends on GPU; measure 10 frames first |
| Background job | `nohup <cmd> > log 2>&1 < /dev/null & disown` | PowerShell `Start-Process -NoNewWindow -FilePath blender.exe -ArgumentList ... -RedirectStandardOutput full.log` |
| Process check | `pgrep -x Blender` (exact name) | `tasklist | findstr /i blender.exe` |
| Glob in ffmpeg | `-pattern_type glob -i '*.jpg'` works | no glob: use `%02d` patterns |
| Torch device | `mps` | `cpu` (or cuda) |
| Paths in Python | forward slashes fine | escape `:` in the `ass=` filter path (`finish.py` does it) |

**Background jobs must be launched outside the AI agent's tool shell.** Agent tools often kill child processes when the tool call returns, and cut any foreground command at ~5 min. A render started with `nohup ... &` from inside such a tool died at frame 276 of 2776. Launch long jobs (full render, long narration) from a normal terminal or over SSH; the agent only *checks* them with short commands (`ls full | grep -c f_`, `grep -E "ANIM OK|Error" full.log`, each < 4 min).
- Never wait on "Blender is idle" if more renders are planned; wait on a specific output file (frame count or the `ANIM OK` line).
- `pgrep -f "some text"` matches your own polling shell; use `pgrep -x Blender`.
- Throwaway Python in `/tmp`: strip `/tmp` from `sys.path` first (a stray `/tmp/inspect.py` shadowed the stdlib).
- Blender prints its banner and "Blender quit" after your script: grep for the OK line, never `tail -3`.
- One Blender per machine at a time.

## 4. Gates summary (all must pass)
| Gate | Command | Pass |
|---|---|---|
| Format | ffprobe | 1080x1920, 60/1, h264 yuv420p, aac 48 kHz |
| Duration / pace | `gates.py` | 38-60 s (aim 45-50), 4.1-5.05 w/s, first word <= 0.3 s, max gap <= 0.65 s |
| Loudness | `gates.py` / ebur128 | -14 +-1 LUFS, TP <= -1.0 dBTP |
| Hook frames | `gates.py` | frames 0-2 s luma >= 75, saturation >= 25, not flat |
| Script | `gates.py ... script.txt` | 170-210 words, script words = words.json words |
| Frame QA | `vis_check.py <dir> --frames` | `"pass": true` (no magenta/missing textures, no flat frames, subject not off-frame) |
| Eyes | contact sheet + every still | 10_MISTAKES_AND_CHECKS.md visual items |
| Facts | independent review | 100% OK |
(`vis_check.py --scene` is built for the channel's character renderer and is not used for AP videos; its frame layer is generic.)

# 10 MISTAKES AND CHECKS

## A. Top mistakes (each happened on this channel or this project)
| # | Mistake | Guard |
|---|---|---|
| 1 | Binding parts that read as ears/horns (protrusions) instead of a pocket | Binding site = a cut-out in the silhouette (pac-man mouth), partner = matching wedge |
| 2 | Cartoon that only talks; mechanism not shown | Every line has an on-screen event at its own word time (list it in notes.md) |
| 3 | Flat or decal faces; hand-modeled faces | Faces only from chars_v2 via simplekit/molkit; check close-ups at shocked + open viseme |
| 4 | One expression all video / face doesn't match the line | `expr()` per line from emotions.json; hold >= 3 frames |
| 5 | Slow opening: no motion, tiny hero, dark frame 0 | Frame 0 wide + hero >= 1/3 frame, camera moving, first cut <= 0.8 s, face by 3 s, luma >= 75 |
| 6 | Narration too slow (3.46 w/s) or too fast (> 5.05) | Measure wps after narration; NARR_SPEED ~1.55 for 4.1-4.3 w/s |
| 7 | Flat delivery (one setting for all lines) | emotions.json per line; per-line render |
| 8 | AgX washing colored emission to beige | Backdrop emission <= 0.6, saturated ramp; final eq saturation 1.35 |
| 9 | Rainbow bloom garbage on first frames (Blender 5.2) | 2 warm-up renders before real renders (scene file does this) |
| 10 | Long render killed with the agent's tool call | Launch long jobs outside the agent shell; agent only checks |
| 11 | Waiting on "Blender idle" while more renders are queued | Wait on a specific output file / log line |
| 12 | Full re-render to fix one shot (35 min) | Patch-range render of that shot's frames, copy over, cmp |
| 13 | Synthesized beeps / meme SFX ripped from video sites | Real CC0 recordings only, only on on-screen actions |
| 14 | Spoken CTA or recap at the end | Exam-tip line, then echo-flip, nothing after |
| 15 | Copying course-framework text into script/captions | Own words; official term names only; cite unit/topic names |
| 16 | Unhedged variable numbers ("thousands per second, always") | "can", "about", "most" |
| 17 | Two concepts in one Short | Split into two Shorts |
| 18 | Labels with wrong spelling / hyphenation of terms | Spell as the course framework does; check each label |
| 19 | Captions running off the 1080 frame | <= 3 words and <= 15 letters per group; > 11-letter words at 84 px |
| 20 | AI/altered-content label set at upload | Never set it; the channel owner decides |
| 21 | Keys or personal data committed | Secret/PII scan (section C) before every commit |
| 22 | Disk filled by frame folders | Delete full/, patch*/, sts/ after publish |
| 23 | Caption block covering the face (v3 frame 0) | Keep faces above ~58% of frame height in close-ups (captions sit at ~62-68%); check every face shot with captions burned in |
| 24 | Cuts too similar to register (v4: same blue disc, same set; a cut detector saw the first cut at 18.7 s) | Each cut changes subject size x2+, subject, or angle > 45 deg; scene-detect count (scene > 0.25) >= half the shot count |

## B. 60-item pre-publish checklist (each needs a yes; command or test given)
`$V` = the video folder. `S` = `$V/script.txt`, `W` = `$V/narration.words.json`.

**Script and facts**
1. 180-200 words: `wc -w < $S`
2. 18-24 lines: `grep -c . $S`
3. Line 0 starts "I'm a"/"I'm an": `head -1 $S | grep -E "^I'm an? "`
4. Line 0 <= 10 words: `head -1 $S | wc -w`
5. Last line starts with line 0: `python -c "L=[l.strip() for l in open('$S') if l.strip()];print(L[-1].startswith(L[0]))"` -> True
6. Exam-tip line present: `grep -c "remember for the exam" $S` = 1
7. 4-8 term lines: `grep -cE "That's (called )?" $S` between 2 and 8 (plus labels)
8. No banned openers: `grep -iE "did you know|POV|in this video|today we|part [0-9]|my name is" $S` empty
9. No CTA in script: `grep -iE "follow|subscribe|like and|repost" $S` empty
10. Every claim listed with 2 sources: eyes on `$V/notes.md` "Fact check" (URL per claim)
11. Independent review 100% OK: review result file says PASS
12. No framework text pasted: compare suspicious sentences against the framework; own words only
13. Hedged numbers: `grep -nE "[0-9]|thousand|million|always|never" $S` -> each one justified in notes.md
14. One concept only: the cast list in notes.md has one hero

**Narration**
15. emotions.json has one entry per line: `python -c "import json;print(len(json.load(open('$V/emotions.json'))))"` = `grep -c . $S`
16. hook/twist/echo flags set: `grep -c '"hook": true' $V/emotions.json` = 1, same for twist and echo
17. NARR_OK printed: narration log
18. Word count matches: `gates.py` words_match ok
19. wps 4.1-5.05: `gates.py` wps ok
20. First word <= 0.3 s: `gates.py` first_word ok
21. Max gap <= 0.65 s (<= 0.4 except twist/echo beats): `gates.py` max_gap ok
22. Science terms pronounced right: transcript check, 0 substitutions on terms

**Models and scene**
23. Kit lineup still printed SIMPLE OK (or your kit's OK) and looked at
24. Every character has a chars_v2 face: `grep -c "_face(" $V/src/simplekit.py` >= number of character functions
25. Binding geometry fits: still of the docked shot shows the partner inside the cut-out, no intersection
26. Mimic villain = same silhouette, different color (if the concept has one)
27. Glow only on parts named in the current line: eyes on stills
28. Expressions per line: `grep -c "expr(" $V/src/*_scene.py` >= number of lines
29. Visemes on the narrator only; mouth closed in gaps: close-up still in a pause shows a closed mouth
30. Blinks every 2.4-3.6 s: `grep -n "2.4 + rnd.random() \* 1.2" $V/src/*_scene.py`
31. Idle noise on all bodies: `grep -c "idle(" $V/src/*_scene.py` >= 3
32. Off-stage objects at OFF, never visible: eyes on stills (no stray characters)

**Camera and render**
33. Shot count 30-40 for 45-50 s: `python -c "import json;print(len(json.load(open('$V/sts/plan.json'))['shots']))"`
34. First cut <= 0.8 s and cuts are detectable: `plan.json` shots[1]; `ffmpeg -i $V/final.mp4 -vf "select='gt(scene,0.25)',showinfo" -f null - 2>&1 | grep -c pts_time` >= half the shot count (v4: 6/37 = too soft)
35. Mean shot 1.2-1.5 s: `end / len(shots)` from plan.json
36. Face close-up by 3 s: still of the shot starting before 3 s shows a face >= 1/3 width
37. No two moving shots on the same subject back to back: read the PLAN list
38. Every still looked at; contact sheet saved: `test -f $V/sts_sheet.jpg`
39. Frame 0 wide, hero >= 1/3 frame, no title bar: `ffmpeg -i $V/final.mp4 -frames:v 1 f0.jpg` and look
40. Engine/size/fps: log shows EEVEE, `ffprobe` 1080x1920 60/1
41. Full frame count = plan frames: `ls $V/full | grep -c ^f_` = `plan.json` frames
42. No Traceback in logs: `grep -c Traceback $V/*.log` = 0
43. No rainbow/garbage first frames: look at f_0001-f_0003
44. Patch frames proven: `cmp` loop prints nothing

**Finish**
45. Captions red list = exam terms: `grep -n "^RED" $V/src/finish.py`
46. Labels = 4-8 exam terms, timed to their lines: `grep -n "^LAB" -A3 $V/src/finish.py`
47. Captions fit the frame and never cover a face: look at the longest-word frame and every face close-up in the final
48. SFX only real CC0 files from your library: every path in the sfx list exists under `$SFX_DIR`
49. Every SFX on a visible action: read the sfx list against the story keys
50. Music credited: `grep -c "Kevin MacLeod\|Attribution 4.0\|creativecommons" $V/description.md` = 3 (or your bed's credit)
51. FINISH OK printed

**Gates**
52. `python gates.py $V/final.mp4 $W $S` -> GATES PASS
53. LUFS -14 +-1 and TP <= -1.0 (in gates)
54. Hook frames luma >= 75, sat >= 25 (in gates)
55. `vis_check.py <gate dir> --frames` -> "pass": true
56. No silence >= 0.4 s outside beats: `ffmpeg -i $V/final.mp4 -af silencedetect=n=-40dB:d=0.65 -f null - 2>&1 | grep -c silence_start` = 0
57. Contact sheet of the final looked at: `test -f $V/contact_sheet.jpg`

**Upload text and hygiene**
58. description.md: title <= 70 chars, CTA includes repost, claims subset of script: `grep -ci repost $V/description.md` >= 1
59. No AI wording / label: `grep -iE "\bAI\b|generated|synthetic" $V/description.md` empty; altered-content setting untouched
60. No secrets/PII in the folder: run section C on `$V` -> empty

## C. Secret / PII scan (run before every commit and on every video folder)
```bash
grep -rIEn "sk-[A-Za-z0-9_-]{16,}|gsk_[A-Za-z0-9]{10,}|AIza[0-9A-Za-z_-]{20,}|nvapi-[A-Za-z0-9_-]{10,}|gh[opsu]_[A-Za-z0-9]{20,}|xox[bp]-|Bearer [A-Za-z0-9._-]{12,}|ZK_[A-Z]+=[^ ]{6,}|hf_[A-Za-z0-9]{20,}|password *[=:]" .
grep -rIEn "[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[a-z]{2,}" . | grep -v noreply@
grep -rIEn "\b(192\.168|10\.[0-9]+|172\.(1[6-9]|2[0-9]|3[01]))\.[0-9]+\.[0-9]+\b" .
find . -name "*.env" -o -name "*.keys*" -o -name "*.wav" -o -name "*.mp3" -o -name "*.mp4" -o -name "*.ttf" -o -name "*.blend"
```
All four must print nothing (except `noreply@` attribution lines, which the second grep drops). Also grep for your own machine usernames and personal names.

# 09 DRIVING A DEEPSEEK-BASED AGENT ("Freebuff") WITH SMALL EXACT TASKS

The worked example was built by a coordinating agent on one machine sending numbered task files to a DeepSeek-based coding agent ("Freebuff") on the render Mac. 22 tasks (001-022): 20 passed first try, 1 failed for a process-model reason (background job killed, not logic), 1 was blocked by the coordinator's own scheduling; one passing task (020) executed a design that turned out wrong (the coordinator's spec, not the agent). Full log: `examples/freebuff_bridge/FREEBUFF_LOG.md`; protocol: `examples/freebuff_bridge/README_FOR_FREEBUFF.md`; templates: `examples/freebuff_bridge/TASK_TEMPLATES.md`.

## 1. Protocol (file bridge)
```
~/freebuff_bridge/inbox/NNN_title.md        task (coordinator writes)
~/freebuff_bridge/outbox/NNN_title.result.md  result (agent writes), task renamed to .md.done
~/freebuff_bridge/outbox/NNN_title.blocked.md question if blocked
~/freebuff_bridge/outbox/HEARTBEAT.txt        "date waiting" at each idle wait
~/freebuff_bridge/work/                       all work files
```
Standing loop: when the inbox is empty the agent runs a blocking wait (up to 10 min) for a new `*.md`, then repeats; it stops only on a task saying "stop loop". The coordinator sends tasks over SSH (`code/fbwait.sh NNN_title 20` polls for the result every 15 s; set `MAC=user@host`).
Expect ~1-5 min latency per task from the agent's own turn cycle. If it goes silent (no HEARTBEAT update), a human pastes one nudge line into its app: "Read ~/freebuff_bridge/README_FOR_FREEBUFF.md and run the standing loop."

## 2. What works (ranked by reliability)
1. **Exact old -> new text replacement**, one per bullet, proven with `grep -F -c "<new>" file` = 1. Near 100% (task 008: 7/7; 015: 2/2; 017: 1/1; 020: 2/2).
2. **Run this exact command and report this exact OK line** (`grep -E "OK_LINE|Error|Traceback"`). Near 100%.
3. **Write one new file from a numbered numeric spec** (every color, range, count, strength explicit; the return value named; a test still + OK line). Faithful, but only as good as the numbers (env.py v1 was correct and dull: the spec was dull).
4. **Simple visual yes/no questions about its own renders** ("does the slice sit between the claws, any intersection?"). Reliable as a pre-filter; always look yourself before shipping.
5. Measured-number reports (LUFS, TP, duration, luma, frame count) that you re-measure once yourself: matched every time.
Weak: vague art direction ("make it nicer"), multi-file refactors, design decisions, anything longer than its ~5 min command limit.

## 3. Rules every task carries
- ONE folder; the exact files it may create; "do not edit X" for every neighbour file; "do not touch <dir>" for running renders.
- The exact command, and the exact OK line to grep for. Never `tail -N` (Blender prints its banner and "Blender quit" after the script).
- Result format: line 1 = PASS or FAIL, then the grep output, then the measured numbers asked for.
- Visual work: ask for a still at 540x960, 16 samples, to a named path; copy it back and look at it before sending the next task.
- End with "Then continue the standing loop."

## 4. Hard lessons (each cost a round)
| Lesson | Rule |
|---|---|
| Its shell tool kills background children when the tool call returns; a `nohup ... &` render died at frame 276 | **Never let it background-launch long Blender jobs.** The coordinator (or a human) starts long jobs over SSH with `nohup <cmd> > log 2>&1 < /dev/null & disown`; the agent only checks them |
| Foreground commands are cut at ~295 s | Any wait > 4 min = a loop of short checks (each < 4 min), or the coordinator runs it |
| `pgrep -f "full2 anim"` matched its own polling shell | Process checks use `pgrep -x Blender` |
| A wait-until-Blender-idle task never finished because a newer render was started | Wait on a specific output file (frame count, `ANIM OK` in a log), never on "no Blender running" |
| A stray `/tmp/inspect.py` shadowed the Python stdlib | Throwaway Python run from `/tmp` starts with `import sys; sys.path = [p for p in sys.path if not p.startswith('/tmp')]` |
| `tail -3` showed Blender's exit banner, not the OK line | grep for the OK line |
| Bright emission backdrops turned beige under AgX | Specs give emission <= 0.6 for colored backdrops |
| Vague look specs gave faithful but dull results | Art direction as numbers (RGB, strengths, counts, ranges) |
| Narration speed chosen too low (3.46 w/s) | Ask for the measured wps in the result; spec the speed from the band |

## 5. Templates (fill the <>)
**T1 run-a-script**
```
Task NNN (<goal>). Do not edit any file. Run:
cd <dir> && <cmd> > /tmp/NNN.log 2>&1; grep -E "<OK>|Error|Traceback" /tmp/NNN.log
Result: line 1 PASS/FAIL, then the grep output. Then continue the standing loop.
```
**T2 write-one-file**
```
Task NNN (write ONE new file <path>). Do not edit <list>.
Spec: 1) <element>: <shape>, <size>, <position xyz>, color (<r,g,b>), strength <n> ... (every number explicit)
Return value: <name>. Also write <test>.py that renders <still> at 540x960 16 samples and prints <OK>. Run + grep as T1.
```
**T3 fix-from-review**
```
Task NNN (fix <file>). Problems seen in <still>: 1) <what is wrong, where in frame> -> <exact change with numbers>. Change nothing else.
Re-render <still>, grep <OK>.
```
**T5 patch-render one shot** (real task 017)
```
Task 017 (patch render of one shot; a full render is running in full2/ - do not touch full2/).
1. In ~/freebuff_bridge/work/claude/ap_scene_v2.py replace exactly
   old: (T(6), (0.0, -11.0, 5.0), (0.0, -12.5, 5.5), (0, 0, 3.8), (0, 0, 3.8), 26)
   new: (T(6), (0.0, -8.0, 5.0), (0.0, -9.0, 5.3), (0, 0, 4.2), (0, 0, 4.2), 28)
   and prove with grep -F -c (= 1).
2. Render frames 824-919 only (foreground, about 2-3 min):
   cd ~/freebuff_bridge/work/claude && <blender> -b --factory-startup --python ap_scene_v2.py -- ../narr/narration_v2.words.json ~/freebuff_bridge/work/patch17 anim 1080x1920 24 824 919 2>&1 | grep -E "ANIM OK|Error|Traceback"
3. ls ~/freebuff_bridge/work/patch17 | grep -c f_   (must be 96)
Result: line 1 PASS/FAIL, grep count, ANIM line, frame count. Continue the standing loop.
```
**T4 audio check**: run `ffmpeg -hide_banner -nostats -i <file> -af ebur128=peak=true -f null -`; paste the `I:` and `Peak:` lines and `ffprobe -v error -show_entries format=duration -of csv=p=0 <file>`; PASS if -15..-13 LUFS and peak <= -1.0.
**T6 long job**: coordinator starts it; agent task = "check frame count in <dir> and grep <log> for ANIM OK|Error|Traceback; report; each check < 4 min".
**Fact review**: "Rate each of these N script lines OK / WRONG / MISLEADING for the AP exam with one-sentence reasons. Line 1 PASS if all OK."
**Description check**: "Answer YES/NO with quoted evidence: CTA includes repost; exact music credit block; no AI wording; every claim also in script.txt; title <= 70 characters."

## 6. Division of labour that worked
| Coordinator (strong model) | DeepSeek agent |
|---|---|
| Script, fact sources, emotion tags | Runs narration, transcript check, loudness readouts |
| Character kits, story keys, camera plan | Numeric-spec sets, exact tuple replacements, stills |
| Looks at every still and sheet; decides fixes | Renders stills/patches, contact sheets, luma/sat gates |
| Starts long renders over SSH | Checks progress, encodes, ffprobe |
| Finishing (captions, SFX, mix) and final review | Independent fact review, description checklist, audio QA |
If you are a single DeepSeek agent doing everything: give yourself the same small tasks in the same format, one at a time, and keep the long-job rule (start renders from a normal terminal, not your tool shell).

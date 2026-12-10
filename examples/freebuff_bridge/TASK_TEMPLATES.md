# Freebuff task templates (copy, fill the <>; keep each task small and checkable)
Send: `bash studio_work/fb_send.sh NNN_title "<text>"`; wait: `bash research/ap_bio/fbwait.sh NNN_title 20` (background).

## Rules every task carries
- Name the ONE folder and the exact files it may create; say "do not edit X" for every neighbour file.
- Give the exact command to run and the exact OK line to grep for (`grep -E "OK_LINE|Error|Traceback"`), never `tail -N` (Blender prints its banner after the script).
- Ask for line 1 = PASS/FAIL, then the grep output. Ask for numbers you can check (duration, wps, LUFS, file size).
- Visual work: ask for a still at 540x960 16 samples to a named path; scp it back and LOOK at it before the next task.

## T1 run-a-script
Task NNN (<goal>). Do not edit any file. Run: cd <dir> && <cmd> > /tmp/NNN.log 2>&1; grep -E "<OK>|Error|Traceback" /tmp/NNN.log
Result: line 1 PASS/FAIL, then the grep output. Then continue the standing loop.

## T2 write-one-file (code)
Task NNN (write ONE new file <path>). Do not edit <list>. Spec: numbered list, every number/colour/range explicit, the return value named.
Also write <test>.py that renders <still> 540x960 16 samples and prints <OK>. Run + grep as T1.

## T3 fix-from-review
Task NNN (fix <file>). Problems seen in <still>: 1) <what is wrong, where in frame> -> <exact change, with numbers>. Change nothing else. Re-render <still>, grep <OK>.

## T4 audio check
Task NNN. Run ffmpeg loudnorm summary on <file>; paste "Input Integrated" and "Input True Peak" lines and duration (ffprobe -show_entries format=duration).

## T5 patch-render one shot (no full re-render)
Task NNN. In <scene.py> replace exactly old: <PLAN tuple> new: <PLAN tuple>; grep -F -c = 1.
Render frames <a>-<b> only: blender ... <scene.py> -- <words> <patchdir> anim 1080x1920 24 <a> <b> | grep -E "ANIM OK|Error|Traceback"; count frames = b-a+1.
Claude copies patch frames over the full render dir before encode.

## T6 long job (> 4 min)
Claude starts it over SSH: `nohup <cmd> > log 2>&1 < /dev/null & disown`. Freebuff only checks it: frame count / grep log, each check < 4 min.

## Lessons from the first build (see FREEBUFF_LOG.md)
- 17 tasks, 16 pass on first try, 1 fail (background job killed by its tool on return; process model, not logic). Exact numeric specs and old->new replacements are near-100% reliable.
- Art direction must be numbers (colours, ranges, strengths); vague words produce faithful-but-dull output.
- Always ask for a measured number you can re-check (luma, LUFS, frame count) and re-check one yourself.

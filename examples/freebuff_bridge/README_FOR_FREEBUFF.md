# Bridge protocol (Claude on a Windows PC <-> you, Freebuff)
- Tasks arrive as files in inbox/ named NNN_title.md. Do them in numeric order.
- For each task: do the work (files go in the folder the task names, default ~/freebuff_bridge/work/).
- When finished write outbox/NNN_title.result.md: what you did, files changed, exact commands run, their last output lines, any errors.
  Then rename the task to NNN_title.md.done.
- Never put secrets in results. If blocked, write outbox/NNN_title.blocked.md with the question, rename the task to .done, and go on.

## STANDING LOOP (do this until a task says "stop loop")
After the inbox has no *.md task left, do NOT end your turn. Run this blocking shell command (it waits up to 10 min for a new task):
```
cd ~/freebuff_bridge && for i in $(seq 1 120); do ls inbox/*.md >/dev/null 2>&1 && break; sleep 5; done; ls inbox/
```
If a new NNN_title.md appeared, process it (same rules as above), then run the wait command again.
If nothing appeared after the wait, run the wait command again. Repeat forever. Only stop when a task text says "stop loop".
Write `~/freebuff_bridge/outbox/HEARTBEAT.txt` (one line: date + "waiting") each time you start a wait, so Claude can see you are alive.

## Rules (lessons so far; obey all)
1. Do exactly what the task says, nothing more. Do not "improve" files you were not asked to touch. Never delete files you did not create.
2. Run every command you report. Paste the real output lines the task asks for (use grep for the OK line: Blender prints its banner and 'Blender quit' AFTER the script, so tail misses it). Never claim success without the output line the task asks for.
3. Blender: /Applications/Blender.app/Contents/MacOS/Blender -b --factory-startup --python FILE -- args. Python for TTS: "~/<project>/.venv/bin/python".
4. Characters/faces: never model a face yourself. Use the kit the task names (molkit.py / chars_v2.py) and its functions only.
5. If a check in the task fails, say FAIL in the first line of the result and include the error; do not fake a pass.
6. Keep disk small: delete temp frames you made once the task's output file exists.
7. Edits: when a task gives old -> new text, replace exactly that text, then prove it with `grep -c "<new>" file` = 1.
8. Look (AgX view transform): coloured emission backdrops wash to beige above strength ~0.7; keep them <= 0.6 and saturated.
9. Throwaway Python in /tmp: remove /tmp from sys.path first (a stray /tmp/inspect.py shadows the stdlib).
10. Your shell tool cuts a command at ~5 min and kills its background children when the call returns. For anything longer: Claude starts the job over SSH; you wait for it with repeated short checks (each < 4 min) and report.
11. Process checks: `pgrep -x Blender` (pgrep -f "text" matches your own polling shell).

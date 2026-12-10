# 02 SCRIPTING

## Format
- `script.txt`: **one spoken line per text line**, 18-24 lines, **180-200 words** (45-50 s at 4.1-4.3 w/s). Plain text, no stage directions, no tags (emotions live in `emotions.json`).
- Lines of 5-14 words. Every line = one on-screen event (one shot or one action).
- First person, present tense, the concept is "I". Contractions ("I'm", "that's"). Grade 7-9 reading level; the only hard words are the exam terms.
- Each exam term appears in a line of its own form: "That's called a competitive inhibitor." / "That's induced fit!" These lines get the top label.

## Beat sheet (22 lines, ~46 s; times from the worked example)
| # | Beat | Time (s) | Line pattern | Example line |
|---|---|---|---|---|
| 0 | Hook = title | 0.0-1.4 | "I'm a/an <concept>, and I <surprising true property>." | I'm an enzyme, and I never get used up. |
| 1 | Point at the key part | 1.5-2.9 | "See this <part>? That's my <term>." | See this pocket? That's my active site. |
| 2 | Partner | 3.3-5.0 | Who it works with | Only one molecule fits it: my substrate. |
| 3 | Why they fit / rule | 5.3-7.4 | The rule + student metaphor, hedged | Its shape and charge match mine, almost like a key in a lock. |
| 4 | Upgrade the metaphor (term 2) | 7.7-9.6 | "When X, I Y. That's <term>!" | When it docks, I squeeze tighter. That's induced fit! |
| 5 | What it achieves (term 3) | 9.9-13.3 | Effect | Now I lower the activation energy, so the reaction runs way faster. |
| 6 | Payoff action | 13.7-15.0 | Sound word + result | Snap! Two products pop out. |
| 7 | Property proof | 15.3-16.6 | Callback to the hook | And me? Totally unchanged. Next! |
| 8 | Scale | 17.0-18.4 | Hedged number | I can do this thousands of times a second. |
| 9 | Villain 1 enters | 18.7-19.6 | "But then..." | But then this guy shows up. |
| 10 | Villain 1 trait | 20.0-21.3 | Why it fools you | He looks just like my substrate. |
| 11 | Villain 1 action | 21.7-22.9 | Where it acts | He sits in my active site and blocks it. |
| 12 | Term 4 | 23.1-24.2 | "That's called <term>." | That's called a competitive inhibitor. |
| 13 | Fix 1 | 24.4-25.7 | "The fix? ..." | The fix? Add way more substrate. |
| 14 | Fix works | 25.9-28.0 | Visible win | Now substrate wins the race to my pocket, and I'm back to full speed. |
| 15 | Villain 2 enters (twist) | 28.6-30.1 | "Then his cousin..." | Then his cousin shows up, and he's sneakier. |
| 16 | Villain 2 action (term 5) | 30.5-32.7 | Different place | He grabs my side instead, at the allosteric site. |
| 17 | Consequence | 33.1-34.6 | Shape change | My whole shape bends, and my pocket warps. |
| 18 | Term 6 | 34.8-36.2 | "That's called <term>." | That's called a noncompetitive inhibitor. |
| 19 | Contrast with fix 1 | 36.7-39.5 | Why fix 1 fails here | Now my pocket is the wrong shape, and more substrate can't fix it. |
| 20 | Exam tip | 39.8-42.7 | "So remember for the exam: ..." | So remember for the exam: same spot, competitive. Different spot, noncompetitive. |
| 21 | Echo-flip | 43.3-46.0 | Line 0 + flip | I'm an enzyme, and I never get used up. I just get blocked. |

## Hook line formulas (pick one; line 0 is also the title)
- "I'm a/an X, and I <counterintuitive true fact>." (enzyme never gets used up; pump pushes the wrong way on purpose; equilibrium hates being bothered)
- "I'm X, and everyone gets me wrong." (only if the next line names the exact misconception)
- "I'm X, and I <superpower>." (DNA polymerase "can only build in one direction")
- "I'm X, and I <number> <surprising>." (only if the number is exact and textbook-stated)
- Avoid: "Did you know...", "POV", "In this video", "Today we learn", "Part 1", name introductions ("I'm Enzo"), questions to the viewer in line 0.

## Voice rules
- The concept has feelings that match the mechanism (proud when working, angry when blocked, scared when attacked, sad when broken).
- Villains get a one-trait description ("looks just like my substrate", "he's sneakier").
- One joke line max every ~10 s, and it must be on-mechanism ("Rude, I know, but totally necessary.").
- Never break the fourth wall except the exam-tip line.
- No CTA in the video. The CTA goes in the description (see 00_STYLE_BIBLE.md section 10).

## emotions.json (sidecar)
`python code/emotion_tags.py tag <video_dir>` auto-tags each line (~70% usable), then hand-fix. One entry per line: `{i, line, emotion, intensity, hook, twist, echo, emph, scores}`. The worked example (hand-set):
`0 determined .7 | 1 humor .6 | 2 tender .6 | 3 determined .5 | 4 triumph .7 | 5 awe .7 | 6 triumph .8 | 7 triumph .7 | 8 humor .6 | 9 dread .6 | 10 dread .5 | 11 angry .6 | 12 determined .5 | 13 determined .6 | 14 triumph .7 | 15 shock .7 | 16 dread .6 | 17 panic .6 | 18 dread .5 | 19 sad .6 | 20 determined .6 | 21 humor .6`
Rules: line 0 `hook: true`; the villain-2 line `twist: true`; the last line `echo: true`; the exam-tip line `determined`.

## Example 1 (shipped build): enzymes + inhibition, AP Biology Unit 3 (189 words, verbatim)
```
I'm an enzyme, and I never get used up.
See this pocket? That's my active site.
Only one molecule fits it: my substrate.
Its shape and charge match mine, almost like a key in a lock.
When it docks, I squeeze tighter. That's induced fit!
Now I lower the activation energy, so the reaction runs way faster.
Snap! Two products pop out.
And me? Totally unchanged. Next!
I can do this thousands of times a second.
But then this guy shows up.
He looks just like my substrate.
He sits in my active site and blocks it.
That's called a competitive inhibitor.
The fix? Add way more substrate.
Now substrate wins the race to my pocket, and I'm back to full speed.
Then his cousin shows up, and he's sneakier.
He grabs my side instead, at the allosteric site.
My whole shape bends, and my pocket warps.
That's called a noncompetitive inhibitor.
Now my pocket is the wrong shape, and more substrate can't fix it.
So remember for the exam: same spot, competitive. Different spot, noncompetitive.
I'm an enzyme, and I never get used up. I just get blocked.
```

## Example 2 (draft, not produced): sodium-potassium pump, AP Biology Unit 2 (181 words)
`examples/scripts/na_k_pump.txt`. Cast: pump = a revolving-door block in a membrane wall with a face on its side; Na+ = small orange spheres, K+ = bigger purple spheres, ATP = a battery with three tail beads (one snaps off). Mechanism: 3 in from inside -> phosphate snaps -> flip -> 3 out -> 2 in from outside -> phosphate off -> flip back.

## Example 3 (draft, not produced): Le Chatelier's principle, AP Chemistry Unit 7 (186 words)
`examples/scripts/le_chatelier.txt`. Cast: equilibrium = a see-saw with a face on the pivot; reactant and product molecules as pellets on each side; a piston lid for pressure; a flame for heat; K = a glowing number plate that only changes on the heat beat.

## 10-line rubric (score each 0/1; ship only at 10/10)
1. Line 0 is <= 10 words, starts "I'm a/an <concept>", states a true surprising property.
2. 180-200 words, 18-24 lines, each 5-14 words.
3. Exactly one concept; 4-8 official exam terms, each in its own "That's (called) ..." line.
4. Every line maps to one visible on-screen event (write it next to the line in `notes.md`).
5. One misconception/trap is the conflict and is resolved with the correct rule.
6. A metaphor, if used, is hedged ("almost like") and upgraded in the next line.
7. Two independent sources per claim in `notes.md`; independent review 100% OK.
8. Exam-tip line "So remember for the exam: ..." is one sentence, <= 14 words.
9. Last line = line 0 + a flip of 2-5 words; nothing after it.
10. No banned openers, no CTA, no copied framework text, no unhedged variable numbers.

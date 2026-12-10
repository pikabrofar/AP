# 00 STYLE BIBLE (binding)

Every number here is what the worked example (`examples/enzyme_inhibitors/`) was built and gated with, or a rule the channel learned from its own Shorts. "Must" = a gate fails without it.

## 1. Format
| Spec | Value |
|---|---|
| Frame | vertical 1080x1920 (9:16), **60 fps**, H.264 yuv420p, CRF 18, `-movflags +faststart` |
| Audio | AAC 192 kbps, 48 kHz stereo |
| Length | **45-50 s** for one AP concept (example: 46.3 s). Hard band 38-60 s. |
| Words | **180-200** (example: 189), one spoken line per script line, 18-24 lines |
| Renderer | Blender 5.x EEVEE (`BLENDER_EEVEE_NEXT` on 4.2-4.5, `BLENDER_EEVEE` on 5.x), 24 TAA samples final, 16 for previews |
| View transform | AgX, look "AgX - Punchy" (fallback "Punchy") |
| One master file | same `final.mp4` for YouTube, TikTok, Instagram; no watermark, no per-platform crop |

## 2. Hook (first 3 s)
- **First spoken word at 0.00-0.30 s.** Line 1 is the hook and the title (example: "I'm an enzyme, and I never get used up.").
- **Frame 0 = wide setting + ONE big object filling >= 1/3 of the frame** (example: the pac-man enzyme in the cell set, camera high and descending). No title bar, no text card, no logo, no intro.
- Shot 1 moves: a short **bird's-eye spiral/descent** onto the hero (example: from (3.4,-4.6,6.2) to (1.2,-6.2,4.0) over 0.75 s, lens 24).
- **First cut <= 0.8 s** (example 0.75 s), second cut <= 1.6 s. **Face close-up by 1.5-3 s** (example: 0.75 s push-in on the face, face >= 1/3 frame width).
- Frames 0-2 s: mean luma >= 75/255, saturation >= 25/255 (example: luma 132, sat 119 on the final). Never a dark or grey opening.

## 3. Camera cadence ("drone")
- Average shot **1.2-1.5 s** (example: 37 shots in 46.3 s = 1.25 s). In the first 3 s: a cut or a clear camera move every 0.5-0.8 s; calmer after.
- After 3 s: about 1/3 static, 1/3 slow push-in, the rest gentle drone moves (orbit <= 30 degrees, rise, pull-out, track a moving object). No whip pans. Big moves only on frame 0 and the final reveal.
- **Never two moving shots on the same subject back to back.** Alternate: wide mechanism shot -> face reaction close-up -> mechanism.
- Every shot starts on a spoken word (shot start = word time from `narration.words.json`).
- **Cuts must read as cuts**: each new shot changes subject size by 2x or more, the subject, or the angle by > 45 degrees. Same-colour hero in the same set at similar framing makes cuts invisible (v4: a scene detector found only 6 of 37 cuts at threshold 0.25).
- Lenses: 24-28 mm wide/set, 30 mm mechanism, 32-35 mm faces. Depth of field on, f/2.8, focus on the camera target.
- Subject >= 40% of frame height; the object doing the science (pocket, site, bond) is never cut off by the frame edge.

## 4. Color and light
- Warm, saturated "inside the cell" palette: backdrop gradient orange (1.0,0.35,0.1) -> magenta (0.9,0.15,0.45) at emission strength **<= 0.6** (AgX washes saturated emission to beige above ~0.7).
- Characters: saturated candy colors, one hue per role, never two roles with the same hue. Example: enzyme blue (0.1,0.32,1.0), substrate green (0.25,0.85,0.3), competitive inhibitor red (0.95,0.2,0.15), noncompetitive inhibitor purple (0.7,0.2,0.9), products yellow (1.0,0.8,0.15) + green.
- Glowing "teaching marks" (emission 2.5-4): active site orange (1.0,0.65,0.1), allosteric site pink (1.0,0.35,0.75), energy hill orange (1.0,0.55,0.15). The viewer's eye goes to glow: put glow only on the thing the line is about.
- Lights: warm key + cool fill + rim; soft shadows on; bloom on (Blender 5.x Glare node Bloom, threshold 0.9, size 0.35, strength 0.8; 4.x: threshold 0.9, size 7).
- **2 throwaway warm-up renders** before the real render (Blender 5.2 bloom bug gives rainbow garbage on the first frames).
- Final grade in ffmpeg: `eq=saturation=1.35:contrast=1.06:brightness=-0.01`.

## 5. Face system
- Every character has a **modeled 3D face** from `code/chars_v2.py` (eyes with lids and highlights, brows, lipped mouth, teeth, tongue, blush, tears). Never draw a face, never use an image decal, never model a face by hand.
- Faces sit on simple geometric bodies via `code/simplekit.py` (flat fronts: face unrolled onto the plane; spheres: face mapped onto the sphere) or `code/molkit.py` (gumdrop blobs).
- Expressions: `neutral happy sad scared shocked angry determined tearful worried awe`. **The face follows the line being spoken** (emotion per line from `emotions.json`). Never one face for a whole video. Hold each expression >= 3 frames; ramp 8 frames from the previous one.
- Mouth: visemes `open / o / ee` keyed per word for the speaking character only, closed in pauses > 0.12 s. Blinks every 2.4-3.6 s for every face.
- Idle life: every body bobs with a noise modifier (amplitude 0.08-0.22, period 22-40 frames) so nothing is ever frozen.

## 6. Captions and labels
- **Word-timed captions**, 2-3 words per group (<= 15 letters), uppercase, Arial Rounded MT Bold (or any heavy rounded sans) **100 px**, long words (> 11 letters) 84 px.
- Active word **yellow** `&H0000E6FF`, others white, **key science terms red** `&H002020FF`. Black outline 10, shadow 5. Pop 118% -> 100% in 90 ms on the active word.
- Position: bottom-centre alignment with MarginV 680 px (text baseline ~65% of the height), clear of the platform UI.
- **Teaching labels** (top pill): the 4-8 exam terms only (e.g. ACTIVE SITE, INDUCED FIT, COMPETITIVE INHIBITOR, ALLOSTERIC SITE), white 78 px text on a colored box (BorderStyle 3, outline 18), MarginV 250 px, pop 70% -> 100% in 120 ms, colored to match the glowing part they name. Last line gets the summary label (e.g. "SAME SPOT = COMPETITIVE / OTHER SPOT = NONCOMPETITIVE").
- No title bar, no subscribe card, no emoji on screen.

## 7. Narration
- First person: the concept speaks ("I'm an enzyme..."). Young, clear, energetic male or female voice; one voice per video.
- **Pace 4.1-5.0 words/s** (hard max 5.05). Example: 4.11 w/s at `NARR_SPEED=1.55`. Slower than 4.1 loses viewers; faster than 5 loses learners.
- **Emotion per line** (`emotions.json`): `hook humor awe dread whisper tender panic cracked determined angry triumph shock sad cta neutral`, intensity 0.4-1.0. Voice and face both read the same tag.
- Gaps: aim <= 0.4 s; only the beat before the twist and before the echo line may reach 0.65 s.

## 8. Sound
- Music: one calm instrumental bed under the whole video, -17 dB before ducking, side-chain ducked by the voice (threshold 0.05, ratio 4, attack 20 ms, release 300 ms). Example: "Long Note Four" by Kevin MacLeod (incompetech.com), CC BY 4.0, credited in the description.
- SFX: **real recorded CC0 sounds only** (e.g. LaSonotheque / BigSoundBank), **only on on-screen actions** (dock = blop, squeeze = grab, snap = cork pop, bounce = boing, knock-out = punch, warp = ice crack, reveal = low drum). About 1 per 2 s plus a soft whoosh on some cuts. Never synthesized beeps, never meme sounds ripped from video sites.
- Master: **-14 LUFS integrated (+-1), true peak <= -1.0 dBTP** (two-pass loudnorm I=-14:TP=-1.5:LRA=11). Example: -14.1 LUFS, -1.3 dBTP.

## 9. Ending
- **Echo-flip**: the last line re-says line 1 with a new meaning, and nothing comes after it. Example: line 1 "I'm an enzyme, and I never get used up." -> last line "I'm an enzyme, and I never get used up. I just get blocked."
- The exam-tip line comes right before the echo ("So remember for the exam: same spot, competitive. Different spot, noncompetitive.").
- Video ends 0.2-0.3 s after the last word. No outro, no end card, **no spoken CTA**.

## 10. Upload text
- Title = line 1 + one subject hashtag (e.g. `I'm an enzyme, and I never get used up #apbio`).
- Description: 1 line saying what is taught (unit name), 3-4 bullet takeaways that are a subset of the script's claims, then the CTA line which **always includes repost**: "Follow for more AP Bio, like it, comment the next topic you want, share it with your study group, and repost it before your exam." Then the music credit block, SFX credit, 5-7 hashtags.
- **Never set an AI / altered-content label** and never tag AI on any platform: the channel owner decides that.
- Every factual claim in the description must also be in the script (no new claims).

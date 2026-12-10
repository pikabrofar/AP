# 05 AUDIO

## 1. Narration: Chatterbox voice clone with per-line emotion
Engine: **Chatterbox** (Resemble AI, MIT license), zero-shot clone of a reference clip `voice/ref_voice.wav` next to `narrate_local.py` (10-20 s of clean speech by a voice you own or have permission to clone; not included). Word timing: **faster-whisper `small.en`** on the finished mp3, aligned onto the script words with difflib (`narrate_local.align`).

Files: `code/emotion_tags.py` (tags, per-emotion TTS params, per-line render), `code/narrate_local.py` (whisper, alignment, chunking, helpers), `code/narr_mac.py` (wrapper: render per line + word timing).

```bash
# 1) tag lines -> emotions.json (then hand-fix emotion/intensity/twist/echo)
python code/emotion_tags.py tag videos/<slug>
# 2) render + align (venv with chatterbox-tts, torch, faster-whisper, soundfile, numpy; ffmpeg on PATH)
cd videos/<slug> && NARR_SPEED=1.55 python ../../code/narr_mac.py emotions.json narration.mp3
#    -> narration.mp3, narration.words.json, prints: NARR_OK narration.mp3 words 189 first 0.00 last 46.00 wps 4.11
```
How a line is rendered (`emotion_tags.render`, non-flat mode): one Chatterbox call per line with that emotion's `exaggeration / cfg_weight / temperature` (conditionals re-prepared per line), then one ffmpeg pass per line `asetrate` (pitch) + `atempo` (speed) + `volume` (gain), pauses before/after from the table, concatenated, then the whole file sped up with `asetrate=44100*NARR_SPEED` (pitch rises with speed: this is the channel's bright voice) and `loudnorm=I=-16:TP=-1.5`.

| emotion | exag / cfg / temp | speed | pitch st | gain dB | pause after (s, pre-speed) |
|---|---|---|---|---|---|
| neutral | 0.50 / 0.30 / 0.80 | 1.00 | 0 | 0 | 0.15 |
| hook | 0.65 / 0.35 / 0.80 | 1.04 | +0.5 | +1 | 0.20 |
| humor (deadpan) | 0.30 / 0.50 / 0.60 | 0.97 | -0.5 | -1 | 0.35 |
| awe | 0.70 / 0.25 / 0.80 | 0.88 | +1 | 0 | 0.40 |
| dread | 0.45 / 0.20 / 0.75 | 0.85 | -1.5 | -3 | 0.40 |
| whisper | 0.30 / 0.20 / 0.70 | 0.86 | -0.5 | -8 | 0.35 |
| tender | 0.55 / 0.25 / 0.80 | 0.90 | -0.5 | -2 | 0.35 |
| panic | 0.90 / 0.50 / 0.90 | 1.12 | +1.5 | +2 | 0.08 |
| cracked | 0.80 / 0.20 / 0.90 | 0.85 | +0.5 | -3 | 0.50 |
| determined | 0.60 / 0.40 / 0.80 | 1.00 | -0.5 | +1 | 0.20 |
| angry | 0.85 / 0.45 / 0.80 | 1.05 | 0 | +2 | 0.15 |
| triumph | 0.85 / 0.40 / 0.85 | 1.05 | +1.5 | +2.5 | 0.30 |
| shock | 0.75 / 0.30 / 0.80 | 0.95 | +1 | +1 | 0.45 |
| sad | 0.45 / 0.20 / 0.75 | 0.87 | -1 | -3 | 0.40 |
| cta | 0.60 / 0.40 / 0.80 | 1.08 | +0.5 | +1 | 0.10 |
`intensity` scales each value's distance from neutral (0.6 = the table as written). Echo line: speed x0.88, -3 dB, 0.45 s pause before, no pause after.

**Speed setting.** `NARR_SPEED=1.35` gave 3.46 w/s (too slow); **1.55 gave 4.11 w/s** with 189 words (46.0 s). Pick the speed so wps lands 4.1-4.5, then trim words if the length exceeds 50 s.
**Fallbacks.** Kokoro-82M (Apache-2.0) stock voices via `narrate_local.py "<text>" out.mp3 --voice kokoro:<name>` (flat but fast); any TTS works if you produce `narration.mp3` + `narration.words.json` in the same format.
**Mac note.** On Apple silicon torch reports `mps True`; the narration of 22 lines takes ~3 min. On a Windows CPU, Chatterbox runs ~15x realtime (~20 min per 200 words); keep max 2 narrations at once.

## 2. Word timing check (must pass before any animation)
`narration.words.json` = `[[word, start_s, end_s], ...]`, one entry per whitespace token of `script.txt`, punctuation kept.
```bash
python - <<'EOF'
import json; W = json.load(open("narration.words.json")); S = open("script.txt").read().split()
assert len(W) == len(S), (len(W), len(S)); assert all(a == b for (a, _, _), b in zip(W, S))
gaps = [W[i+1][1] - W[i][2] for i in range(len(W) - 1)]
print("WORDS_OK", len(W), "first %.2f" % W[0][1], "wps %.2f" % (len(W) / (W[-1][2] - W[0][1])), "maxgap %.2f" % max(gaps))
EOF
```
Also run an independent transcript check: transcribe `narration.mp3` with faster-whisper and compare to every script line (0 missing words, 0 substitutions on science terms). Re-render a line if a term is mispronounced (Chatterbox sometimes swaps "allosteric").

## 3. SFX
- Library: real CC0 field/foley recordings (LaSonotheque / BigSoundBank, CC0). Organize as `sfx2/<category>/<name>.wav` (48 kHz, peak -3 dBFS): `whoosh/ ui/ foley/ impact/ magic/ element/ cine/`. Not included; download yourself and keep the license note.
- Rule: **a sound only when something visibly happens**, on the action frame (time = `T(line, fraction)` of that action). Whoosh (-14 dB) on some cuts that have no other cue (~50%), never on every cut.
- Example cue list (`finish.py`, gains in dB):

| When | Action on screen | Sound |
|---|---|---|
| T(2,0.0) | substrate flies in | whoosh/s_1 -6 |
| T(4,0.28) / T(4,0.5) | docks / jaw squeezes | ui/blop -2, foley/grab_01 -4 |
| T(5,0.3) | energy hill lowers | magic/gliss_up -10 |
| T(6,0.06) / T(6,0.1) | snap, products pop | ui/pop_cork_1 0, magic/glass_ting -8 |
| T(7,0.6) | "Next!" arm wave | ui/boing -8 |
| T(9,0.0) | inhibitor slides in | whoosh/s_2 -6 |
| T(11,0.33) / T(11,0.6) | inhibitor slams into the site / substrate bounces | impact/theatre_knock_01 -4, ui/boing -6 |
| T(13,0.25/0.45/0.65) | crowd lands | ui/pop_bubble_01..03 -4 |
| T(14,0.18) / T(14,0.5) | inhibitor knocked out / substrate docks | impact/punch_2 -4, ui/blop -2 |
| T(15,0.0) | sneaky cousin appears | cine/bowl_reverse -10 |
| T(16,0.38) | grabs the allosteric site | foley/grab_02 -2 |
| T(17,0.1) | shape warps | element/ice_crack_2 -6 |
| T(19,0.45) | substrate bounces off the warped pocket | ui/boing -8 |
| T(21,0.62) | "I just get blocked" | impact/drum_low_01 -4 |

## 4. Music
One calm instrumental bed, looped, under the whole video. Example: **"Long Note Four" by Kevin MacLeod (incompetech.com), licensed CC BY 4.0**. Credit block (verbatim, in every description):
```
Music: "Long Note Four" Kevin MacLeod (incompetech.com)
Licensed under Creative Commons: By Attribution 4.0 License
http://creativecommons.org/licenses/by/4.0/
```
Rotate beds across videos (the same bed on many Shorts in a row raises Content ID / repetition risk).

## 5. Mix and loudness (what `finish.py` does)
```
narration -> asplit (voice + sidechain key)
music     -> volume -17 dB, trimmed to video length -> sidechaincompress threshold 0.05 ratio 4 attack 20 release 300 (keyed by the voice)
each SFX  -> aresample 48000, stereo, volume <gain>dB, adelay <ms>
amix normalize=0 duration=first -> mix.wav
loudnorm two-pass: measure (I=-14:TP=-1.5:LRA=11:print_format=json), then apply with measured_* values and linear=true
```
Targets: **-14 LUFS +-1 integrated, true peak <= -1.0 dBTP**, voice clearly over music (music ~10 dB under voice), first 100 ms not silent (voice starts at 0.00 s). Check:
```bash
ffmpeg -hide_banner -nostats -i final.mp4 -af ebur128=peak=true -f null - 2>&1 | grep -E "I:|Peak:"
ffmpeg -hide_banner -i final.mp4 -af silencedetect=n=-40dB:d=0.4 -f null - 2>&1 | grep silence_start   # expect none
```
Example result: -14.1 LUFS, true peak -1.3 dBTP, no silence >= 0.4 s.

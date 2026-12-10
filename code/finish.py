# finish.py - captions (2-3 word groups, word-timed, key words red) + teaching labels (ASS) + SFX + music mix -> final.mp4
#   python finish.py video.mp4 narration.mp3 words.json plan.json out.mp4
import json, os, re, subprocess, sys
HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.abspath(os.path.join(HERE, "..", "..", "..", ".."))
vid, narr, wj, pj, out = sys.argv[1:6]
W = json.load(open(wj)); P = json.load(open(pj)); LT = P["lines"]; END = P["end"]
RED = {"enzyme", "substrate", "active", "site", "inhibitor", "competitive", "noncompetitive", "allosteric", "induced", "fit",
       "activation", "energy", "products", "blocked", "unchanged", "exam"}

def ts(t): t = max(0, t); return "%d:%02d:%02d.%02d" % (t // 3600, t % 3600 // 60, int(t % 60), int(round(t * 100)) % 100)
def clean(w): return re.sub(r"[^a-z']", "", w.lower())

# caption groups: up to 3 words, break after punctuation
groups, g = [], []
for i, w in enumerate(W):  # <= 3 words and <= 15 letters per group so 104 px text never runs off a 1080 frame
    if g and (len(g) == 3 or sum(len(x[0]) + 1 for x in g) + len(w[0]) > 15): groups.append(g); g = []
    g.append(w)
    if re.search(r"[.,!?:]$", w[0]): groups.append(g); g = []
if g: groups.append(g)
ev = []
for gi, g in enumerate(groups):
    gend = groups[gi + 1][0][1] if gi + 1 < len(groups) else g[-1][2] + 0.4
    for wi, (w, s, e) in enumerate(g):
        e2 = g[wi + 1][1] if wi + 1 < len(g) else gend
        parts = []
        for wj_, (ww, _, _) in enumerate(g):
            txt = ww.upper().rstrip(",.:")
            col = "&H002020FF&" if clean(ww) in RED else ("&H0000E6FF&" if wj_ == wi else "&H00FFFFFF&")
            pop = r"{\fscx118\fscy118\t(0,90,\fscx100\fscy100)}" if wj_ == wi else ""
            fs = r"{\fs84}" if len(txt) > 11 else ""  # long science words shrink so they fit the frame
            parts.append(r"{\c%s}%s%s%s{\r}" % (col, fs, pop, txt))
        ev.append("Dialogue: 0,%s,%s,Cap,,0,0,0,,%s" % (ts(s), ts(e2), " ".join(parts)))

# teaching labels (top pill), by script line
LAB = [(1, 0.35, 2, 0.0, "ACTIVE SITE", "&H0000A5FF&"), (4, 0.45, 5, 0.0, "INDUCED FIT", "&H0000A5FF&"),
       (5, 0.1, 6, 0.0, "LOWER ACTIVATION ENERGY", "&H000060FF&"), (12, 0.0, 14, 0.0, "COMPETITIVE INHIBITOR", "&H001E1EE6&"),
       (13, 0.2, 14, 0.0, "+ MORE SUBSTRATE", "&H0020B030&"), (16, 0.3, 17, 0.0, "ALLOSTERIC SITE", "&H00C040B0&"),
       (18, 0.0, 20, 0.0, "NONCOMPETITIVE INHIBITOR", "&H00C040B0&"), (20, 0.0, 21, 0.0, "{\\fs60}SAME SPOT = COMPETITIVE\\NOTHER SPOT = NONCOMPETITIVE", "&H00702020&")]
def T(i, f): s, e = LT[i]; return s + (e - s) * f
for a, fa, b, fb, txt, col in LAB:
    s, e = T(a, fa), (T(b, fb) if b < len(LT) else END)
    if txt.startswith("+ MORE"): s, e = T(13, 0.2), T(13, 1.0)
    if txt.startswith("COMPETITIVE"): s, e = T(12, 0.0), T(13, 0.2)
    ev.append(r"Dialogue: 1,%s,%s,Lab,,0,0,0,,{\3c%s\fscx70\fscy70\t(0,120,\fscx100\fscy100)}%s" % (ts(s), ts(e), col, txt))

ass = """[Script Info]
ScriptType: v4.00+
PlayResX: 1080
PlayResY: 1920
WrapStyle: 2

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Cap,Arial Rounded MT Bold,100,&H0000E6FF,&H0000E6FF,&H00000000,&H96000000,-1,0,0,0,100,100,0,0,1,10,5,2,40,40,680,1
Style: Lab,Arial Rounded MT Bold,78,&H00FFFFFF,&H00FFFFFF,&H0000A5FF,&H00000000,-1,0,0,0,100,100,1,0,3,18,0,8,60,60,250,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
""" + "\n".join(ev) + "\n"
work = os.path.join(os.path.dirname(os.path.abspath(out)), "_fin"); os.makedirs(work, exist_ok=True)
open(os.path.join(work, "caps.ass"), "w", encoding="utf8").write(ass)

# SFX: (time, file, gain dB) - real CC0 recordings from sfx2, only on on-screen actions; whoosh on most cuts
S = os.environ.get("SFX_DIR", os.path.join(ROOT, "sfx2"))   # CC0 library root (see 05_AUDIO.md)
sfx = [(T(2, 0.0), "whoosh/s_1.wav", -6), (T(4, 0.28), "ui/blop.wav", -2), (T(4, 0.5), "foley/grab_01.wav", -4),
       (T(5, 0.3), "magic/gliss_up.wav", -10), (T(6, 0.06), "ui/pop_cork_1.wav", 0), (T(6, 0.1), "magic/glass_ting.wav", -8),
       (T(7, 0.6), "ui/boing.wav", -8), (T(9, 0.0), "whoosh/s_2.wav", -6), (T(11, 0.33), "impact/theatre_knock_01.wav", -4),
       (T(11, 0.6), "ui/boing.wav", -6), (T(13, 0.25), "ui/pop_bubble_01.wav", -4), (T(13, 0.45), "ui/pop_bubble_02.wav", -4),
       (T(13, 0.65), "ui/pop_bubble_03.wav", -4), (T(14, 0.18), "impact/punch_2.wav", -4), (T(14, 0.5), "ui/blop.wav", -2),
       (T(15, 0.0), "cine/bowl_reverse.wav", -10), (T(16, 0.38), "foley/grab_02.wav", -2), (T(17, 0.1), "element/ice_crack_2.wav", -6),
       (T(19, 0.45), "ui/boing.wav", -8), (T(21, 0.62), "impact/drum_low_01.wav", -4)]
for t in P["shots"][1:]:
    if not any(abs(t - x[0]) < 0.25 for x in sfx) and int(t * 10) % 4 != 0: sfx.append((t - 0.05, "whoosh/s_%d.wav" % (1 + int(t * 7) % 4), -14))
ins, flt = ["-i", narr, "-stream_loop", "-1", "-i", os.environ.get("MUSIC", os.path.join(ROOT, "music", "Long_Note_Four.mp3"))], []
for j, (t, f, gdb) in enumerate(sfx):
    ins += ["-i", os.path.join(S, f)]
    flt.append("[%d:a]aresample=48000,aformat=channel_layouts=stereo,volume=%ddB,adelay=%d|%d[s%d]" % (j + 2, gdb, max(0, t) * 1000, max(0, t) * 1000, j))
flt.append("[0:a]aresample=48000,aformat=channel_layouts=stereo,asplit=2[v][vk]")
flt.append("[1:a]aresample=48000,aformat=channel_layouts=stereo,volume=-17dB,atrim=0:%.2f[mu]" % (END + 0.3))
flt.append("[mu][vk]sidechaincompress=threshold=0.05:ratio=4:attack=20:release=300[mud]")
flt.append("[v][mud]" + "".join("[s%d]" % j for j in range(len(sfx))) + "amix=inputs=%d:normalize=0:duration=first[mix]" % (len(sfx) + 2))
mix = os.path.join(work, "mix.wav")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *ins, "-filter_complex", ";".join(flt), "-map", "[mix]", "-t", "%.2f" % (END + 0.3), mix], check=True)
# loudness to -14 LUFS, TP -1 (two-pass)
err = subprocess.run(["ffmpeg", "-hide_banner", "-i", mix, "-af", "loudnorm=I=-14:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"], capture_output=True, text=True).stderr
m = json.loads(err[err.rindex("{"):err.rindex("}") + 1])
ln = "loudnorm=I=-14:TP=-1.5:LRA=11:measured_I=%s:measured_TP=%s:measured_LRA=%s:measured_thresh=%s:offset=%s:linear=true" % (
    m["input_i"], m["input_tp"], m["input_lra"], m["input_thresh"], m["target_offset"])
assp = os.path.join(work, "caps.ass").replace("\\", "/").replace(":", "\\:")
subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", vid, "-i", mix, "-filter_complex",
                "[0:v]eq=saturation=1.35:contrast=1.06:brightness=-0.01,ass='%s'[vo];[1:a]%s,aresample=48000[ao]" % (assp, ln),
                "-map", "[vo]", "-map", "[ao]", "-c:v", "libx264", "-preset", "slow", "-crf", "18", "-pix_fmt", "yuv420p", "-r", "60",
                "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-movflags", "+faststart", "-shortest", out], check=True)
print("FINISH OK", out, len(sfx), "sfx")

"""Per-line emotion tags for narration + matching faces (offline, rule-based, no network). Design: research/narration_expression.md

  python studio_work/system/emotion_tags.py tag <dir|script.txt> [--out F] [--force]   -> emotions.json next to script.txt (never overwrites without --force)
  python studio_work/system/emotion_tags.py tts <emotions.json> [--backend chatterbox|kokoro|eleven_v3|eleven_v2|edge]   -> per-line TTS params (JSON)
  python studio_work/system/emotion_tags.py faces <emotions.json> [--bplan bplan.json --words narration.words.json]   -> face per shot (or per line)
  python studio_work/system/emotion_tags.py render <emotions.json> out.mp3 [--flat] [--lines 12-14,23-24]   -> Chatterbox clone A/B render (.venv_tts)
  python studio_work/system/emotion_tags.py --selftest

emotions.json is a sidecar: script.txt stays clean, so pipe.py script gate / narrate_local / captions read it unchanged.
Hand-edit "emotion"/"twist"/"echo"/"emph" in emotions.json; tts/faces/render only read the json.
"""
import json, os, re, sys

# ---------- tagging ----------
KW = {  # regex stems, matched at a word start on the lower-cased line. ponytail: keyword heuristic, ~70% right; hand-fix the json.
    "whisper": r"whisper|quiet|softly|secret|shh|hush|murmur|under (?:her|his) breath",
    "panic": r"scream|hurry|ran\b|run\b|running|crash|slid|erupt|squeal|explod|chase|help\b|faster|seconds\b|truck|fire\b|alarm",
    "dread": r"dark|shadow|alone|empty|gone\b|missing|vanish|disappear|cold\b|froze|frozen|stopped|silent|nobody|wrong|toward|rumbl|shaking|no \w+\.",
    "awe": r"float|giant|huge|sky\b|glow|shin|sparkl|magic|burst out|flew|fly|soar|stars|whole town|alive|over cliff|over the|twitched",
    "tender": r"grandma|grandpa|mom\b|dad\b|sister|brother|hug|hand\b|scarf|love|kiss|smil|proud|held|together|pancakes|care\b|little",
    "cracked": r"tear|cried|cry|sob|miss|goodbye|sorry|still hangs|hurt|sat down|laughed and cried|last time|i guess i care|saved for",
    "humor": r"dog\b|mayor|janitor|mop\b|remote|paid|clap|judge|meatloaf|fridge|sneeze|wig\b|dog suit|raise\b|wobbl|hilarious|embarrass|adorable|even the|popped|twice|without being asked|tea party|lottery",
    "determined": r"so i\b|grabbed|climbed|decided|entered|i stayed|stood in front|everything i had|dragged|quit|headed for|i dropped",
    "angry": r"\bmad\b|angry|furious|slam|unfair|yelled at|i don't care|it's fine",
    "triumph": r"cheer|yell|yelled it back|\bwon(?!')\b|applau|whole parade|waving",
    "shock": r"suddenly|then a|except\b|that's not|why can i|hit an empty|nobody|instead",
}
CTA = r"^(?:follow|like|comment|share|repost|subscribe)\b"
TURN = r"^(?:then|so|but|until|except|that's|instead|turns out)\b|realiz|\bexcept\b"
WT = {"whisper": 3, "cracked": 2}  # explicit delivery words beat scene nouns
PRI = ["cracked", "panic", "whisper", "awe", "shock", "triumph", "angry", "dread", "determined", "humor", "tender"]  # tie-break order


def units(txt):
    """Script lines; a one-paragraph script falls back to sentences."""
    ls = [l.strip() for l in txt.splitlines() if l.strip()]
    if len(ls) >= 4: return ls
    return [s.strip() for s in re.findall(r'[^.!?]+[.!?]+["ÃƒÂ¢Ã¢â€šÂ¬Ã‚Â]?|[^.!?]+$', " ".join(txt.split())) if s.strip()]


def words(s): return re.findall(r"[a-z']+", s.lower())


def tag(txt):
    L = units(txt); n = len(L); out = []
    w1 = set(words(L[0])) if L else set()
    for i, s in enumerate(L):
        lo = s.lower()
        sc = {e: len(re.findall(r"(?<![a-z])(?:%s)" % rx, lo)) * WT.get(e, 1) for e, rx in KW.items()}
        if "!" in s: sc["panic" if sc["panic"] else "triumph" if not sc["angry"] else "angry"] += 1
        if re.search(r'"[^"]*\?"', s): sc["shock"] += 1
        best = max(PRI, key=lambda e: (sc[e], -PRI.index(e)))
        emo = best if sc[best] else "neutral"
        if re.match(CTA, lo): emo = "cta"
        out.append(dict(i=i, line=s, emotion=emo, intensity=round(min(1.0, 0.4 + 0.2 * sc.get(emo, 0)), 2), hook=i == 0, twist=False, echo=False,
                        emph=[], scores={k: v for k, v in sc.items() if v}))
    if not out: return out
    # twist: strongest turn line in the 45-85 % window (one per script)
    win = [d for d in out if 0.45 <= d["i"] / max(1, n - 1) <= 0.85 and d["emotion"] != "cta"]
    if win:
        t = max(win, key=lambda d: (bool(re.search(TURN, d["line"].lower())) * 2 + sum(d["scores"].values()), d["i"]))
        t["twist"] = True
        if t["emotion"] in ("neutral", "tender", "humor"): t["emotion"] = "shock"
    # echo-flip: last non-CTA story lines that re-say line 1 (+ the line after them)
    story = [d for d in out if d["emotion"] != "cta" and not d["line"].startswith('"And')]
    for d in story[-3:]:
        if len(w1 & set(words(d["line"]))) / max(1, len(w1)) >= 0.3: d["echo"] = True
    if any(d["echo"] for d in story[-3:]):
        story[-1]["echo"] = True
    for d in out:  # emphasis: the line's last content word (or quoted word) on hook/twist/echo lines
        if d["hook"] or d["twist"] or d["echo"]:
            q = re.findall(r'"([^"]+)"', d["line"]); ws = [w for w in re.findall(r"[A-Za-z']+", q[-1] if q else d["line"]) if len(w) > 3]
            d["emph"] = ws[-1:]
    return out


# ---------- TTS params ----------
#           chatterbox exaggeration/cfg/temp, then post: speed (atempo), pitch (semitones), gain (dB), pauses (s, before the 1.3x speed-up)
E = {  #        exag  cfg   temp  speed pitch gain  pause_after
    "neutral":    (0.50, 0.30, 0.80, 1.00, 0.0, 0.0, 0.15),
    "hook":       (0.65, 0.35, 0.80, 1.04, 0.5, 1.0, 0.20),
    "humor":      (0.30, 0.50, 0.60, 0.97, -0.5, -1.0, 0.35),  # flat deadpan + a beat after
    "awe":        (0.70, 0.25, 0.80, 0.88, 1.0, 0.0, 0.40),
    "dread":      (0.45, 0.20, 0.75, 0.85, -1.5, -3.0, 0.40),
    "whisper":    (0.30, 0.20, 0.70, 0.86, -0.5, -8.0, 0.35),
    "tender":     (0.55, 0.25, 0.80, 0.90, -0.5, -2.0, 0.35),
    "panic":      (0.90, 0.50, 0.90, 1.12, 1.5, 2.0, 0.08),
    "cracked":    (0.80, 0.20, 0.90, 0.85, 0.5, -3.0, 0.50),
    "determined": (0.60, 0.40, 0.80, 1.00, -0.5, 1.0, 0.20),
    "angry":      (0.85, 0.45, 0.80, 1.05, 0.0, 2.0, 0.15),
    "triumph":    (0.85, 0.40, 0.85, 1.05, 1.5, 2.5, 0.30),
    "shock":      (0.75, 0.30, 0.80, 0.95, 1.0, 1.0, 0.45),
    "sad":        (0.45, 0.20, 0.75, 0.87, -1.0, -3.0, 0.40),
    "cta":        (0.60, 0.40, 0.80, 1.08, 0.5, 1.0, 0.10),
}
V3 = {"humor": "[deadpan]", "awe": "[in awe]", "dread": "[nervously]", "whisper": "[whispers]", "tender": "[softly]", "panic": "[panicking]",
      "cracked": "[voice breaking]", "determined": "[determined]", "angry": "[angry]", "triumph": "[shouting]", "shock": "[gasps]", "sad": "[sad]",
      "cta": "[excited]", "hook": "[curious]"}  # [whispers]/[sighs]/[excited]/[sad]/[crying] are documented v3 tags; the rest are free-form, A/B them


def params(d, backend="chatterbox"):
    ex, cfg, tp, sp, pi, ga, pa = E.get(d["emotion"], E["neutral"])
    k = d.get("intensity", 0.6) / 0.6  # scale the deviation from neutral by intensity
    ex, sp, pi, ga = 0.5 + (ex - 0.5) * k, 1 + (sp - 1) * k, pi * k, ga * k
    pb = 0.0
    if d.get("hook"): ex, sp, ga = max(ex, 0.65), max(sp, 1.02), max(ga, 1.0)
    if d.get("twist"): pb, sp, ga, pa = 0.35, sp * 0.95, ga + 1.0, max(pa, 0.40)
    if d.get("echo"): pb, sp, ga, pa = max(pb, 0.45), sp * 0.88, ga - 3.0, 0.0  # slower + quieter; narration ends at the cut (LOOPS seam)
    p = dict(i=d["i"], emotion=d["emotion"], speed=round(min(1.2, max(0.7, sp)), 2), pitch_st=round(pi, 1), gain_db=round(ga, 1),
             pause_before=round(pb, 2), pause_after=round(pa, 2), emph=d.get("emph", []))
    if backend == "chatterbox": p.update(exaggeration=round(min(1.2, max(0.25, ex)), 2), cfg_weight=cfg, temperature=tp)
    elif backend == "kokoro": pass  # speed native; pitch/gain/pauses = post (ffmpeg)
    elif backend == "eleven_v3":
        tagged = d["line"]
        for w in p["emph"]: tagged = re.sub(r"\b%s\b" % re.escape(w), w.upper(), tagged, count=1)  # CAPS = stress in v3
        p.update(text=(V3.get(d["emotion"], "") + " " + tagged).strip(), stability=0.0 if d["emotion"] in ("whisper", "cracked", "panic") else 0.5)
    elif backend == "eleven_v2":
        p.update(stability=round(max(0.25, 0.75 - 0.5 * min(1, abs(ex - 0.5) * 2.5)), 2), similarity_boost=0.75,
                 style=round(min(0.8, abs(ex - 0.5) * 1.6), 2), use_speaker_boost=True)  # pauses: <break time="0.4s"/> between lines
    elif backend == "edge":
        p.update(rate="%+d%%" % round((sp - 1) * 100), pitch="%+dHz" % round(pi * 6), volume="%+d%%" % round((10 ** (ga / 20) - 1) * 100))
    else: sys.exit("backend: chatterbox|kokoro|eleven_v3|eleven_v2|edge")
    return p


# ---------- faces ----------
FACE = {"neutral": "neutral", "hook": "worried", "humor": "neutral", "awe": "awe", "dread": "worried", "whisper": "worried", "tender": "happy",
        "panic": "scared", "cracked": "tearful", "determined": "determined", "angry": "angry", "triumph": "happy", "shock": "shocked",
        "sad": "sad", "cta": "happy"}
BSHORT = {"neutral": "smile", "happy": "happy", "sad": "sad", "scared": "scared", "shocked": "shock", "angry": "grump",
          "determined": "determined", "tearful": "tearful", "worried": "worry", "awe": "awe"}  # anim_work/bshort.py F3 / tex/face_*.png keys
DECAL = {"tearful": "sad", "awe": "shock"}  # decal (non-face3d) fallback: no face_tearful.png / face_awe.png yet
FACES3D = {"awe": dict(eyes="big", brows=["high", 8], mouth="o", blush=1),  # put in bplan "faces3d" (bshort F3.update) to get these two
           "tearful": dict(eyes="oval", brows=["flat", 30], mouth="wavy", tears=1)}
CAM = {"neutral": "hold / slow drift", "hook": "bird's-eye spiral descent -> face by 3 s", "humor": "static deadpan hold, then snap-zoom on the gag",
       "awe": "slow tilt-up / pull-out to wide, low angle", "dread": "slow push-in, darker grade, low angle", "whisper": "ECU face, static",
       "tender": "medium close, slow drift sideways", "panic": "handheld shake, 0.5 s cuts, whip pans", "cracked": "slow push to ECU, hold 1 s",
       "determined": "low-angle hero push-in", "angry": "snap zoom", "triumph": "crane up / orbit", "shock": "crash zoom on face",
       "sad": "high angle, slow pull-out", "cta": "bright wide, quick cuts"}


def face_of(d):
    f = "worried" if d.get("hook") and d["emotion"] in ("tender", "neutral") else FACE[d["emotion"]]  # CL line 1 = "...and mine is X": self-pity
    if f == "angry" and '"' in d["line"] and "!" in d["line"]: return f, "yell"
    return f, BSHORT[f]


def faces(em, bplan=None, wj=None):
    if not (bplan and wj):
        return [dict(line=d["i"], emotion=d["emotion"], face=face_of(d)[0], f=face_of(d)[1], cam=CAM["hook" if d["hook"] else d["emotion"]]) for d in em]
    W = json.load(open(wj, encoding="utf8")); shots = json.load(open(bplan, encoding="utf8"))["shots"]
    owner = [d["i"] for d in em for _ in d["line"].split()]  # words.json = script whitespace tokens, same order
    out = []
    for s in shots:
        k = next((j for j, w in enumerate(W) if w[2] > s["t"] + 0.25), len(W) - 1)  # the word being spoken 0.25 s into the shot
        d = em[owner[min(k, len(owner) - 1)]]
        f, key = face_of(d)
        out.append(dict(shot=s.get("id"), t=s["t"], line=d["i"], emotion=d["emotion"], face=f, f=key, cam=CAM["hook" if d["hook"] else d["emotion"]]))
    return out


# ---------- render (Chatterbox clone, A/B) ----------
def render(em, out, flat=False, sel=None):
    sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))); sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    import narrate_local as N  # re-execs into .venv_tts
    import subprocess, tempfile, numpy as np, soundfile as sf, torch
    from chatterbox.tts import ChatterboxTTS
    em = [d for d in em if sel is None or d["i"] in sel]
    tts = ChatterboxTTS.from_pretrained("cpu"); tts.prepare_conditionals(N.REF, exaggeration=N.EXAGGERATION); sr = tts.sr
    s3 = tts.s3gen.inference; tts.s3gen.inference = lambda *a, **k: s3(*a, n_cfm_timesteps=k.pop("n_cfm_timesteps", 6), **k)
    if flat:  # what narrate_local does today: <=180-char chunks, one setting, then audio.tighten -> 0.15 s gaps
        segs = [(c, None) for c in N.chunks(" ".join(d["line"] for d in em))]
    else:
        segs = [(d["line"], params(d)) for d in em]
    pcs, log = [], []
    for j, (text, p) in enumerate(segs):
        torch.manual_seed(1000 + j)
        ex = p["exaggeration"] if p else N.EXAGGERATION
        if p: tts.prepare_conditionals(N.REF, exaggeration=ex)  # exaggeration also lives in the conditionals
        w = N.trim(tts.generate(text, exaggeration=ex, cfg_weight=p["cfg_weight"] if p else N.CFG,
                                temperature=p["temperature"] if p else N.TEMP)[0].numpy(), sr).astype(np.float32)
        if p:  # post: pitch (asetrate) + tempo (atempo) + gain, one ffmpeg pass
            r = 2 ** (p["pitch_st"] / 12); t = p["speed"] / r
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f: pass
            sf.write(f.name, w, sr)
            raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", f.name, "-af", f"asetrate={sr}*{r:.4f},aresample={sr},atempo={t:.4f},volume={p['gain_db']}dB",
                                  "-f", "f32le", "-ac", "1", "-"], capture_output=True, check=True).stdout
            os.remove(f.name); w = np.frombuffer(raw, np.float32)
            pcs += [np.zeros(int(p["pause_before"] * sr), np.float32), w, np.zeros(int(p["pause_after"] * sr), np.float32)]
        else:
            pcs += [w, np.zeros(int(0.15 * sr), np.float32)]
        log.append((text, round(len(w) / sr, 2)))
    full = np.concatenate(pcs)
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f: pass
    sf.write(f.name, full, sr)
    sp = float(os.environ.get("NARR_SPEED", "1.3"))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f.name, "-af", f"aresample=44100,asetrate=44100*{sp},aresample=44100,loudnorm=I=-16:TP=-1.5",
                    "-ac", "1", "-b:a", "96k", out], check=True)
    os.remove(f.name)
    json.dump(dict(segments=log, speed=sp, flat=flat), open(os.path.splitext(out)[0] + ".json", "w"), indent=1)
    print(out, round(len(full) / sr / sp, 1), "s")


def selftest():
    t = 'In my town, your balloon grows when someone is proud of you, and mine is a raisin.\nThe dog floats. He found the remote.\nShe was whispering "proud" into her scarf.\n' \
        'Then I grabbed the mic!\nGrandma cried.\nThe truck crashed, run!\nIn my town, your balloon grows when someone is proud of you.\nGrandma won\'t come down.'
    em = tag(t)
    assert em[0]["hook"] and em[1]["emotion"] == "humor" and em[2]["emotion"] == "whisper" and em[5]["emotion"] == "panic", [d["emotion"] for d in em]
    assert sum(d["twist"] for d in em) == 1 and em[-1]["echo"] and em[-2]["echo"], em
    p = params(em[-1]); assert p["speed"] < 1 and p["gain_db"] < 0 and p["pause_after"] == 0, p
    assert params(em[2], "edge")["volume"].startswith("-") and params(em[2], "eleven_v3")["text"].startswith("[whispers]")
    assert all(f["f"] in BSHORT.values() or f["f"] == "yell" for f in faces(em))
    print("ok")


def main(a):
    if a[:1] == ["--selftest"]: return selftest()
    cmd, src = a[0], a[1]
    opt = lambda k, dv=None: a[a.index(k) + 1] if k in a else dv
    if cmd == "tag":
        sp = os.path.join(src, "script.txt") if os.path.isdir(src) else src
        out = opt("--out", os.path.join(os.path.dirname(sp), "emotions.json"))
        if os.path.exists(out) and "--force" not in a: sys.exit(f"{out} exists (hand edits?); --force to overwrite")
        em = tag(open(sp, encoding="utf8").read())
        json.dump(em, open(out, "w", encoding="utf8"), indent=1, ensure_ascii=False)
        for d in em: print(f'{d["i"]:>2} {d["emotion"]:<10}{"H" if d["hook"] else " "}{"T" if d["twist"] else " "}{"E" if d["echo"] else " "} {d["line"]}')
        return
    em = json.load(open(src, encoding="utf8"))
    if cmd == "tts": print(json.dumps([params(d, opt("--backend", "chatterbox")) for d in em], indent=1))
    elif cmd == "faces": print(json.dumps(faces(em, opt("--bplan"), opt("--words")), indent=1))
    elif cmd == "render":
        sel = None
        if opt("--lines"):
            sel = {i for r in opt("--lines").split(",") for i in range(int(r.split("-")[0]), int(r.split("-")[-1]) + 1)}
        render(em, a[2], "--flat" in a, sel)
    else: sys.exit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:]) if sys.argv[1:] else sys.exit(__doc__)

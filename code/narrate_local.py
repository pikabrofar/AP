"""Usage: python narrate_local.py "In my town, ..." out.mp3 [--voice clone | --voice kokoro:am_michael]

Local, unlimited drop-in for narrate.py (no API, no quota). Same outputs:
  out.mp3         narration sped up 1.7x with asetrate (pitch rises with speed), gained to ~-16 LUFS, -1.5 dBFS limit
  out.words.json  [[word, start_s, end_s], ...] timed to the sped-up audio; words are the script's own
                  whitespace tokens (punctuation kept, like ElevenLabs), so assemble.py works unchanged.

--voice clone (default): Chatterbox (Resemble AI, MIT) zero-shot clone of voice/ref_voice.wav.
    Text is split into sentence groups of <=180 chars; each is checked with whisper and re-rolled (up to TAKES
    times, best kept) if words go missing or the take runs long. Groups are joined with 0.15 s gaps, and a
    0.3 s pause is added after every sentence (narrator-like pacing) before the speed-up.
--voice kokoro:<name>: Kokoro-82M stock voice (Apache-2.0), e.g. am_michael, am_adam, am_onyx, am_fenrir.
    Model files: KOKORO_DIR env var, default ~/clout/models (kokoro-v1.0.onnx, voices-v1.0.bin).

Word timings: faster-whisper small.en (CPU) on the sped-up mp3, aligned onto the script words with
difflib; unmatched script words get interpolated times.

Runs inside .venv_tts (CPU torch etc.); if launched with another python it re-runs itself there.
CPU speed: clone ~15x realtime (~20 min per 200-word short, more if the CPU is busy), kokoro ~1 min.
Threads: set OMP_NUM_THREADS (e.g. 7 to run two narrations side by side).
Reference voice: use a clip you recorded or have the rights to clone.
"""
import os, sys, subprocess

ROOT = os.path.dirname(os.path.abspath(__file__))
VENV_PY = os.path.join(ROOT, ".venv_tts", "Scripts", "python.exe")
if os.path.exists(VENV_PY) and (os.path.abspath(sys.executable).lower() != VENV_PY.lower() or not sys.flags.utf8_mode):
    sys.exit(subprocess.run([VENV_PY, *sys.argv], env={**os.environ, "PYTHONUTF8": "1"}).returncode)

import argparse, difflib, json, re, tempfile
import numpy as np, soundfile as sf

SPEED = float(os.environ.get("NARR_SPEED", "1.7"))  # NARR_SPEED 1.5-1.55 gives ~4.1-4.3 words/s
SR = 44100
GAP = 0.15                 # seconds of silence between chunks, before speed-up
PAUSE = 0.3                # extra silence after every sentence (narrator-like pacing), before speed-up
REF = os.path.join(ROOT, "voice", "ref_voice.wav")
EXAGGERATION, CFG, TEMP = 0.5, 0.3, 0.8   # tuned on a 34-word passage against a held-out reference clip
TAKES = int(os.environ.get("NARR_TAKES", "3"))
KOKORO_SPEED = 0.85        # Kokoro talks faster than the reference; with the sentence pauses this lands ~44 s per 200 words at 1.7x
MAX_CHARS = 180            # chunk size; Chatterbox drifts on long inputs

ONES = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen".split()
TENS = "_ _ twenty thirty forty fifty sixty seventy eighty ninety".split()

def spell(n):  # whisper writes "91", scripts write "ninety-one"
    if n < 20: return ONES[n]
    if n < 100: return TENS[n // 10] + (" " + ONES[n % 10] if n % 10 else "")
    return ONES[n // 100] + " hundred" + (" " + spell(n % 100) if n % 100 else "")

def toks(w):  # "Ninety-one," -> ["ninety", "one"]; "91" -> same; "right-handed" -> ["right", "handed"]
    out = []
    for p in re.split(r"[-–—\s]+", w.lower().replace("’", "'")):
        p = re.sub(r"[^a-z0-9']", "", p).strip("'")
        out += spell(int(p)).split() if p.isdigit() and int(p) < 1000 else [p] if p else []
    return out

def norm(w): return "".join(toks(w))

def wer(ref_words, hyp_words):
    r, h = [t for w in ref_words for t in toks(w)], [t for w in hyp_words for t in toks(w)]
    d = list(range(len(h) + 1))
    for i in range(1, len(r) + 1):
        prev, d[0] = d[0], i
        for j in range(1, len(h) + 1):
            prev, d[j] = d[j], min(d[j] + 1, d[j - 1] + 1, prev + (r[i - 1] != h[j - 1]))
    return d[len(h)] / max(len(r), 1)

def chunks(text):
    sents = re.findall(r'[^.!?]+[.!?]+["”]?|[^.!?]+$', " ".join(text.split()))
    out = []
    for s in (s.strip() for s in sents if s.strip()):
        if out and len(out[-1]) + len(s) < MAX_CHARS:
            out[-1] += " " + s
        else:
            out.append(s)
    return out

def align(script_words, hyp):
    """hyp: [(word, start, end)] from whisper -> [[script_word, start, end]] with interpolation."""
    a, b = [norm(w) for w in script_words], [norm(w) for w, _, _ in hyp]
    times = [None] * len(a)
    for op, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if op == "equal" or (op == "replace" and i2 - i1 == j2 - j1):
            for k in range(i2 - i1):
                times[i1 + k] = list(hyp[j1 + k][1:])
        elif op == "replace":  # e.g. "ninety-one" vs "91": spread the whisper span over the script words
            s, e = hyp[j1][1], hyp[j2 - 1][2]
            n = i2 - i1
            for k in range(n):
                times[i1 + k] = [s + (e - s) * k / n, s + (e - s) * (k + 1) / n]
    known = [i for i, t in enumerate(times) if t]
    for i, t in enumerate(times):  # interpolate words whisper missed
        if t is None:
            p = max((k for k in known if k < i), default=None)
            n = min((k for k in known if k > i), default=None)
            s = times[p][1] if p is not None else 0.0
            e = times[n][0] if n is not None else s + 0.3
            lo = p if p is not None else -1
            hi = n if n is not None else len(times)
            span = (e - s) / (hi - lo - 1)
            times[i] = [s + span * (i - lo - 1), s + span * (i - lo)]
    last = 0.0
    for t in times:  # keep monotonic
        t[0] = max(t[0], last); t[1] = max(t[1], t[0] + 0.01); last = t[1]
    return [[w, round(s, 3), round(e, 3)] for w, (s, e) in zip(script_words, times)]

def trim(wav, sr, db=40):
    import librosa
    _, (s, e) = librosa.effects.trim(wav, top_db=db, frame_length=1024, hop_length=256)
    return wav[max(0, s - int(0.03 * sr)): e + int(0.05 * sr)]

def whisper():
    from faster_whisper import WhisperModel
    return WhisperModel("small.en", device="cpu", compute_type="int8")

def transcribe(model, path, lang="en"):
    pcm = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-f", "f32le", "-ac", "1", "-ar", "16000", "-"],
                         capture_output=True, check=True).stdout  # ffmpeg decode: venv's PyAV is too old for faster-whisper
    segs, _ = model.transcribe(np.frombuffer(pcm, np.float32), language=lang, word_timestamps=True, beam_size=5, vad_filter=False,
                               condition_on_previous_text=False)
    return [(w.word.strip(), w.start, w.end) for s in segs for w in s.words]

def synth_clone(parts, asr):
    import torch
    from chatterbox.tts import ChatterboxTTS
    os.environ.setdefault("TQDM_DISABLE", "1")
    tts = ChatterboxTTS.from_pretrained("cpu")
    tts.prepare_conditionals(REF, exaggeration=EXAGGERATION)
    s3 = tts.s3gen.inference
    tts.s3gen.inference = lambda *a, **k: s3(*a, n_cfm_timesteps=k.pop("n_cfm_timesteps", 6), **k)  # 10 default; 6 sounds the same, ~35% faster
    out = []
    for i, text in enumerate(parts):
        best = None
        for take in range(TAKES):
            torch.manual_seed(1000 * i + take)
            wav = trim(tts.generate(text, exaggeration=EXAGGERATION, cfg_weight=CFG, temperature=TEMP)[0].numpy(), tts.sr)
            with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f: pass
            sf.write(f.name, wav, tts.sr)
            hyp = [w for w, _, _ in transcribe(asr, f.name)]
            os.remove(f.name)
            n = len(text.split())
            score = wer(text.split(), hyp) + max(0, len(wav) / tts.sr / n - 0.6)  # penalise stalls/mumbling tails
            print(f"  chunk {i + 1}/{len(parts)} take {take + 1}: wer={wer(text.split(), hyp):.2f} {len(wav) / tts.sr:.1f}s", flush=True)
            if best is None or score < best[0]: best = (score, wav)
            if score <= 0.08: break  # whisper itself misses ~1 word in 30; real failures (skips, babble) score far higher
        out.append(best[1])
    return out, tts.sr

def synth_kokoro(parts, name):
    from kokoro_onnx import Kokoro
    d = os.environ.get("KOKORO_DIR", os.path.expanduser("~/clout/models"))
    k = Kokoro(os.path.join(d, "kokoro-v1.0.onnx"), os.path.join(d, "voices-v1.0.bin"))
    out = []
    for text in parts:
        wav, sr = k.create(text, voice=name, speed=KOKORO_SPEED, lang="en-us")
        out.append(trim(wav, sr))
    return out, sr

def add_pauses(wav, sr, asr):
    """Insert PAUSE s of silence at each sentence end inside a chunk (a human narrator leaves ~0.3 s; the models leave ~0.1 s).
    Sentence ends come from whisper's punctuation; the cut goes at the quietest 10 ms near the word boundary."""
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f: pass
    sf.write(f.name, wav, sr)
    words = transcribe(asr, f.name)
    os.remove(f.name)
    cuts = []
    for (w, _, e), (_, s2, _) in zip(words, words[1:]):
        if w.rstrip("\"”'").endswith((".", "!", "?")):
            lo, hi = int((e - 0.05) * sr), int((max(s2, e) + 0.05) * sr)
            seg = np.convolve(np.abs(wav[lo:hi]), np.ones(sr // 100), "valid")
            cuts.append(lo + int(seg.argmin()) + sr // 200 if len(seg) else (lo + hi) // 2)
    pause = np.zeros(int(PAUSE * sr), dtype=np.float32)
    pieces = np.split(wav, sorted(set(cuts)))
    return np.concatenate([x for p in pieces for x in (p, pause)][:-1])

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("text"); ap.add_argument("out")
    ap.add_argument("--voice", default="clone", help="clone | kokoro:<voice name>")
    args = ap.parse_args()
    script_words = args.text.split()
    parts = chunks(args.text)
    asr = whisper()
    if args.voice == "clone":
        wavs, sr = synth_clone(parts, asr)
    elif args.voice.startswith("kokoro:"):
        wavs, sr = synth_kokoro(parts, args.voice.split(":", 1)[1])
    else:
        sys.exit("--voice must be clone or kokoro:<name>")
    wavs = [add_pauses(w.astype(np.float32), sr, asr) for w in wavs]
    gap = np.zeros(int((GAP + PAUSE) * sr), dtype=np.float32)  # chunk ends are sentence ends too
    full = np.concatenate([x for w in wavs for x in (w, gap)][:-1])
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as f: pass
    sf.write(f.name, full, sr)
    # Same speed-up as narrate.py (asetrate={SR}*{SPEED},aresample={SR}), on audio first resampled to SR;
    # then measure loudness (loudnorm's analyser) and apply a flat gain to -16 LUFS with a -1.5 dBFS limiter
    # (one-pass loudnorm lands ~1 dB low on 40 s clips and pumps).
    speed = f"aresample={SR},asetrate={SR}*{SPEED},aresample={SR}"
    chain = lambda g: f"{speed},volume={g:.2f}dB,alimiter=limit=0.84:level=false:attack=1:release=50"
    gain = 0.0
    for _ in range(2):  # 2nd pass corrects for loudness the limiter shaved off
        err = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", f.name, "-af", f"{chain(gain)},loudnorm=print_format=json",
                              "-f", "null", "-"], capture_output=True, text=True, check=True).stderr
        gain += -16 - float(json.loads(err[err.rindex("{"):err.rindex("}") + 1])["input_i"])
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", f.name, "-af", chain(gain),
                    "-ac", "1", "-b:a", "128k", args.out], check=True)

    # Word times: whisper on the normal-speed audio, divided by SPEED (asetrate scales time exactly), or on the
    # sped-up mp3, whichever matches the script better. Whisper sometimes drops a whole sentence of 1.7x audio.
    fast = transcribe(asr, args.out)
    slow = [(w, s / SPEED, e / SPEED) for w, s, e in transcribe(asr, f.name)]
    os.remove(f.name)
    werf, wers = (wer(script_words, [w for w, _, _ in h]) for h in (fast, slow))
    words = align(script_words, slow if wers <= werf else fast)
    with open(os.path.splitext(args.out)[0] + ".words.json", "w") as f:
        json.dump(words, f)
    print(f"{args.out}  {len(full) / sr / SPEED:.1f}s  whisper WER vs script {werf:.1%} on the 1.7x mp3, {wers:.1%} at normal speed")

def selftest():  # python narrate_local.py --selftest
    s = 'Jake had ninety-one. "Hey Zero," he said.'.split()
    w = align(s, [("Jake", 0, .2), ("had", .2, .4), ("91.", .4, .8), ("Hey", 1, 1.2), ("he", 1.6, 1.7), ("said", 1.7, 2)])
    assert [x[0] for x in w] == s and w[2][1:] == [.4, .8] and w[4][1:] == [1.2, 1.6], w
    assert wer(s, ["jake", "had", "91", "hey", "zero", "he", "said"]) == 0
    assert chunks("A b. C d? E!") == ["A b. C d? E!"]
    assert wer(["right-handed,"], ["Right", "handed."]) == 0 and norm("Ninety-one,") == "ninetyone"
    print("ok")

if __name__ == "__main__":
    selftest() if sys.argv[1:] == ["--selftest"] else main()

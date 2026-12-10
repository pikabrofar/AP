"""gates.py - standalone pre-publish gates for one AP Short (ffmpeg/ffprobe + numpy only).
  python gates.py final.mp4 narration.words.json [script.txt]   -> prints one line per gate, last line GATES PASS / GATES FAIL; exit 1 on fail
  python gates.py --selftest
Bands (00_STYLE_BIBLE.md): 1080x1920, 60 fps, 38-60 s, 4.1-5.05 words/s, first word <= 0.3 s, no voice gap > 0.65 s (aim <= 0.4 s; longer only for the twist/echo beat),
-14 +-1 LUFS, true peak <= -1.0 dBTP, frames 0-2 s mean luma >= 75 and saturation >= 25 (0-255 scale), no flat frame in the first 2 s.
"""
import json, re, subprocess, sys
import numpy as np

def probe(v):
    o = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height,r_frame_rate:format=duration",
                                   "-of", "json", v], capture_output=True, text=True).stdout)
    vs = next(s for s in o["streams"] if s["codec_type"] == "video"); n, d = map(int, vs["r_frame_rate"].split("/"))
    return vs["width"], vs["height"], n / d, float(o["format"]["duration"]), any(s["codec_type"] == "audio" for s in o["streams"])

def loudness(v):
    e = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-i", v, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True).stderr
    i = float(re.findall(r"I:\s+(-?[\d.]+) LUFS", e)[-1]); tp = float(re.findall(r"Peak:\s+(-?[\d.]+) dBFS", e)[-1]); return i, tp

def hook_frames(v, secs=2.0, w=108, h=192):
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", v, "-t", str(secs), "-vf", "fps=10,scale=%d:%d" % (w, h), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"],
                         capture_output=True).stdout
    return np.frombuffer(raw, np.uint8).reshape(-1, h, w, 3).astype(np.float32)

def luma_sat(fr):
    luma = (0.299 * fr[..., 0] + 0.587 * fr[..., 1] + 0.114 * fr[..., 2])
    mx, mn = fr.max(-1), fr.min(-1); sat = np.where(mx > 0, (mx - mn) / np.maximum(mx, 1) * 255, 0)
    return float(luma.mean()), float(sat.mean()), float(luma.reshape(len(fr), -1).std(1).min())

def words_stats(W):
    n = len(W); dur = W[-1][2] - W[0][1]; gaps = [W[i + 1][1] - W[i][2] for i in range(n - 1)]
    return n, n / dur, W[0][1], max(gaps) if gaps else 0.0

def check(rows):
    ok = all(r[1] for r in rows)
    for name, p, val, band in rows: print("%-4s %-14s %-12s %s" % ("ok" if p else "FAIL", name, val, band))
    print("GATES PASS" if ok else "GATES FAIL"); return ok

def run(v, wj, script=None):
    w, h, fps, dur, aud = probe(v); I, tp = loudness(v); L, S, flat = luma_sat(hook_frames(v)); W = json.load(open(wj))
    n, wps, first, gap = words_stats(W)
    rows = [("size", (w, h) == (1080, 1920), "%dx%d" % (w, h), "1080x1920"), ("fps", abs(fps - 60) < 0.01, "%.2f" % fps, "60"),
            ("audio", aud, str(aud), "present"), ("duration", 38 <= dur <= 60, "%.1f s" % dur, "38-60 s"),
            ("lufs", -15 <= I <= -13, "%.1f" % I, "-14 +-1"), ("true_peak", tp <= -1.0, "%.1f" % tp, "<= -1.0"),
            ("wps", 4.1 <= wps <= 5.05, "%.2f" % wps, "4.1-5.05"), ("first_word", first <= 0.3, "%.2f s" % first, "<= 0.3 s"),
            ("max_gap", gap <= 0.65, "%.2f s" % gap, "<= 0.65 s (aim 0.4; only beats before twist/echo go longer)"), ("hook_luma", L >= 75, "%.0f" % L, ">= 75"),
            ("hook_sat", S >= 25, "%.0f" % S, ">= 25"), ("hook_flat", flat >= 5, "%.1f" % flat, "luma std >= 5")]
    if script:
        sw = sum(len(l.split()) for l in open(script, encoding="utf8") if l.strip())
        rows += [("words", 170 <= sw <= 210, str(sw), "170-210"), ("words_match", sw == n, "%d/%d" % (sw, n), "script = words.json")]
    return check(rows)

def selftest():
    W = [["a", 0.0, 0.2], ["b", 0.25, 0.5], ["c", 1.0, 1.2]]
    n, wps, first, gap = words_stats(W); assert n == 3 and abs(gap - 0.5) < 1e-9 and first == 0.0 and abs(wps - 2.5) < 1e-9
    fr = np.zeros((2, 4, 4, 3), np.float32); fr[..., 0] = 255; L, S, flat = luma_sat(fr); assert abs(L - 76.245) < 0.01 and S == 255 and flat == 0
    print("SELFTEST OK")

if __name__ == "__main__":
    if sys.argv[1:2] == ["--selftest"]: selftest()
    else: sys.exit(0 if run(*sys.argv[1:4]) else 1)

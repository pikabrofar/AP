# usage: python narr_mac.py emotions.json out.mp3   (env NARR_SPEED, default 1.35)
# per-line emotion Chatterbox clone (emotion_tags.render) + word timings (narrate_local whisper+align) -> out.mp3, out.words.json
import json, os, sys
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE); os.chdir(HERE)
os.environ.setdefault("NARR_SPEED", "1.35")
import narrate_local as N, emotion_tags as ET
em = json.load(open(sys.argv[1])); out = os.path.abspath(sys.argv[2])
ET.render(em, out)
words = " ".join(d["line"] for d in em).split()
W = N.align(words, N.transcribe(N.whisper(), out))
json.dump(W, open(os.path.splitext(out)[0] + ".words.json", "w"))
dur = W[-1][2] - W[0][1]
print("NARR_OK", out, "words", len(words), "first %.2f last %.2f wps %.2f" % (W[0][1], W[-1][2], len(words) / dur))

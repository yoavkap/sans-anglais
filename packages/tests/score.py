#!/usr/bin/env uv run --quiet --script
# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["sans-engine", "sacrebleu"]
# [tool.uv.sources]
# sans-engine = { path = "../engine", editable = true }
# ///
import re, sys
from pathlib import Path
import sacrebleu
from engine.paths import DATA, DIST
from engine.shape import Shaper

HERE = Path(__file__).parent
bare = lambda s: re.sub(r"\s+", " ", re.sub(r"[.,?!;:\"]", " ", s.replace("’", "'"))).strip().lower()
typed = lambda s: bare(s).replace("'", "")
lines = lambda p: [l.rstrip("\n") for l in open(p)]


def repeats(source, output):
    a, b = bare(source).split(), re.sub(r"[-']", " ", output).split()
    twice = lambda w: any(w[i:i + n] == w[i + n:i + 2 * n] for n in (1, 2, 3) for i in range(len(w) - 2 * n + 1))
    return twice(b) and not twice(a) and "nous nous" not in output and "vous vous" not in output


def measure(font):
    draw = Shaper(font)
    english = lines(DATA / "test.en")
    people = [[bare(x) for x in l.split("\t")] for l in lines(DATA / "test.ref")]
    refs = [[r[i] if i < len(r) else None for r in people] for i in range(8)]
    out = {}
    for name, source in (("casual", [typed(s) for s in english]), ("tidy", english)):
        french = [bare(draw(s)) for s in source]
        out[name + " BLEU"] = sacrebleu.corpus_bleu(french, refs).score
        out[name + " chrF"] = sacrebleu.corpus_chrf(french, refs).score
        out[name + " repeats %"] = 100 * sum(map(repeats, source, french)) / len(source)
    seen = [typed(s) for s in lines(HERE / "holdout.en")]
    french = [bare(draw(s)) for s in seen]
    out["50 phrases chrF"] = sacrebleu.corpus_chrf(french, [[bare(s) for s in lines(DATA / "holdout.fr")]]).score
    return out


fonts = sys.argv[1:] or [DIST / "SansAnglais-Regular.ttf"]
table = [measure(f) for f in fonts]
for key in table[0]: print(f"{key:18}", *(f"{t[key]:8.1f}" for t in table))

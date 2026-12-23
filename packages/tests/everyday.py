#!/usr/bin/env uv run --quiet --script
# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["sans-engine"]
# [tool.uv.sources]
# sans-engine = { path = "../engine", editable = true }
# ///
import sys
from pathlib import Path
from engine.paths import DIST
from engine.shape import Shaper
HERE = Path(__file__).parent
draw = Shaper(DIST / "SansAnglais-Regular.ttf"); saved = HERE / "everyday.accepted.tsv"
now = {l.strip(): draw(l.strip()).strip() for l in open(HERE / "everyday.en")}
if "--accept" in sys.argv:
    saved.write_text("".join(f"{a}\t{b}\n" for a, b in now.items())); print("accepted", len(now)); sys.exit()
old = dict(l.rstrip("\n").split("\t") for l in open(saved))
bad = [(k, old.get(k), v) for k, v in now.items() if old.get(k) != v]
for k, a, b in bad: print(f"{k}: {a} -> {b}")
print(f"{len(now) - len(bad)}/{len(now)} unchanged"); sys.exit(bool(bad))

#!/usr/bin/env uv run --quiet --script
# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["sans-engine"]
# [tool.uv.sources]
# sans-engine = { path = "../engine", editable = true }
# ///
import re, sys
from engine.paths import DIST
from engine.shape import Shaper
draw = Shaper(sys.argv[3] if len(sys.argv) > 3 else DIST / "SansAnglais-Regular.ttf")
norm = lambda s: re.sub(r"\s+", "", s.replace("’", "'").lower())
want = [l.rstrip("\n") for l in open(sys.argv[2])]; rows = [(s.rstrip("\n"), w) for s, w in zip(open(sys.argv[1]), want)]
bad = [(s, g, w) for s, w in rows if norm(g := draw(s)) != norm(w)]
for r in bad[:10]: print(" | ".join(r))
print(f"{len(rows) - len(bad)}/{len(rows)} match"); sys.exit(len(bad) > len(rows) * 0.02)

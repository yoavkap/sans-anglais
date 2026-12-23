#!/usr/bin/env uv run --quiet --script
# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["sans-engine"]
# [tool.uv.sources]
# sans-engine = { path = "../engine", editable = true }
# ///
import sys
from engine.paths import DIST
from engine.shape import Shaper
draw = Shaper(DIST / "SansAnglais-Regular.ttf")
for t in sys.argv[1:]: print(f"{t!r} => {draw(t)!r}")

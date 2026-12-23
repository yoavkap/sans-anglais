#!/usr/bin/env uv run --quiet --script
# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["sans-engine"]
# [tool.uv.sources]
# sans-engine = { path = "../engine", editable = true }
# ///
import subprocess, sys, tempfile
from pathlib import Path
from engine.paths import DIST
from engine.shape import Shaper
HERE = Path(__file__).parent; font = DIST / "SansAnglais-Regular.ttf"; draw = Shaper(font)
with tempfile.TemporaryDirectory() as t:
    lines = [l.strip() for f in ("everyday.en", "holdout.en") for l in open(HERE / f)]
    Path(t, "lines").write_text("".join(f"{l}\t{draw(l)}\n" for l in lines))
    subprocess.run(["swiftc", "-O", HERE / "safari.swift", "-o", Path(t, "run")], check=True)
    out = subprocess.run([Path(t, "run"), font, Path(t, "lines")], check=True, capture_output=True, text=True).stdout
print(out, end=""); sys.exit(out.count("\n") > 1)

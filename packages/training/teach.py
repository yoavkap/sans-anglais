#!/usr/bin/env uv run --quiet --script
# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["sans-engine", "ctranslate2", "sentencepiece"]
# [tool.uv.sources]
# sans-engine = { path = "../engine", editable = true }
# ///
import sys, time
from pathlib import Path
import ctranslate2, sentencepiece as spm
import os; DEV = os.environ.get("DEV", "cpu")
from engine.paths import DATA as W
inp, out = sys.argv[1:3]; th = int(sys.argv[3]) if len(sys.argv) > 3 else 1
L = Path(inp).read_text().splitlines()
if len(sys.argv) > 4: L = L[: int(sys.argv[4])]
S = spm.SentencePieceProcessor(str(W / "opus/source.spm")); T = spm.SentencePieceProcessor(str(W / "opus/target.spm"))
tr = ctranslate2.Translator(str(W / "ct2"), device=DEV, compute_type="float16" if DEV == "mps" else "int8", inter_threads=th, intra_threads=1)
t = time.time(); f = open(out, "w")
for i in range(0, len(L), 8192):
    res = tr.translate_batch([S.encode(x, out_type=str) + ["</s>"] for x in L[i:i+8192]],
        beam_size=2, max_batch_size=16384 if DEV == "mps" else 2048, batch_type="tokens", max_decoding_length=64)
    f.writelines(T.decode(r.hypotheses[0]).replace("\n", " ") + "\n" for r in res); f.flush()
    print(i + len(res), round((i + len(res)) / (time.time() - t)), "/s", flush=True)

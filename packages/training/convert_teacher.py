#!/usr/bin/env uv run --quiet --script
# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["sans-engine", "ctranslate2", "transformers<5", "torch", "msgpack", "numpy", "sentencepiece", "sacremoses", "huggingface_hub"]
# [tool.uv.sources]
# sans-engine = { path = "../engine", editable = true }
# ///
from pathlib import Path
from huggingface_hub import snapshot_download
import msgpack
import numpy as np
import torch
from transformers import MarianConfig, MarianMTModel, MarianTokenizer
from ctranslate2.converters import TransformersConverter
from engine.paths import DATA as W
src = snapshot_download("Helsinki-NLP/opus-mt-en-fr", local_dir=W / "opus",
    allow_patterns=["*.json", "*.spm", "flax_model.msgpack", "README.md"])

def array(code, data):
    assert code == 1, code
    shape, dtype, raw = msgpack.unpackb(data, raw=False)
    return np.frombuffer(raw, dtype=dtype).reshape(shape)

def flat(tree, path=()):
    for k, v in tree.items():
        if isinstance(v, dict):
            yield from flat(v, path + (k,))
        else:
            yield path + (k,), v

state = {}
for path, value in flat(msgpack.unpackb(Path(src, "flax_model.msgpack").read_bytes(), ext_hook=array, raw=False, strict_map_key=False)):
    *head, leaf = path
    if leaf == "kernel":
        value = value.T
    leaf = {"kernel": "weight", "scale": "weight", "embedding": "weight"}.get(leaf, leaf)
    state[".".join([*head, leaf])] = torch.tensor(np.array(value))
model = MarianMTModel(MarianConfig.from_pretrained(src))
missing, extra = model.load_state_dict(state, strict=False)
print("missing", missing, "extra", extra)
allowed = ("embed_positions.weight", "embed_tokens.weight", "lm_head.weight")
assert not extra and all(k.endswith(allowed) for k in missing)
model.tie_weights()
model.save_pretrained(W / "opus_safe")
MarianTokenizer.from_pretrained(src).save_pretrained(W / "opus_safe")
TransformersConverter(str(W / "opus_safe"), copy_files=["source.spm", "target.spm"]).convert(str(W / "ct2"), quantization="int8", force=True)
print("converted")

#!/usr/bin/env uv run --quiet --script
# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["sans-engine"]
# [tool.uv.sources]
# sans-engine = { path = "../engine", editable = true }
# ///
import collections
from engine.paths import DATA
from engine.text import ALIAS, EN, en_tokens
words, starts = collections.Counter(), collections.Counter()
for name in "abc":
    if not (DATA / f"{name}.en").exists(): continue
    for line in open(DATA / f"{name}.en"):
        words.update(en_tokens(line)); e = [ALIAS.get(t, t) for t in EN.findall(line.lower())]
        for k in (2, 3, 4, 5):
            if len(e) > k and all(t[0].isalpha() for t in e[:k]): starts[" ".join(e[:k])] += 1
def tidy(s):
    s = " ".join("I" + w[1:] if w == "i" or w.startswith("i'") else w for w in s.split())
    return s[0].upper() + s[1:]
W = [w for w, _ in words.most_common(19000) if w[0].isalpha()]; P = [tidy(p) for p, n in starts.most_common(90000) if n >= 4]
(DATA / "words.en").write_text("\n".join(W) + "\n"); (DATA / "prefix.en").write_text("\n".join(P) + "\n")
print(len(W), "words", len(P), "beginnings")

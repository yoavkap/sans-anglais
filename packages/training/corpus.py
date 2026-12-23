#!/usr/bin/env uv run --quiet --script
# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["sans-engine"]
# [tool.uv.sources]
# sans-engine = { path = "../engine", editable = true }
# ///
import random, re
from pathlib import Path
from engine.paths import DATA as W
random.seed(7)
for name in ("eng/eng_sentences.tsv", "fra/fra_sentences.tsv", "eng/eng-fra_links.tsv"):
    to = W / name.split("/")[1]
    if not to.exists():
        import bz2, urllib.request
        W.mkdir(exist_ok=True); to.write_bytes(bz2.decompress(urllib.request.urlopen(f"https://downloads.tatoeba.org/exports/per_language/{name}.bz2").read()))
def load(p): return {a[0]: a[2] for a in (l.rstrip("\n").split("\t") for l in open(W / p)) if len(a) == 3}
en, fr = load("eng_sentences.tsv"), load("fra_sentences.tsv")
norm = lambda s: re.sub(r"\s+", " ", s.replace("’", "'").replace("“", '"').replace("”", '"')).strip()
key = lambda s: re.sub(r"[^a-z0-9' ]", "", s.lower()).strip()
refs = {}
for l in open(W / "eng-fra_links.tsv"):
    a, b = l.split()[:2]
    if a in en and b in fr: refs.setdefault(key(norm(en[a])), (norm(en[a]), set()))[1].add(norm(fr[b]))
pool = [k for k, (e, _) in refs.items() if 3 <= len(e.split()) <= 12 and e.isascii()]
random.shuffle(pool)
held = set(pool[:6000])
for name, ks in (("dev", pool[:3000]), ("test", pool[3000:6000])):
    (W / f"{name}.en").write_text("".join(refs[k][0] + "\n" for k in ks))
    (W / f"{name}.ref").write_text("".join("\t".join(sorted(refs[k][1])) + "\n" for k in ks))
seen, out = set(held), []
for s in map(norm, en.values()):
    k = key(s)
    if k in seen or not s.isascii() or not 1 <= len(s.split()) <= 14: continue
    seen.add(k); out.append(s)
random.shuffle(out)
(W / "a.en").write_text("\n".join(out) + "\n")
print(len(out), "train", len(pool), "ref pool")

#!/usr/bin/env uv run --quiet --script
# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["sans-engine"]
# [tool.uv.sources]
# sans-engine = { path = "../engine", editable = true }
# ///
import collections, json, sys
from pathlib import Path
from engine.post import expand
from engine.paths import DATA as W
STRONG_M, STRONG_F = {"un", "cet", "aucun"}, {"une", "cette", "aucune"}
uni, bi = collections.Counter(), collections.Counter()
for l in open(W / sys.argv[1]):
    t = expand(" ".join(l.rstrip("\n").split("\t")[1:]).replace("*", " ").split())
    uni.update(t); bi.update(zip(t, t[1:]))
nx = collections.defaultdict(lambda: [0, 0]); pv = collections.defaultdict(lambda: [0, 0])
for (a, b), n in bi.items():
    if a in STRONG_M: nx[b][0] += n
    if a in STRONG_F: nx[b][1] += n
def fem(m):
    if m.endswith("e"): return []
    o = [m + "e"]
    for a, b in (("eux", "euse"), ("f", "ve"), ("eau", "elle"), ("en", "enne"), ("on", "onne"), ("er", "ère"), ("el", "elle"), ("c", "che"), ("il", "ille"), ("eur", "euse"), ("ieux", "ieille"), ("os", "osse"), ("as", "asse"), ("ou", "olle"), ("oux", "ouce"), ("oux", "ousse"), ("ong", "ongue"), ("et", "ète"), ("ul", "ulle"), ("eur", "rice"), ("ais", "aîche")):
        if m.endswith(a): o.append(m[:-len(a)] + b)
    return o
cand = {m: f for m in uni if m.isalpha() and m.islower() and len(m) > 2 and uni[m] >= 8 for f in fem(m) if uni.get(f, 0) >= 4}
best = {}
for m, f in cand.items():
    if f not in best or uni[m] > uni[best[f]]: best[f] = m
cand = {m: f for f, m in best.items()}
noun = {}
for w, (m, f) in nx.items():
    if w.isalpha() and m + f >= 3 and max(m, f) / (m + f) >= 0.93 and (m + f) / uni[w] > 0.02 and w.islower(): noun[w] = "m" if m > f else "f"
s = collections.defaultdict(lambda: [0, 0, 0, 0])
inv = {f: m for m, f in cand.items()}
for (a, b), n in bi.items():
    for x, y in ((a, b), (b, a)):
        g = noun.get(y)
        if g and y not in cand and y not in inv:
            if x in cand: s[x][0 if g == "m" else 1] += n
            if x in inv: s[inv[x]][2 if g == "m" else 3] += n
pairs = {}
for m, (mm, mf, fm, ff) in s.items():
    if mm >= 3 and ff >= 3 and mm / (mm + fm) > 0.8 and ff / (ff + mf) > 0.8: pairs[m] = cand[m]
both = set(pairs) | set(pairs.values())
noun = {w: g for w, g in noun.items() if w not in both and w not in ("autre", "seul", "peu", "tel", "telle", "jeune", "petite", "fois", "tout", "toute", "bien", "peu", "plus", "seule")}
for m, f in pairs.items(): noun.pop(m, None); noun.pop(f, None)
noun |= {"elle": "f", "il": "m"}
json.dump({"noun": noun, "adj": pairs}, open(W / "gender.json", "w"), ensure_ascii=False)
print(len(noun), "nouns", len(pairs), "adjective pairs")
print(sorted(pairs.items(), key=lambda p: -uni[p[0]])[:90])
top = sorted(noun, key=lambda w: -uni[w]); print([(w, noun[w]) for w in top[:120]])

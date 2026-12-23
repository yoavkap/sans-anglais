#!/usr/bin/env uv run --quiet --script
# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["sans-engine", "sacrebleu"]
# [tool.uv.sources]
# sans-engine = { path = "../engine", editable = true }
# ///
import collections, math, re, sys
from pathlib import Path
import sacrebleu
from engine.paths import DATA as W, ROOT, load_model, save_model
from engine import post
from engine.post import Elide, expand, finish, text
from engine.text import ALIAS, en_tokens, fr_tokens, merge
TIERS = 14
d = load_model(sys.argv[1]); post.use(d["gender"]); S = d["SRC"]; V, C = d["vocab"], d["chunks"]
xc, yc = d["xc"], d["yc"]; ids = {w: i + 10 for i, w in enumerate(V)}; elide = Elide(d["h"])
cid = {c: i + 10 for i, c in enumerate(C)}
def decoder(rules):
    table, shapes = {}, collections.defaultdict(set)
    for cl, l, x, r, y, s in rules:
        k = (cl, x, tuple(l), tuple(r))
        if k not in table or s > table[k][0]: table[k] = (s, y)
        shapes[x].add((cl, len(l), len(r)))
    rooted = {r[2] for r in rules if not r[1] and not r[3]}
    yk = lambda v: xc[v - S] + 1000 if v >= S else yc[v]
    def run(e):
        for i, t in enumerate(e[:-1]):
            if t in ".?!": return run(e[:i + 1]) + run(e[i + 1:])
        x = [ids.get(t, 1) for t in e]; x = [i if i in rooted else 1 for i in x] + [0] * 8; Y = [2, 2, 2]; out = []
        for i, w in enumerate(e):
            if x[i] == 1: out.append("\0" + w); Y.append(3); continue
            best = (0, 3)
            for cl, l, r in shapes[x[i]]:
                L, R = Y[:-l - 1:-1] if l else [], x[i + 1:i + 1 + r]
                if cl: L, R = [yk(v) for v in L], [xc[v] for v in R]
                best = max(best, table.get((cl, x[i], tuple(L), tuple(R)), best))
            Y.append(best[1]); out.append(C[best[1] - 10] if 10 <= best[1] < S else "")
        return out
    return lambda s: text(finish(run(en_tokens(s)), elide))
FEW = 3
def covered(words):
    n, k = collections.Counter(), collections.Counter()
    for row in open(W / "full.chunks"):
        a = row.rstrip("\n").split("\t"); e = a[0].split()
        if not words.intersection(e): continue
        it = iter(expand([t for c in a[1:] for t in c.replace("*", "* ").split()]))
        c = [" ".join(next(it) for _ in c.replace("*", "* ").split()).replace("* ", "*") for c in a[1:]]
        e, c = merge([ALIAS.get(t, t) for t in e], c)
        z = [(a_, b_) for a_, b_ in zip(e, c) if a_ not in ".,?!;:" ]
        x = [ids.get(a_, 1) for a_, _ in z] + [0]; y = [cid.get(b_, 3) if b_ else x[i] + S if x[i] != 1 else 3 for i, (_, b_) in enumerate(z)]
        for i, (a_, b_) in enumerate(z):
            if a_ not in words: continue
            left = []
            for j in range(i - 1, -2, -1):
                left.append(y[j] if j >= 0 else 2)
                if left[-1] < S: break
            left = tuple(left)
            for key in (left, None), (None, (x[i + 1],)), (left, (x[i + 1],)):
                if key[0] and (3 in key[0] or len(key[0]) > 4) or key[1] == (1,): continue
                n[x[i], key] += 1; k[x[i], key] += not b_
    out = []
    for (x, (l, r)), m in n.items():
        c = k[x, (l, r)]
        if m < 3 or c / m < SURE: continue
        l, r = list(l or ()), list(r or ())
        p = (c + 0.05) / (m + 0.7) + 0.03 * (len(l) + len(r)) - 0.1 * (not r)
        out.append([0, l, x, r, x + S, math.floor(max(p, 0) * TIERS) + 0.51 + 0.3 * p])
    return out
def patch(rules, common, need):
    solo = {}
    for w, f in zip(open(W / "words.en"), open(W / "words.fr")):
        f = [t for t in fr_tokens(f) if t[0].isalpha()]
        f = " ".join(expand([t.lower() if t.lower() in lower else t for t in f]))
        if f and len(f.split()) <= 3: solo[w.strip()] = f
    usual = collections.defaultdict(collections.Counter)
    for cl, l, x, r, y, s in rules:
        if y < S and "*" not in C[y - 10] and len(C[y - 10].split()) == 1: usual[x][C[y - 10]] += 1
    out, saved, english = [], 0, 0
    for q in rules:
        cl, l, x, r, y, s = q
        if y >= S and x - 10 >= common and V[x - 10][0].isalpha() and V[x - 10] != "'s":
            if not l and not r:
                w = V[x - 10]; f = solo.get(w); top = usual[x].most_common(1)
                if top and top[0][1] >= FEW and usual[x][f] < top[0][1]: f = top[0][0]
                if f not in cid:
                    if f is None: f = w; english += 1
                    C.append(f); yc.insert(len(C) + 9, 9); cid[f] = len(C) + 9
                q = [cl, l, x, r, cid[f], s]; saved += 1
            elif math.floor(s) < need or CHAIN and l and all(v >= (1000 if cl else S) for v in l): continue
            elif CHAIN > 1 and not l and math.floor(s) < 12: continue
        out.append(q)
    have = {(tuple(q[1]), q[2], tuple(q[3])) for q in out if not q[0]}
    extra = [q for q in SKIPS if (CHAIN < 2 or q[1] or q[5] > 12) and (tuple(q[1]), q[2], tuple(q[3])) not in have and q[2] - 10 >= common]
    return out + extra, saved, english
lower = {t for c in C for t in c.replace("*", " ").split() if t.islower()}
bare = lambda s: re.sub(r"\s+", " ", re.sub(r"[.,?!;:\"]", " ", s)).strip()
src = [l.strip() for l in open(W / "dev.en")][:1500]; refs = [[bare(x) for x in l.rstrip("\n").split("\t")] for l in open(W / "dev.ref")][:1500]
R = [[r[i] if i < len(r) else None for r in refs] for i in range(8)]; casual = [bare(s).lower().replace("'", "") for s in src]
hs, ht = [bare(l.strip()).lower().replace("'", "") for l in open(ROOT / "packages/tests/holdout.en")], [[bare(l.strip()) for l in open(W / "holdout.fr")]]
def score(run):
    a, h = [run(s) for s in casual], [run(s) for s in hs]
    b = lambda x, y: sacrebleu.corpus_bleu(x, y, lowercase=True).score
    c = lambda x, y: sacrebleu.corpus_chrf([s.lower() for s in x], [[s and s.lower() for s in r] for r in y]).score
    return f"dev BLEU {b(a, R):.1f} chrF {c(a, R):.1f} | unseen phrases BLEU {b(h, ht):.1f} chrF {c(h, ht):.1f}"
TRY = ["i am guy", "i am a nice guy", "i am a guy", "guy", "he is a nice guy", "i am a programmer", "who are you with", "i miss you", "of course", "i need help", "my friend is a pilot", "her parents hate me", "my back hurts", "i love that guy", "nice guy", "i am zorblax", "he is a cool dude", "i am superman", "i have a guy", "hello guys", "the black cat is sleeping", "the little girl is playing", "where do you live", "youre welcome", "i want to learn french", "when does the train leave", "she is a good girl", "he is a bad man", "i want a nice house", "i am a happy person", "you are a good friend"]
base = d["rules"]; silent = {V[q[2] - 10] for q in base if not q[1] and not q[3] and q[4] >= S and q[2] - 10 >= 60}; SURE = 0.75
run = decoder(base); print("before        ", score(run), flush=True); print("   ", [run(t) for t in TRY])
SKIPS = covered(silent); print(len(silent), "words,", len(SKIPS), "skips recovered", flush=True)
n0, y0 = len(C), len(yc); options = [(150, 0, 1), (150, 0, 2), (60, 0, 1), (60, 0, 2)] if len(sys.argv) < 3 else [(150, 0, 2)]
for common, need, chain in options:
    CHAIN = chain; rules, saved, english = patch(base, common, need); run = decoder(rules)
    print((common, need, chain), score(run), f"| {len(base) - len(rules)} weak skips dropped, {saved} words saved, {english} stay English, {len(C) - n0} new chunks", flush=True); print("   ", [run(t) for t in TRY])
if len(sys.argv) > 2:
    d["rules"] = rules; d["elide"] = {w: w in elide for c in C for w in c.replace("*", " ").split()}; save_model(d, sys.argv[2])
    out = Path(sys.argv[2]).name; (W / (out + ".casual.en")).write_text("".join(c + " \n" for c in casual)); (W / (out + ".casual.hyp")).write_text("".join(run(c) + "\n" for c in casual))

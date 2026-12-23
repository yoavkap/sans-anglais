#!/usr/bin/env uv run --quiet --script
# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["sans-engine", "numpy", "sacrebleu", "scikit-learn"]
# [tool.uv.sources]
# sans-engine = { path = "../engine", editable = true }
# ///
import sys, os, time, collections
from pathlib import Path
import numpy as np, sacrebleu
from engine.text import en_tokens, fr_tokens, PUNCT, ALIAS, merge
import json
from engine import post
from engine.post import Elide, expand, finish, text
from engine.paths import DATA as W, ROOT, save_model
TAG, VOC, MINC, THETA = sys.argv[1:5] if len(sys.argv) > 4 else ("full", 15500, 6, 1)
VOC, MINC, THETA = int(VOC), int(MINC), float(THETA)
A, B, D, DL = map(float, os.environ.get("PRI", "0.05,0.7,0.03,0.1").split(","))
NULLP = float(os.environ.get("NULLP", "0")); CP = float(os.environ.get("CP", "0.05"))
YOU = os.environ.get("YOU", ""); OUT = sys.argv[5] if len(sys.argv) > 5 else "model.json.gz"
CL = int(os.environ.get("CLASSES", "300")); TIERS = 14
gender = json.loads((W / "gender.json").read_text()); post.use(gender)
T = [(0,0),(0,1),(1,0),(0,2),(1,1),(2,0),(0,3),(1,2),(2,1),(1,3),(2,2),(3,1),(0,4),(1,4),(2,3),(3,2),(0,5),(2,4),]
T = [(l, r, 0) for l, r in T]
if CL: T += [(l, r, 1) for l, r in [(0,1),(1,0),(1,1),(0,2),(2,0),(1,2),(2,1),(2,2),(0,3),(1,3),(2,3)]]
t0 = time.time(); say = lambda *a: print("%5.0fs" % (time.time() - t0), *a, flush=True)
import random; rnd = random.Random(5); CASUAL = float(os.environ.get("CASUAL", "1")); LONG = float(os.environ.get("LONG", "0.5")); TIDY = float(os.environ.get("TIDY", "0.5"))
GREET = ["hello"] * 4 + ["hi"] * 3 + ["hey"] * 3 + "thanks ok okay yes no sorry please so and but because".split()
SLOPPY = {"it's": "its", "we're": "were", "i'll": "ill", "i'd": "id", "we'll": "well"}; SOLO = {}
def solo_words():
    uni = collections.Counter(t for l in open(W / f"{TAG}.chunks") for x in l.rstrip("\n").split("\t")[1:] for t in x.replace("*", "").split())
    for w, f in zip(open(W / "words.en"), open(W / "words.fr")):
        f = [t for t in fr_tokens(f) if t[0].isalpha()]
        f = [t.lower() if uni[t.lower()] >= uni[t] else t for t in f]
        if f and len(f) <= 4: SOLO[w.strip()] = " ".join(expand(f))
def load():
    solo_words(); E, C = [[w] for w in SOLO for _ in "12"], [[f] for f in SOLO.values() for _ in "12"]
    for l in open(W / f"{TAG}.chunks"):
        a = l.rstrip("\n").split("\t"); e = [ALIAS.get(t, t) for t in a[0].split()]
        full = expand([t for x in a[1:] for t in x.replace("*", "* ").split()])
        it = iter(full); c = []
        for x in a[1:]:
            c.append(" ".join(next(it) for _ in x.replace("*", "* ").split()).replace("* ", "*"))
        if YOU == "tu" and any(e_ in ("you", "your", "you're", "yours") for e_ in e) and any(t in ("vous", "-vous", "votre", "vos") for t in full): continue
        made = False
        if len(e) > 12 or (len(e) > 8 and rnd.random() > LONG): continue
        if CASUAL and rnd.random() < CASUAL * (1 if len(e) <= 9 else 0.4):
            z = [(a_, b_) for a_, b_ in zip(e, c) if not (a_ in PUNCT and (not b_ or b_ in PUNCT))]
            if z and not any(a_ in ".?!" or set(b_.split()) & PUNCT for a_, b_ in z):
                g = rnd.choice(GREET)
                if rnd.random() < 0.25 and g in SOLO: z.insert(0, (g, SOLO[g]))
                e_, c_ = merge([a_ for a_, _ in z], [b_ for _, b_ in z]); E.append([SLOPPY.get(t, t) if rnd.random() < 0.8 else t for t in e_]); C.append(c_); made = True
        if made and rnd.random() > TIDY: continue
        e, c = merge(e, c)
        k = 0
        for i, t in enumerate(e):
            if t in ".?!" or i == len(e) - 1:
                if t in ".?!" and c[i] not in (".", "?", "!"): break
                E.append(e[k:i + 1]); C.append(c[k:i + 1]); k = i + 1
    return E, C
E, C = load(); say(len(E), "sentences")
ec = collections.Counter(t for e in E for t in e); 
vocab = [w for w, n in ec.most_common(VOC) if n > 1 and not w[0].isdigit()]
eid = {w: i + 10 for i, w in enumerate(vocab)}
cc = collections.Counter(c for r in C for c in r); chunks = [c for c, n in cc.most_common(int(os.environ.get("TOPC", "34000"))) if n >= MINC]
cid = {c: i + 10 for i, c in enumerate(chunks)}
PL, PR = 3, 6
def flat(rows, ids, unk):
    lens = np.array([len(r) for r in rows]); starts = np.concatenate([[0], np.cumsum(lens + PL + PR)[:-1]]) + PL
    a = np.zeros(int((lens + PL + PR).sum()), np.int64)
    pos = np.concatenate([np.arange(s, s + n) for s, n in zip(starts, lens)])
    a[pos] = np.fromiter((ids.get(t, unk) for r in rows for t in r), np.int64, len(pos))
    return a, pos, starts
X, pos, st = flat(E, eid, 1); Y, _, _ = flat(C, cid, 3)
for k in range(1, PL + 1): Y[st - k] = 2
NULL = cid[""]; SRC = 1_000_000
z = pos[Y[pos] == NULL]; Y[z] = np.where(X[z] == 1, 3, X[z] + SRC)
say(len(pos), "positions", len(vocab), "words", len(chunks), "chunks")
M = np.uint64(0x9E3779B97F4A7C15)
def mix(h, v):
    h = (h ^ (v.astype(np.uint64) + np.uint64(0x1234567))) * M; return h ^ (h >> np.uint64(29))
def cluster(seq, at, n, k, seed):
    from sklearn.cluster import MiniBatchKMeans
    from sklearn.decomposition import TruncatedSVD
    from sklearn.preprocessing import normalize
    from scipy.sparse import coo_matrix, hstack
    top = np.argsort(-np.bincount(seq[at], minlength=n))[:3000]; col = np.full(n, -1); col[top] = np.arange(len(top)); F = []
    for d in (-2, -1, 1, 2):
        c = col[seq[at + d]]; m = c >= 0
        A = coo_matrix((np.ones(m.sum()), (seq[at][m], c[m])), (n, len(top))).tocsr(); A.sum_duplicates()
        tot = A.sum(); pr = np.asarray(A.sum(1)).ravel(); pc = np.asarray(A.sum(0)).ravel(); co = A.tocoo()
        v = np.log(co.data * tot / (pr[co.row] * pc[co.col])); v = np.maximum(v, 0) * (1 if abs(d) == 1 else 0.5)
        F.append(coo_matrix((v, (co.row, co.col)), A.shape))
    Z = normalize(TruncatedSVD(60, random_state=seed, n_iter=3).fit_transform(hstack(F).tocsr()))
    return MiniBatchKMeans(k, random_state=seed, n_init=2, batch_size=4096, max_iter=60).fit_predict(Z)
XC = YC = None
if CL:
    nx, ny_ = len(vocab) + 10, len(chunks) + 10
    xc = cluster(X, pos, nx, CL, 1) + 10; xc[:10] = np.arange(10)
    Yd = np.where(Y >= SRC, xc[np.where(Y >= SRC, Y - SRC, 0)] + ny_, Y)
    yc = cluster(Yd, pos, ny_ + CL + 10, CL, 2) + 10; yc[:10] = np.arange(10)
    say("classes ready")
    XC = lambda v: xc[v]
    YC = lambda v: np.where(v >= SRC, xc[np.where(v >= SRC, v - SRC, 0)] + 1000, yc[np.where(v >= SRC, 0, v)])
def keys(X, Y, p, l, r, cl=0):
    if cl: 
        lx, ly = XC, YC
    else: lx = ly = lambda v: v
    h = mix(np.full(len(p), (cl * 256 + l * 16 + r + 1) * 0xD6E8FEB86659FD93 % 2**64, np.uint64), X[p])
    for k in range(1, l + 1): h = mix(h, ly(Y[p - k]))
    for k in range(1, r + 1): h = mix(h, lx(X[p + k]))
    return h
good = (X[pos] != 1) & (Y[pos] != 3); p = pos[good]; y = Y[p]
P, N = len(p), len(T)
score = np.zeros((P, N), np.float32); rule = np.full((P, N), -1, np.int32)
R = []; base = 0; solo = []
for t, (l, r, cl) in enumerate(T):
    h = keys(X, Y, p, l, r, cl)
    o = np.lexsort((y, h)); hs, ys = h[o], y[o]
    nh = np.r_[True, hs[1:] != hs[:-1]]; ny = nh | np.r_[True, ys[1:] != ys[:-1]]
    g = np.cumsum(nh) - 1; run = np.flatnonzero(ny); cnt = np.diff(np.r_[run, P]); rg = g[run]
    n = np.bincount(g); oo = np.lexsort((-cnt, rg)); first = np.r_[True, rg[oo][1:] != rg[oo][:-1]]
    b = oo[first]; c = cnt[b]; by = ys[run[b]]; first_i = o[np.flatnonzero(nh)]
    q = p[first_i]; ok = np.ones(len(q), bool)
    for k in range(1, l + 1): ok &= (Y[q - k] != 3) & ((Y[q - k] != 2) | (k == 1) | (Y[q - k + 1] != 2))
    for k in range(1, r + 1): ok &= (X[q + k] != 1) & ((X[q + k] != 0) | (k == 1) | (X[q + k - 1] != 0))
    ok &= (n >= 2) | ((l, r) == (0, 0))
    if cl: ok &= n >= 3
    s = ((c + A) / (n + B) + D * (l + r) - DL * (r == 0) * (l > 0) + 1e-3 - (CP if cl else 0) - NULLP * ((by == NULL) | (by >= SRC)))
    s = (np.floor(np.maximum(s, 0) * TIERS) + 0.5 * (cl == 0) + 0.3 * s + 0.01).astype(np.float32) * ok
    if (l, r, cl) == (1, 1, 0):
        for i in np.flatnonzero((Y[q - 1] == 2) & (X[q + 1] == 0)):
            c1 = cid.get(SOLO.get(vocab[X[q[i]] - 10]))
            if c1: by[i] = c1; s[i] = TIERS + 3.9; solo.append(base + i)
    ri = np.empty(P, np.int64); ri[o] = g
    rule[:, t] = np.where(ok[ri], ri + base, -1); score[:, t] = s[ri]
    if P > 3e6: say("template", (l, r, cl))
    R.append((np.full(len(q), t, np.int8), q, by, s, n, h[first_i])); base += len(q)
RT, RQ, RY, RS, RN, RH = map(np.concatenate, zip(*R)); say(base, "contexts")
rank = np.argsort(-score, 1, kind="stable").astype(np.int8)
rule = np.take_along_axis(rule, rank, 1); del score
alive = RS > 0; rng = np.random.default_rng(0)
def fire(alive):
    live = (rule >= 0) & alive[rule]
    f = live.argmax(1); has = live[np.arange(P), f]; live[np.arange(P), f] = False
    s = live.argmax(1); has2 = live[np.arange(P), s]
    return np.where(has, rule[np.arange(P), f], -1), np.where(has2, rule[np.arange(P), s], -1)
root = RT == 0; root[solo] = True
for it in range(14):
    a, b = fire(alive); hit = (RY[a] == y) & (a >= 0)
    gain = np.bincount(a[a >= 0], (hit.astype(int) - ((RY[b] == y) & (b >= 0)))[a >= 0], base)
    bad = alive & (gain <= (0 if it < 4 else THETA)) & ~root
    if it < 10: bad &= rng.random(base) < 0.6
    if it % 4 == 0 or it == 13: say("round", it, "rules", int(alive.sum()), "train acc %.3f" % hit.mean())
    alive &= ~bad
keep = np.flatnonzero(alive); say("kept", len(keep), "by template", dict(zip(T, np.bincount(RT[keep], minlength=N).tolist())))
assert len(np.unique(RH[keep])) == len(keep), "hash collision"
table = {int(RH[i]): (float(RS[i]), int(RY[i])) for i in keep}
used = {int(RY[i]) for i in keep}; say("chunks used", len(used))
le = collections.Counter(); 
for r in C:
    t = " ".join(r).replace("*", "").split()
    for a, b in zip(t, t[1:]):
        if a == "l'": le[b] += 1
        elif a in ("le", "la", "de", "je", "ne") and b[0] in "h": le[b] -= 1
elide = Elide(le)
rooted = {int(X[RQ[i]]) for i in keep if RT[i] == 0}
def decode(e):
    if any(t in ".?!" for t in e[:-1]):
        i = next(i for i, t in enumerate(e) if t in ".?!"); return decode(e[:i + 1]) + decode(e[i + 1:])
    x = [i if i in rooted else 1 for i in (eid.get(t, 1) for t in e)]; X1 = np.array([0]*PL + x + [0]*PR); Y1 = np.zeros_like(X1); Y1[:PL] = 2; out = []
    for i, w in enumerate(e):
        q = np.array([i + PL])
        if x[i] == 1: out.append("\0" + w); Y1[i + PL] = 3; continue
        s, b = max((table.get(int(keys(X1, Y1, q, l, r, cl)[0]), (0, 3)) for l, r, cl in T), key=lambda v: v[0])
        Y1[i + PL] = b; out.append(chunks[b - 10] if 10 <= b < SRC else "")
    return out
if __name__ == "__main__":
    n = 1500; src = [l.strip() for l in open(W / "dev.en")][:n]
    hyp = [text(finish(decode(en_tokens(s)), elide)) for s in src]
    refs = [l.rstrip("\n").split("\t") for l in open(W / "dev.ref")][:n]; tea = [l.strip() for l in open(W / "dev.mps.fr")][:n]
    k = 8; R = [[r[i] if i < len(r) else None for r in refs] for i in range(k)]
    for name, rr in (("human refs", R), ("teacher", [tea])):
        say(name, "BLEU %.1f chrF %.1f" % (sacrebleu.corpus_bleu(hyp, rr, lowercase=True).score, sacrebleu.corpus_chrf(hyp, rr).score))
    if OUT: (W / (OUT + ".hyp")).write_text("\n".join(hyp) + "\n")
    import re
    bare = lambda s: re.sub(r"\s+", " ", re.sub(r"[.,?!;:\"]", " ", s)).strip()
    csrc = [bare(s).lower().replace("'", "") for s in src]; chyp = [text(finish(decode(en_tokens(s)), elide)) for s in csrc]
    cR = [[x and bare(x) for x in r] for r in R]
    say("casual BLEU %.1f" % sacrebleu.corpus_bleu(chyp, cR, lowercase=True).score, "| same measure, tidy input %.1f" % sacrebleu.corpus_bleu([bare(h) for h in hyp], cR, lowercase=True).score)
    sh = [i for i, x in enumerate(csrc) if len(x.split()) <= 7]
    say("SHORT casual BLEU %.1f chrF %.1f" % (sacrebleu.corpus_bleu([chyp[i] for i in sh], [[r[i] for i in sh] for r in cR], lowercase=True).score, sacrebleu.corpus_chrf([chyp[i].lower() for i in sh], [[r[i] and r[i].lower() for i in sh] for r in cR]).score), len(sh), "sentences")
    if OUT: (W / (OUT + ".casual.en")).write_text("\n".join(s + " " for s in csrc) + "\n"); (W / (OUT + ".casual.hyp")).write_text("\n".join(chyp) + "\n")
    ev = [l.strip() for l in open(ROOT / "packages/tests/everyday.en")]; got = [text(finish(decode(en_tokens(s)), elide)) for s in ev]
    et = [[bare(l.strip()) for l in open(W / "everyday.fr")]]
    say("everyday BLEU %.1f" % sacrebleu.corpus_bleu(got, et, lowercase=True).score); (W / (TAG + os.environ.get("NULLP", "0") + ".everyday")).write_text("".join(f"{a} | {b}\n" for a, b in zip(ev, got)))
    for s in ["all", "i am", "i", "do you", "she has", "to", "hello whats your name", "hi how are you", "i love you", "where are you from", "i dont know what to do", "can you help me please", "hey im going to the store do you want anything", "her parents hate me"]:
        say(s, "=>", text(finish(decode(en_tokens(s)), elide)))
    for a in list(zip(src, hyp, tea))[:int(os.environ.get("SHOW", 25))]: print(" | ".join(a))
    if OUT:
        def ctx(i):
            l, r, cl = T[RT[i]]; q = RQ[i]
            L, Rr = Y[q - l:q][::-1], X[q + 1:q + 1 + r]
            if cl: L, Rr = YC(L), XC(Rr)
            return (cl, L.tolist(), int(X[q]), Rr.tolist(), int(RY[i]), float(RS[i]))
        save_model(dict(gender=gender, vocab=vocab, chunks=chunks, rules=[ctx(i) for i in keep], h=dict(le), SRC=SRC, elide={w: w in elide for c in chunks for w in c.replace("*", " ").split()}, rooted=sorted(rooted),
            xc=xc.tolist() if CL else None, yc=yc.tolist() if CL else None), W / OUT)

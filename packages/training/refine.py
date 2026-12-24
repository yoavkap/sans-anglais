#!/usr/bin/env uv run --quiet --script
# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["sans-engine", "sacrebleu"]
# [tool.uv.sources]
# sans-engine = { path = "../engine", editable = true }
# ///
import collections, math, multiprocessing as mp, os, random, re, sys, time
import sacrebleu
from engine.paths import DATA as W, ROOT, load_model, save_model
from engine.post import Elide, expand, finish, text
from engine.text import ALIAS, en_tokens, merge

IN, OUT = sys.argv[1:3]
ROUNDS, LONGEST, ROOM, SURE, COMMON = int(os.environ.get("ROUNDS", 3)), int(os.environ.get("LONGEST", 6)), int(os.environ.get("ROOM", 3500)), float(os.environ.get("SURE", 0.8)), int(os.environ.get("COMMON", 1500))
t0 = time.time(); say = lambda *a: print("%4.0fs" % (time.time() - t0), *a, flush=True)
d = load_model(IN); S, V, C, xc, yc = d["SRC"], d["vocab"], d["chunks"], d["xc"], d["yc"]
ids = {w: i + 10 for i, w in enumerate(V)}; cid = {c: i + 10 for i, c in enumerate(C)}; elide = Elide(d["h"])
rules = [tuple(map(lambda v: tuple(v) if isinstance(v, list) else v, q)) for q in d["rules"]]
rooted = {q[2] for q in rules if not q[1] and not q[3]}
used = {q[4] for q in rules if q[4] < S}


SLOPPY = {"it's": "its", "we're": "were", "i'll": "ill", "i'd": "id", "we'll": "well"}


def corpus():
    gold, ends = collections.defaultdict(collections.Counter), {}
    for row in open(W / "full.chunks"):
        a = row.rstrip("\n").split("\t"); e = a[0].split()
        if len(e) > LONGEST + 2: continue
        it = iter(expand([t for c in a[1:] for t in c.replace("*", "* ").split()]))
        c = [" ".join(next(it) for _ in c.replace("*", "* ").split()).replace("* ", "*") for c in a[1:]]
        z = [(p, q) for p, q in zip(e, c) if p not in ".,?!;:"]
        if any(set(q.split()) & set(".,?!;:") for _, q in z): continue
        e, c = merge([ALIAS.get(p, p) for p, _ in z], [q for _, q in z])
        if 1 <= len(e) <= LONGEST and all(ids.get(p) in rooted for p in e):
            gold[tuple(e)][tuple(c)] += 1
            if a[0].split()[-1] in ".?!" and a[-1] in (".", "?", "!"): ends[tuple(e)] = a[0].split()[-1], a[-1]
    out, dice = [], random.Random(5)
    for e, n in gold.items():
        c, m = n.most_common(1)[0][0], sum(n.values())
        out.append((e, c, m)); loose = tuple(SLOPPY.get(p, p) for p in e)
        if loose != e: out.append((loose, c, m))
        if e in ends and dice.random() < 0.25: out.append((e + (ends[e][0],), c + (ends[e][1],), m))
    return [(tuple(ids[p] for p in e), c, m) for e, c, m in out if all(ids.get(p) in rooted for p in e)]


def index(rules):
    table, shapes = {}, collections.defaultdict(set)
    for q in rules:
        cl, l, x, r, y, s = q; k = (cl, x, l, r)
        if k not in table or s > table[k][0]: table[k] = (s, y)
        shapes[x].add((cl, len(l), len(r)))
    return table, shapes
yk = lambda v: xc[v - S] + 1000 if v >= S else yc[v]


def pick(x, i, Y):
    best, key = (0, 3), None
    for cl, l, r in SHAPES[x[i]]:
        L, R = Y[:-l - 1:-1] if l else (), x[i + 1:i + 1 + r]
        if cl: L, R = tuple(yk(v) for v in L), tuple(xc[v] for v in R)
        k = (cl, x[i], tuple(L), tuple(R)); v = TABLE.get(k)
        if v and v > best: best, key = v, k
    return best, key


def decode(x):
    x = x + (0,) * 8; Y = [2, 2, 2]
    for i in range(len(x) - 8): Y.append(pick(x, i, Y)[0][1])
    return Y[3:]
show = lambda ys: text(finish([C[y - 10] if 10 <= y < S else "" for y in ys], elide))


def study(job):
    x, g, n = job; right = text(finish(g, elide)); out = decode(x)
    if show(out) == right: return True, []
    Y, X, wrong = [2, 2, 2], x + (0,) * 8, []
    for i, want in enumerate(g):
        y = cid.get(want, -1) if want else x[i] + S
        if y < 0: return False, [(None, want)]
        (s, got), key = pick(X, i, Y)
        if got != y: wrong.append((tuple(Y[:2:-1]) + (2,), x[i], X[i + 1:len(x) + 1], y, s))
        Y.append(y)
    return False, wrong


def audit(job):
    x, g, n = job; X, Y, out = x + (0,) * 8, [2, 2, 2], []
    for i, want in enumerate(g):
        (s, got), key = pick(X, i, Y); y = cid.get(want, -1) if want else x[i] + S
        if key in FRESH: out.append((key, got == y))
        Y.append(got)
        if got != y: break
    return out


def everyone(f, jobs):
    with mp.get_context("fork").Pool(int(os.environ.get("CORES", os.cpu_count()))) as p: return p.map(f, jobs, chunksize=2000)


bare = lambda s: re.sub(r"\s+", " ", re.sub(r"[.,?!;:\"]", " ", s)).strip()
low = lambda s: bare(s).lower().replace("'", "")
lines = lambda p: [l.rstrip("\n") for l in open(p)]
dev = [low(s) for s in lines(W / "dev.en")]; people = [[bare(x).lower() for x in l.split("\t")] for l in lines(W / "dev.ref")]
R = [[r[i] if i < len(r) else None for r in people] for i in range(8)]


def full(s):
    out, x = [], [ids.get(t, 1) for t in en_tokens(s)]; w = en_tokens(s); x = [i if i in rooted else 1 for i in x] + [0] * 8; Y = [2, 2, 2]
    for i, t in enumerate(w):
        if x[i] == 1: out.append("\0" + t); Y.append(3); continue
        y = pick(tuple(x), i, Y)[0][1]; Y.append(y); out.append(C[y - 10] if 10 <= y < S else "")
    return text(finish(out, elide))
def score():
    h = [s.lower() for s in everyone(full, dev)]
    return "dev BLEU %.1f chrF %.1f" % (sacrebleu.corpus_bleu(h, R).score, sacrebleu.corpus_chrf(h, R).score)


jobs = corpus(); random.Random(3).shuffle(jobs); cut = len(jobs) // 20; check, jobs = jobs[:cut], jobs[cut:]
TABLE, SHAPES = index(rules); FRESH = set()
say(len(jobs), "short sentences;", score())
seen = collections.defaultdict(collections.Counter)
forms = [(0, 1), (1, 0), (1, 1), (0, 2), (1, 2), (2, 1), (0, 3), (2, 2), (1, 3), (2, 3), (3, 2), (0, 4), (1, 4)]
for x, g, n in jobs:
    X, Y = x + (0,), [2]
    for i, want in enumerate(g):
        y = cid.get(want, -1) if want else x[i] + S; back = tuple(Y[::-1])
        for l, r in forms:
            if l <= len(back) and i + 1 + r <= len(X): seen[(x[i], back[:l], X[i + 1:i + 1 + r])][y] += 1
        Y.append(y)
say(len(seen), "contexts")
added = {}
for turn in range(ROUNDS):
    res = everyone(study, jobs); ok = sum(a for a, _ in res) / len(res)
    held = sum(a for a, _ in everyone(study, check)) / len(check)
    say("round", turn, "right: studied %.3f, never studied %.3f" % (ok, held), "rules +%d" % len(added))
    missing = collections.Counter(w[1] for _, ws in res for w in ws if w[0] is None)
    if turn == 0:
        room = [c for c, n in missing.most_common(ROOM) if n >= 2]
        for c in room: C.append(c); yc.insert(len(C) + 9, 9); cid[c] = len(C) + 9
        say(len(room), "new chunks")
    fresh = {}
    for _, ws in res:
        for w in ws:
            if w[0] is None: break
            back, x, ahead, y, s = w; best = None
            for l, r in forms:
                if l > len(back) or r > len(ahead): continue
                c = seen.get((x, back[:l], ahead[:r])); m = sum(c.values()) if c else 0
                if m >= 2 and c[y] / m >= SURE: best = (l, r); break
            if not best and max((v - S if v >= S else v for v in (x, *ahead)), default=0) - 10 >= COMMON: continue
            l, r = best or (min(3, len(back)), len(ahead)); k = (0, x, back[:l], ahead[:r])
            fresh[k] = (max(math.floor(s) + 1, 13) + 0.51 + 0.02 * (l + r), y)
            break
    for k, v in fresh.items():
        if k not in added or added[k][0] < v[0]: added[k] = v
    TABLE, SHAPES = index(rules + [(k[0], k[2], k[1], k[3], v[1], v[0]) for k, v in added.items()]); FRESH = set(added)
    tally = collections.defaultdict(lambda: [0, 0])
    for out in everyone(audit, jobs):
        for k, good in out: tally[k][good] += 1
    added = {k: v for k, v in added.items() if tally[k][1] > 2 * tally[k][0]}
    TABLE, SHAPES = index(rules + [(k[0], k[2], k[1], k[3], v[1], v[0]) for k, v in added.items()]); FRESH = set(added)
    say("kept", len(added), "|", score())
final = [[cl, list(l), x, list(r), y, s] for (cl, x, l, r), (s, y) in added.items()]
say("never studied: %.3f" % (sum(a for a, _ in everyone(study, check)) / len(check)))
d["rules"] = [list(q) for q in rules] + final
d["elide"] = {w: w in elide for c in C for w in c.replace("*", " ").split()}; save_model(d, OUT)
name = os.path.basename(OUT); (W / (name + ".casual.en")).write_text("".join(s + " \n" for s in dev[:1500])); (W / (name + ".casual.hyp")).write_text("".join(s + "\n" for s in everyone(full, dev[:1500])))
for s in ["good night", "i miss you", "the black cat is sleeping", "who are you", "who are you with", "i want a red car", "see you tomorrow", "long time no see", "of course", "i need help", "my friend is a pilot"]: print("  ", s, "|", full(s))

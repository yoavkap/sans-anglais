#!/usr/bin/env uv run --quiet --script
# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["sans-engine"]
# [tool.uv.sources]
# sans-engine = { path = "../engine", editable = true }
# ///
import sys, subprocess, collections
from multiprocessing import Pool
from pathlib import Path
from engine.text import en_tokens, fr_tokens
from engine.paths import DATA as W
B = W / "fast_align/bin"
TAG = sys.argv[1]; PROCS = int(sys.argv[2]) if len(sys.argv) > 2 else 4

def pairs():
    for n in ("prefix", "a", "b", "c"):
        if not (W / f"{n}.fr").exists(): continue
        with open(W / f"{n}.en") as e, open(W / f"{n}.fr") as f:
            for x, y in zip(e, f): 
                if not y.endswith("\n") or len(x.split()) > 10: continue
                x, y = x.strip(), y.strip()
                if n == "prefix": y = y.rstrip(" .…!?:,")
                if y: yield x, y

def cut(arg):
    e, f, links = arg
    n, m = len(e), len(f)
    by_f = [[] for _ in f]
    for l in links.split():
        i, j = map(int, l.split("-")); by_f[j].append(i)
    P = ".,?!;:"
    a = [None] * m
    for j, L in enumerate(by_f):
        L = [i for i in L if (e[i] in P) == (f[j] in P)]
        if L: a[j] = L
    for j in range(m - 1, -1, -1):
        if a[j] is None and j + 1 < m and a[j + 1] and f[j + 1] not in P: a[j] = [min(a[j + 1])]
    for j in range(m):
        if a[j] is None:
            if j and a[j - 1] and f[j - 1] not in P: a[j] = [max(a[j - 1])]
            else: return None
    out = [""] * n
    j = 0; last = -1
    while j < m:
        k = j; lo, hi = min(a[j]), max(a[j])
        while True:
            grew = False
            for q in range(k + 1, m):
                if min(a[q]) <= hi: 
                    if q > k: grew = True
                    lo = min(lo, *(min(a[r]) for r in range(k + 1, q + 1))); hi = max(hi, *(max(a[r]) for r in range(k + 1, q + 1))); k = q
            if not grew: break
        if lo <= last: return None
        seg = range(j, k + 1)
        toks = [f[q] for q in seg]
        if len(toks) > 7: return None
        head = [min(a[q]) for q in seg]
        srcs = sorted(set(head))
        done = False
        if len(srcs) == 2 and all(len(set(a[q])) <= 2 for q in seg):
            s, t = srcs
            pat = "".join("s" if h == s else "t" for h in head)
            runs = pat.lstrip("s"); pre = len(pat) - len(runs)
            mid = len(runs) - len(runs.lstrip("t")); post = runs[mid:]
            if mid and "t" not in post:
                star = toks[pre + mid:]
                out[s] = " ".join(toks[:pre]) + (" *" + " ".join(star) if star else "")
                out[s] = out[s].strip()
                out[t] = " ".join(toks[pre:pre + mid]); done = True
        if not done:
            if head == sorted(head):
                for h in srcs: out[h] = " ".join(t for t, g in zip(toks, head) if g == h)
            else: out[lo] = " ".join(toks)
        last = hi; j = k + 1
    return " ".join(e) + "\t" + "\t".join(out)

if __name__ == "__main__":
    mid, start = collections.Counter(), collections.Counter()
    rows = []
    from itertools import islice
    for x, y in islice(pairs(), int(sys.argv[3]) if len(sys.argv) > 3 else None):
        e, f = en_tokens(x), fr_tokens(y)
        if e and f and len(f) <= 2.2 * len(e) + 4: rows.append((e, f))
    for e, f in rows:
        for q, t in enumerate(f):
            if q and f[q-1] not in {".", "?", "!", '"'}: mid[t] += 1
    def low(t):
        return t.lower() if t[:1].isupper() and mid[t.lower()] >= mid[t] else t
    rows = [(e, [low(t) for t in f]) for e, f in rows]
    src = W / f"{TAG}.par"
    src.write_text("".join(" ".join(e) + " ||| " + " ".join(f).lower() + "\n" for e, f in rows))
    runs = [subprocess.Popen([B / "fast_align", "-i", src, "-d", "-o", "-v"] + x, stdout=open(W / f"{TAG}.{n}", "w"), stderr=subprocess.DEVNULL) for n, x in (("fwd", []), ("rev", ["-r"]))]
    assert not any(r.wait() for r in runs)
    subprocess.run([B / "atools", "-i", W / f"{TAG}.fwd", "-j", W / f"{TAG}.rev", "-c", "grow-diag-final-and"], stdout=open(W / f"{TAG}.sym", "w"), check=True)
    links = open(W / f"{TAG}.sym")
    with Pool(PROCS) as p, open(W / f"{TAG}.chunks", "w") as o:
        ok = 0
        for r in p.imap(cut, ((e, f, l) for (e, f), l in zip(rows, links)), chunksize=5000):
            if r: ok += 1; o.write(r + "\n")
    print(len(rows), "pairs,", ok, "cut")

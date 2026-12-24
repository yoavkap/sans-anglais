from .text import join_fr
FULL = {"j'": "je", "n'": "ne", "d'": "de", "m'": "me", "t'": "te", "s'": "se", "qu'": "que", "c'": "ce",
        "jusqu'": "jusque", "lorsqu'": "lorsque", "puisqu'": "puisque", "quoiqu'": "quoique"}
SHORT = {v: k for k, v in FULL.items()} | {"le": "l'", "la": "l'", "si": "s'"}
def expand(toks):
    out = []
    for i, t in enumerate(toks):
        nxt = toks[i + 1].lower() if i + 1 < len(toks) else ""
        if t == "s'" and nxt in ("il", "ils"): out.append("si")
        else: out.append(FULL.get(t, t))
    return out
class Elide:
    def __init__(self, h): self.h = h
    def __contains__(self, w):
        x = w.lower()
        return self.h.get(w, 0) > (0 if x[0] in "hy" else -1) and x[0] in "aeiouyhéèêàâîôûœæ"

def finish(chunks, elide):
    seq = []
    for c in chunks:
        if c[:1] == "\0": seq.append((c[1:], 2)); continue
        pre, _, star = c.partition("*")
        if pre.strip(): seq.append((pre.strip(), 0))
        if star.strip(): seq.append((star.strip(), 1))
    for _ in range(2):
        i = 0
        while i + 1 < len(seq):
            if seq[i][1] == 1 and not seq[i + 1][1] and seq[i + 1][0] not in ".,?!;:":
                seq[i], seq[i + 1] = seq[i + 1], (seq[i][0], 0); i += 1
            i += 1
    t = " ".join(s for s, _ in seq).split()
    out = []
    for i, x in enumerate(t):
        n = t[i + 1] if i + 1 < len(t) else ""
        if x in SHORT and n and n in elide and not (x == "ce" and n[0] not in "eéêa") and not (x == "si" and n not in ("il", "ils")): x = SHORT[x]
        out.append(x)
    t, out = out, []
    for x in t:
        if out and out[-1] in ("de", "à") and x in ("le", "les"): out[-1] = {"dele": "du", "deles": "des", "àle": "au", "àles": "aux"}[out[-1] + x]
        else: out.append(x)
    return out
def text(toks):
    s = join_fr(toks)
    return s[:1].upper() + s[1:]

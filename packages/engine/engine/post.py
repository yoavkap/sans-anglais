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
DET = {"un": "une", "le": "la", "ce": "cette", "cet": "cette", "mon": "ma", "ton": "ta", "son": "sa"}
COP = {"est", "était", "sera", "semble", "serait"}; ADV = {"très", "trop", "si", "plus", "vraiment", "aussi", "assez"}
def use(gender):
    global NOUN, ADJ, TOF, TOM, ISDET, ISADJ, SPECIAL
    NOUN, ADJ = gender["noun"], gender["adj"]
    TOF = ADJ | DET; TOM = {f: m for m, f in ADJ.items()} | {"une": "un", "la": "le", "cette": "ce", "cet": "ce", "ma": "mon", "ta": "ton", "sa": "son"}
    ISDET, ISADJ = set(DET) | set(DET.values()) | {"du", "au"}, set(ADJ) | set(ADJ.values())
    SPECIAL = ISDET | ISADJ | COP | ADV | {"ne", "pas", "l'"}

class Elide:
    def __init__(self, h): self.h = h
    def __contains__(self, w):
        x = w.lower()
        if x[0] == "h": return self.h.get(w, 0) > 0
        if x in ("onze", "onzième", "oui", "ouistiti", "yaourt", "yacht", "yoga"): return False
        return x[0] in "aeiouyéèêàâîôûœæ" and not (x[0] == "y" and len(x) > 1 and x[1] in "aeo")

def agree(t, elide):
    n = len(t); t = [("le" if x == "l'" and i + 1 < n and t[i + 1] not in elide else x) for i, x in enumerate(t)]
    out = []
    for i, x in enumerate(t):
        g = None; at = lambda k: t[k] if 0 <= k < n else ""
        if x in ISDET or x in ISADJ:
            for j in range(i + 1, i + 4):
                if at(j) in NOUN and at(j) not in ("il", "elle"): g = NOUN[at(j)]; break
                if at(j) not in ISADJ: break
        if x in ISADJ and not g:
            k = i - 1
            if at(k) in NOUN: g = NOUN[at(k)]
            else:
                if at(k) in ADV: k -= 1
                if at(k) == "pas" and at(k - 1) in COP and at(k - 2) == "ne": k -= 3
                elif at(k) in COP: k -= 1
                else: k = -9
                if at(k) in ISADJ: k -= 1
                if at(k) in NOUN: g = NOUN[at(k)]
        if x == "du": out += ["de", "la"] if g == "f" else [x]
        elif x == "au": out += ["à", "la"] if g == "f" else [x]
        elif g == "f": x = TOF.get(x, x); out.append(x)
        elif g == "m":
            x = TOM.get(x, x); out.append("ce_" if x == "ce" else x)
        else: out.append(x)
    t, out = out, []
    for i, x in enumerate(t):
        v = i + 1 < len(t) and t[i + 1] in elide
        if x == "ce_": x = "cet" if v else "ce"
        elif x in ("ma", "ta", "sa") and v: x = {"ma": "mon", "ta": "ton", "sa": "son"}[x]
        out.append(x)
    return out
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
    t = agree(" ".join(s for s, _ in seq).split(), elide)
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

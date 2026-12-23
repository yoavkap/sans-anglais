#!/usr/bin/env uv run --quiet --script
# /// script
# requires-python = ">=3.12,<3.14"
# dependencies = ["sans-engine"]
# [tool.uv.sources]
# sans-engine = { path = "../engine", editable = true }
# ///
import sys, time, math
from collections import defaultdict
from pathlib import Path
from string import ascii_lowercase as LOW, ascii_uppercase as UP
from fontTools.otlLib import builder
from fontTools.ttLib import TTFont
from fontTools.ttLib.tables import otTables as ot
from fontTools.ttLib.tables._g_l_y_f import Glyph
from engine import post
from engine.text import PUNCT, ALIAS, MERGE
ROOT = Path(__file__).parent
from engine.paths import DIST, MODEL, load_model
from engine.layout import install
TIERS = 14
t0 = time.time(); say = lambda *a: print("%4.0fs" % (time.time() - t0), *a, flush=True)
DIST.mkdir(exist_ok=True)
d = load_model(sys.argv[1] if len(sys.argv) > 1 else MODEL); OUT = Path(sys.argv[2]) if len(sys.argv) > 2 else DIST / "SansAnglais-Regular.ttf"
post.use(d["gender"])
from engine.post import SHORT, SPECIAL, NOUN, ISDET, ISADJ, COP, ADV, TOF, TOM
vocab, chunks, SRC, xc, yc = d["vocab"], d["chunks"], d["SRC"], d["xc"], d["yc"]
rooted = set(d["rooted"]); mute = d["elide"]
font = TTFont(ROOT / "sources/Geist-Regular.ttf", recalcTimestamp=False)
font.cfg["fontTools.ttLib.tables.otBase:USE_HARFBUZZ_REPACKER"] = False
cmap = font.getBestCmap(); g = lambda c: cmap[ord(c)]
glyf, hmtx = font["glyf"], font["hmtx"]
have = set(font.getGlyphOrder())
def new(name, fresh=set(have)):
    assert name not in fresh, name + " is a Geist glyph"
    if name not in have:
        have.add(name); glyf.glyphOrder.append(name); glyf.glyphs[name] = Glyph(); hmtx.metrics[name] = (0, 0)
    return name

low, up = [g(c) for c in LOW], [g(c) for c in UP]
back = {}
def var(base, suf): n = new(base + suf); back[n] = base; return n
S = {x: var(x, ".s") for x in low}; N = {x: var(x, ".e") for x in low}; B = {x: var(x, ".b") for x in low}
AP = new("ap"); back[AP] = "quotesingle"; CAP, BOS, EOS = new("cap"), new("bos"), new("eos")
SP, GONE, ZERO, OWN, EXTRA = new("sp"), new("gone"), new("nil"), new("own"), new("extra")
for x in (SP, GONE): font["GDEF"].table.GlyphClassDef.classDefs[x] = 3
hmtx.metrics[EXTRA] = hmtx.metrics["space"]
Eids = sorted(rooted, key=lambda i: (xc[i], i)); En = {i: new(f"x{i}") for i in Eids}; En[0] = EOS
E = [En[i] for i in Eids]; word = {vocab[i - 10]: En[i] for i in Eids}
usedc = sorted({r[4] for r in d["rules"] if 10 <= r[4] < SRC}, key=lambda i: ("*" in chunks[i - 10], yc[i], i))
Cn = {i: new(f"c{i}") for i in usedc}
plain = {chunks[i - 10]: Cn[i] for i in usedc if "*" not in chunks[i - 10]}
starred = [i for i in usedc if "*" in chunks[i - 10]]
def phrase(t):
    if t not in plain: plain[t] = new(f"p{len(plain)}")
    return plain[t]
parts = {}
for i in starred:
    pre, _, st = chunks[i - 10].partition("*"); parts[i] = (pre.strip(), st.strip())
stars = sorted({b for _, b in parts.values()}); 
for a, b in parts.values(): (a and phrase(a)); phrase(b)
STAR = {b: new(f"s{k}") for k, b in enumerate(stars)}
BASE = math.isqrt(max(len(stars) - 1, 0)) + 1
D1, D2, A1, A2 = ([new(f"{n}{k}") for k in range(BASE)] for n in ("da", "db", "ea", "eb")); SA, SB = new("sa"), new("sb")
WS = {w: new("w." + w) for w in dict.fromkeys([*SHORT, "les", "à", "du", "des", "au", "aux", *sorted(SPECIAL), "ce_", "cet"])}
GM, GF, HM_, HF_, EM, EF = (new(x) for x in ("gm", "gf", "pm", "pf", "em", "ef"))
WE = {w: new("e." + w) for w in SHORT}
alnum = [n for u, n in cmap.items() if chr(u).isalnum()]
order = None
say(len(E), "words", len(usedc), "chunks", len(stars), "hops", len(have), "glyphs so far")

L, active = [], []
FLAG = 0
def add(subs, act=True):
    L.append(builder.buildLookup(subs, flags=FLAG, table="GSUB", extension=True))
    if act: active.append(len(L) - 1)
    return len(L) - 1
def cov(x): return builder.buildCoverage(set(x), order)
def rec(i, k): r = ot.SubstLookupRecord(); r.SequenceIndex, r.LookupListIndex = i, k; return r
def single(m, act=False): return add([builder.buildSingleSubstSubtable(m)], act)
def multi(m, act=False):
    tabs, cur, size = [], {}, 0
    for k, v in m.items():
        if size > 45000: tabs.append(builder.buildMultipleSubstSubtable(cur)); cur, size = {}, 0
        cur[k] = v; size += 10 + 2 * len(v)
    return add(tabs + [builder.buildMultipleSubstSubtable(cur)], act)
def liga(m, act=True):
    it = sorted(m.items()); tabs, cur, size = [], {}, 0
    for k, v in it:
        if size > 45000: tabs.append(builder.buildLigatureSubstSubtable(cur)); cur, size = {}, 0
        cur[k] = v; size += 8 + 2 * len(k)
    return add(tabs + [builder.buildLigatureSubstSubtable(cur)], act)
def rule(bk, inp, ah, acts=()):
    t = ot.ChainContextSubst(); t.Format = 3
    t.BacktrackCoverage = [cov(x) for x in reversed(bk)]; t.InputCoverage = [cov(x) for x in inp]; t.LookAheadCoverage = [cov(x) for x in ah]
    t.BacktrackGlyphCount, t.InputGlyphCount, t.LookAheadGlyphCount = len(bk), len(inp), len(ah)
    t.SubstLookupRecord = [rec(*a) for a in acts]; t.SubstCount = len(acts); return t
order = font.getReverseGlyphMap(rebuild=True)
DEL = single({x: GONE for x in ["space", CAP, BOS, *E, *D1, *D2]})

ANY = sorted(set(cmap.values()))
add([rule([], [ANY], [ANY])])
quotes = [g("'"), g("’")]; punct = {c: g(c) for c in '.,?!;:"-'}
allow = low + up + list(S.values()) + list(N.values()) + list(B.values())
add([rule([low + up], [quotes], [low + up], [(0, single({q: AP for q in quotes}))])])
nost = alnum + allow + [AP] + [g(c) for c in "@/\\_#."]
kS = single(S); kU = multi({u: [CAP, S[l]] for u, l in zip(up, low)})
add([rule([nost], [low + up], []), rule([], [low], [], [(0, kS)]), rule([], [up], [], [(0, kU)])])
kE = single({**N, **{S[x]: B[x] for x in low}})
edge = ["space", g("\u00a0"), g(")")] + list(punct.values())
inner = low + list(S.values())
more = sorted(set(cmap.values()) | set(allow) | {AP, CAP}); last = low + [S[g("i")], S[g("a")]]
add([rule([], [inner], [[punct[c] for c in ".,:"], alnum]), rule([], [inner], [edge], [(0, kE)]), rule([], [inner], [more]), rule([], [last], [], [(0, kE)])])
def spell(w):
    x = [AP if c == "'" else g(c) for c in w]; n = len(w) - (w[-1] == ".")
    if n == 1: x[0] = B[x[0]]
    else: x[0], x[n - 1] = S[x[0]], N[x[n - 1]]
    return tuple(x)
wordlig = {spell(w): n for w, n in word.items() if w[0].isalpha()}
wordlig |= {spell(a): word[w] for a, w in ALIAS.items() if w in word and spell(a) not in wordlig}
liga(wordlig)
add([rule([], [inner], [[AP], [N["s"]]], [(0, kE)])])
if "'s" in word: liga({(AP, N["s"]): word["'s"]})
liga({k: v for k, v in wordlig.items() if AP not in k})
liga({(CAP, v[x]): u for x, u in zip(low, up) for v in (S, B)})
ends = list(N.values()) + list(B.values()); digits = [g(c) for c in "0123456789"]
kP = single({punct[c]: word[c] for c in punct if c in word}); pin = [punct[c] for c in punct if c in word]
add([rule([], [[punct[c] for c in ".,:"]], [alnum + list(S.values()) + [CAP]]), rule([E + ends + digits], [pin], [], [(0, kP)])])
add([rule([E], [["space"]], [], [(0, single({"space": SP}))])])
FLAG = 8
liga({(word[a], word[b]): word[m] for (a, b), m in MERGE.items() if a in word and b in word and m in word})
stop = [word[c] for c in ".?!" if c in word]; other = [x for x in E if x not in set(stop)] + allow + alnum + ["space", g("\u00a0"), g(")")] + list(punct.values()) + up
add([rule([other], [[CAP]], [], [(0, DEL)])])
kB = multi({x: [BOS, x] for x in E})
add([rule([other], [E], []), rule([other, [CAP]], [E], []), rule([], [E], [], [(0, kB)])])
kE0 = multi({x: [x, EOS] for x in E})
anything = other + stop + quotes + digits + [CAP, BOS]
add([rule([], [stop], [], [(0, kE0)]), rule([], [E], [anything], []), rule([], [E], [], [(0, kE0)])])
say("tokens done", len(L), "lookups")

RAW = new("raw"); single({"space": RAW}, True)

yg = lambda v: BOS if v == 2 else En[v - SRC] if v >= SRC else Cn[v]
cand = defaultdict(dict)
for cl, l, x, r, y, s in d["rules"]:
    if y < SRC: cand[x].setdefault(y, len(cand[x]))
pick = [{} for _ in range(max(map(len, cand.values())))]
for x, ys in cand.items():
    for y, k in ys.items(): pick[k][En[x]] = Cn[y]
pick = [single(m) for m in pick]
def act(x, y): return [rec(0, pick[cand[x][y]])] if y < SRC else []
tiers = defaultdict(lambda: defaultdict(list))
okc = lambda v: v == 2 or (v - SRC in rooted if v >= SRC else v in Cn)
lost = 0
for q in sorted(d["rules"], key=lambda q: -q[5]):
    cl, l, x, r, y, s = q
    if x not in rooted or (not cl and not (all(map(okc, l)) and all(v in rooted or v == 0 for v in r))): lost += 1; continue
    tiers[(-math.floor(s), cl)][x].append(q)
print("unreachable rules dropped:", lost)
ypos = [BOS] + [Cn[i] for i in usedc] + E
yclass = {BOS: 2} | {Cn[i]: int(yc[i]) for i in usedc} | {En[i]: int(xc[i]) + 1000 for i in Eids}
xclass = {En[i]: int(xc[i]) for i in Eids} | {EOS: 0}
def lexical(group):
    t = ot.ChainContextSubst(); t.Format = 1; names = {En[x]: qs for x, qs in group}
    t.Coverage = cov(names); t.ChainSubRuleSet = []
    for n in t.Coverage.glyphs:
        rs = ot.ChainSubRuleSet(); rs.ChainSubRule = []
        for cl, l, x, r, y, s in names[n]:
            u = ot.ChainSubRule(); u.Backtrack, u.Input, u.LookAhead = [yg(v) for v in l], [], [En[v] for v in r]
            u.BacktrackGlyphCount, u.InputGlyphCount, u.LookAheadGlyphCount = len(l), 1, len(r)
            u.SubstLookupRecord = act(x, y); u.SubstCount = len(u.SubstLookupRecord); rs.ChainSubRule.append(u)
        rs.ChainSubRuleCount = len(rs.ChainSubRule); t.ChainSubRuleSet.append(rs)
    t.ChainSubRuleSetCount = len(t.ChainSubRuleSet); return t
def classy(group):
    t = ot.ChainContextSubst(); t.Format = 2; t.Coverage = cov([En[x] for x, _ in group])
    used_l = sorted({v for _, qs in group for q in qs for v in q[1]}); used_r = sorted({v for _, qs in group for q in qs for v in q[3]})
    ml, mr = {v: k + 1 for k, v in enumerate(used_l)}, {v: k + 1 for k, v in enumerate(used_r)}
    def cd(m): c = ot.ClassDef(); c.classDefs = m; return c
    t.BacktrackClassDef = cd({n: ml[c] for n, c in yclass.items() if c in ml}); t.LookAheadClassDef = cd({n: mr[c] for n, c in xclass.items() if c in mr})
    t.InputClassDef = cd({En[x]: k + 1 for k, (x, _) in enumerate(group)}); t.ChainSubClassSet = [None]
    for x, qs in group:
        rs = ot.ChainSubClassSet(); rs.ChainSubClassRule = []
        for cl, l, _, r, y, s in qs:
            u = ot.ChainSubClassRule(); u.Backtrack, u.Input, u.LookAhead = [ml[v] for v in l], [], [mr[v] for v in r]
            u.BacktrackGlyphCount, u.InputGlyphCount, u.LookAheadGlyphCount = len(l), 1, len(r)
            u.SubstLookupRecord = act(x, y); u.SubstCount = len(u.SubstLookupRecord); rs.ChainSubClassRule.append(u)
        rs.ChainSubClassRuleCount = len(rs.ChainSubClassRule); t.ChainSubClassSet.append(rs)
    t.ChainSubClassSetCount = len(t.ChainSubClassSet); return t
subs = []
pos = {x: k for k, x in enumerate(Eids)}
for (tier, cl) in sorted(tiers):
    group, size = [], 0; make = classy if cl else lexical
    for x, qs in sorted(tiers[(tier, cl)].items(), key=lambda kv: pos[kv[0]]):
        for i in range(0, len(qs), 1500):
            part = qs[i:i + 1500]; cost = 6 + sum(16 + 2 * len(q[1]) + 2 * len(q[3]) for q in part)
            if group and (size + cost > (38000 if cl else 52000) or i): subs.append(make(group)); group, size = [], 0
            group.append((x, part)); size += cost
    subs.append(make(group))
add(subs); say("decoder", len(subs), "subtables", len(pick), "choices per word at most")

add([builder.buildSingleSubstSubtable({x: GONE for x in [BOS, EOS, *E]})])
multi({Cn[i]: ([plain[a]] if a else []) + [STAR[b]] for i, (a, b) in parts.items()}, True)
stopy = {plain[c] for c in ".,?!;:" if c in plain}
Y = [n for t, n in plain.items() if n not in stopy]
if stars:
    split = multi({STAR[b]: [D1[k // BASE], D2[k % BASE]] for k, b in enumerate(stars)})
    slot = multi({n: [n, SA, SB] for n in Y})
    pa = [single({SA: x}) for x in A1]; pb = [single({SB: x}) for x in A2]
    whole = {(A1[k // BASE], A2[k % BASE]): plain[b] for k, b in enumerate(stars)}
    for _ in range(2):
        add([rule([], [list(STAR.values())], [Y], [(0, split)])])
        add([rule([D2], [Y], [], [(0, slot)])])
        add([rule([[x], D2, Y], [[SA]], [], [(0, pa[k])]) for k, x in enumerate(D1)] + [rule([[x], Y, A1], [[SB]], [], [(0, pb[k])]) for k, x in enumerate(D2)])
        liga(whole)
        add([builder.buildSingleSubstSubtable({x: GONE for x in D1 + D2})])
    single({STAR[b]: plain[b] for b in stars}, True)

VOW = "aeiouyéèêàâîôûœæ"
special = {}
def mark(c, suf):
    n = new(g(c) + suf); back[n] = g(c); special[n] = c; return n
HY, PE, CO, HM = mark("-", ".g"), mark(".", ".g"), mark(",", ".g"), mark("h", ".m")
def letters(t):
    out = []
    for w in t.split():
        if w in WS and w != "ce_": out.append(WS[w]); continue
        x = [g("’") if c == "'" else g(c) for c in w if ord(c) in cmap]
        if w[0] == "-": x[0] = HY
        elif w == ".": x = [PE]
        elif w == ",": x = [CO]
        elif w[0] == "h" and mute.get(w): x[0] = HM
        elif w[0].lower() in VOW and not mute.get(w): x[0] = mark(w[0], ".x")
        if w in NOUN:
            f = NOUN[w] == "f"; pro = w in ("il", "elle")
            x = [(HF_ if f else HM_) if pro else (GF if f else GM), *x, EF if f else EM]
        out += x if w[-1] == "'" else x + ["space"]
    return out
spelled = {n: letters(t) for t, n in plain.items()}
order = font.getReverseGlyphMap(rebuild=True)
multi(spelled, True)
vw = [WS[w] for w in WS if w not in SHORT and w != "ce_" and w[0] in VOW + "h" and (mute.get(w) if w in mute else w[0] in VOW)]
vow = [g(c) for c in VOW + VOW.upper() if ord(c) in cmap] + [HM, *vw] + [v[g(c)] for v in (S, B) for c in "aeiou"]
adjs, dets = [WS[w] for w in sorted(ISADJ)], [WS[w] for w in sorted(ISDET)]; cop, adv = [WS[w] for w in COP], [WS[w] for w in ADV]
look = vow + [GM, GF, HM_, HF_]
kLe = single({WS["l'"]: WS["le"]}); marks = [GM, GF, HM_, HF_]
add([rule([], [[WS["l'"]]], [vow]), rule([], [[WS["l'"]]], [marks, vow]), rule([], [[WS["l'"]]], [allx := sorted(set(cmap.values()) | set(WS.values()) | set(marks) | {v for v in special})], [(0, kLe)])])
fm, mm = {WS[a]: WS[b] for a, b in TOF.items()}, {WS[a]: WS[b] for a, b in TOM.items()}
mm |= {WS["ce"]: WS["ce_"], WS["cet"]: WS["ce_"], WS["cette"]: WS["ce_"]}
kF, kM = single({**{x: x for x in adjs + dets if x not in (WS["du"], WS["au"])}, **fm}), single({**{x: x for x in adjs + dets}, **mm})
kDu = multi({WS["du"]: [WS["de"], WS["la"]], WS["au"]: [WS["à"], WS["la"]]}); dua = [WS["du"], WS["au"]]
norm = [x for x in dets if x not in dua]; R = []
for k in range(3):
    R += [rule([], [dua], [adjs] * k + [[GF]], [(0, kDu)]), rule([], [norm + adjs], [adjs] * k + [[GF]], [(0, kF)]), rule([], [norm + adjs], [adjs] * k + [[GM]], [(0, kM)])]
for e, k in ((EF, kF), (EM, kM)):
    s = [[e], ["space"]]
    for a in ([], [adv]):
        R += [rule(s + [[WS["ne"]], cop, [WS["pas"]]] + a, [adjs], [], [(0, k)]), rule(s + [cop] + a, [adjs], [], [(0, k)])]
        R += [rule(s + [adjs, [WS["ne"]], cop, [WS["pas"]]] + a, [adjs], [], [(0, k)]), rule(s + [adjs, cop] + a, [adjs], [], [(0, k)])]
    R.append(rule(s, [adjs], [], [(0, k)]))
add(R)
add([builder.buildSingleSubstSubtable({x: GONE for x in (GM, GF, HM_, HF_, EM, EF)})])
kV = single({WS["ce_"]: WS["cet"], WS["ma"]: WS["mon"], WS["ta"]: WS["ton"], WS["sa"]: WS["son"]})
add([rule([], [[WS[x] for x in ("ce_", "ma", "ta", "sa")]], [vow], [(0, kV)])])
kEl = single({WS[w]: WE[w] for w in WE}); simple = [WS[w] for w in WE if w not in ("ce", "si")]
add([rule([], [simple], [vow], [(0, kEl)]), rule([], [[WS["ce"]]], [[g(c) for c in "eéêa"] + [WS[w] for w in WS if w[0] in "eéêa" and WS[w] in vw]], [(0, kEl)]),
     rule([], [[WS["si"]]], [[g("i")], [g("l")], ["space", g("s")]], [(0, kEl)])])
liga({(WS[a], WS[b]): WS[c] for a, b, c in [("de", "le", "du"), ("de", "les", "des"), ("à", "le", "au"), ("à", "les", "aux")]})
def tail(w): return [g("’") if c == "'" else g(c) for c in w.rstrip("_")] + ([] if w[-1] == "'" else ["space"])
multi({WS[w]: tail(w) for w in WS} | {WE[w]: [g("’") if c == "'" else g(c) for c in SHORT[w]] for w in WE}, True)
add([rule([], [["space"]], [[HY, PE, CO]], [(0, DEL)])])
caps = {}
for x in list(LOW) + list("éèêàâîôûœæç"):
    U = g(x.upper()); caps[(CAP, g(x))] = U
    for suf in (".x", ".m"):
        if g(x) + suf in have: caps[(CAP, g(x) + suf)] = U
liga(caps)
add([builder.buildSingleSubstSubtable({CAP: GONE})])
single(back, True)
add([rule([], [["space"]], [ANY + [RAW]]), rule([], [["space"]], [], [(0, single({"space": OWN}))])])
FLAG = 0
kO, kY = single({"space": OWN}), single({SP: "space"})
add([rule([], [["space"]], [[GONE]] * k + [[SP]], [(0, kO)]) for k in range(6)])
add([rule([], [[SP]], [[SP]])] + [rule([[OWN]] + [[GONE, SP]] * k, [[SP]], [], [(0, kY)]) for k in range(6)])
single({SP: EXTRA, GONE: ZERO, OWN: ZERO, RAW: "space"}, True)
say(len(L), "lookups,", len(active), "passes,", len(have), "glyphs")
assert len(have) < 65535
install(font, L, "calt", active)

def take_back():
    gpos = font["GPOS"].table; look = gpos.LookupList.Lookup; w = hmtx["space"][0]
    ink = [x for x in sorted(set(cmap.values()) | {ZERO}) if x != EXTRA]; subs = []
    for k in range(8, 0, -1):
        look.append(builder.buildLookup([builder.buildSinglePosSubtable({x: builder.buildValue({"XAdvance": -w * k}) for x in ink}, order)], table="GPOS"))
        t = ot.ChainContextPos(); t.Format = 3; t.BacktrackCoverage = []; t.InputCoverage = [cov(ink)]; t.LookAheadCoverage = [cov([EXTRA])] * k
        t.BacktrackGlyphCount, t.InputGlyphCount, t.LookAheadGlyphCount = 0, 1, k
        r = ot.PosLookupRecord(); r.SequenceIndex, r.LookupListIndex = 0, len(look) - 1; t.PosLookupRecord = [r]; t.PosCount = 1; subs.append(t)
    look.append(builder.buildLookup(subs, table="GPOS")); gpos.LookupList.LookupCount = len(look)
    for f in gpos.FeatureList.FeatureRecord:
        if f.FeatureTag == "kern": f.Feature.LookupListIndex.append(len(look) - 1); f.Feature.LookupCount += 1
order = font.getReverseGlyphMap(rebuild=True); take_back()
for k, v in {1: "Sans Anglais", 3: "0.1;SansAnglais-Regular", 4: "Sans Anglais Regular", 6: "SansAnglais-Regular", 16: "Sans Anglais"}.items(): font["name"].setName(v, k, 3, 1, 1033)
font["post"].formatType = 3.0
font.save(OUT)
with TTFont(OUT, lazy=True, recalcTimestamp=False) as web:
    web.flavor = "woff2"; web.save(OUT.with_suffix(".woff2"))
say("saved", OUT.stat().st_size / 1e6, "MB")

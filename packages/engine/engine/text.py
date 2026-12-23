import re
EN = re.compile(r"(?:mr|mrs|ms|dr|st)\.(?=\s)|[a-z]+(?:'[a-z]+)*|\d[\d.,:]*\d|\d|[^\sa-z\d]")
KEEP_S = {w + "'s" for w in "it that he she what there let who where here how when everything everyone nobody someone".split()}
FR = re.compile(r"aujourd'hui|quelqu'un|[^\W\d_]+'|-t-(?:il|elle|on)\b|-(?:je|tu|il|elle|on|nous|vous|ils|elles|ce|moi|toi|le|la|les|lui|leur|y|en|là|ci)\b|[^\W\d_]+(?:-[^\W\d_]+)*?(?=-(?:t-(?:il|elle|on)|je|tu|il|elle|on|nous|vous|ils|elles|ce|moi|toi|le|la|les|lui|leur|y|en|là|ci)\b)|[^\W\d_]+(?:-[^\W\d_]+)*|\d[\d.,:]*\d|\d|[^\w\s]", re.I)
PUNCT = set(".,?!;:")

ALIAS = {w.replace("'", ""): w for w in """what's don't doesn't didn't isn't aren't wasn't weren't can't couldn't wouldn't shouldn't
won't haven't hasn't hadn't i'm i've you're they're that's he's she's there's who's where's how's you've we've they've you'll
they'll it'll let's""".split()} | {"u": "you", "ur": "your", "pls": "please", "plz": "please", "thx": "thanks"}

MERGE = {tuple(k.split()): v for k, v in (x.split("=") for x in """i am=i'm|you are=you're|we are=we're|they are=they're|he is=he's|she is=she's|it is=it's
that is=that's|what is=what's|where is=where's|who is=who's|how is=how's|there is=there's|here is=here's|i will=i'll|you will=you'll|we will=we'll
they will=they'll|he will=he'll|she will=she'll|do not=don't|does not=doesn't|did not=didn't|is not=isn't|are not=aren't|was not=wasn't|were not=weren't
can not=can't|could not=couldn't|would not=wouldn't|should not=shouldn't|will not=won't|have not=haven't|has not=hasn't|had not=hadn't""".replace("\n", "|").split("|"))}
ALIAS["cannot"] = "can't"

def merge(e, c=None):
    e2, c2, i = [], [], 0
    while i < len(e):
        m = MERGE.get(tuple(e[i:i + 2]))
        e2.append(m or e[i])
        if c is not None:
            if m:
                a, b = c[i], c[i + 1]
                c2.append(b if not a else a if not b else a.replace("*", "") + " " + b if "*" in a else a + " " + b)
            else: c2.append(c[i])
        i += 2 if m else 1
    return (e2, c2) if c is not None else e2

def en_tokens(s):
    out = []
    for t in EN.findall(s.lower().replace("’", "'")):
        if t.endswith("'s") and t not in KEEP_S: out += [t[:-2], "'s"]
        else: out.append(ALIAS.get(t, t))
    return merge(out)

def fr_tokens(s):
    s = s.replace("’", "'").replace("\u202f", " ").replace("\xa0", " ")
    return FR.findall(re.sub(r"(?<=\d) (?=\d{3}\b)", "", s))

def join_fr(tokens):
    s = ""
    for t in tokens:
        glue = not s or s.endswith("'") or t[0] == "-" or t in ".,"
        s += t if glue else " " + t
    return s

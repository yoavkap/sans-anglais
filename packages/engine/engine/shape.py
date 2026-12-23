import uharfbuzz as hb
from fontTools.ttLib import TTFont

class Hidden:
    def __init__(self, glyf, order, back): self.glyf, self.order, self.back = glyf, order, back
    def __contains__(self, i): return i not in self.back and self.glyf[self.order[i]].numberOfContours == 0

class Shaper:
    def __init__(self, path):
        f = TTFont(path, lazy=True)
        self.back = {f.getGlyphID(n): chr(u) for u, n in sorted(f.getBestCmap().items(), reverse=True)}
        self.hidden = Hidden(f["glyf"], f.getGlyphOrder(), self.back)
        self.font = hb.Font(hb.Face(hb.Blob.from_file_path(str(path))))
    def __call__(self, s):
        b = hb.Buffer(); b.add_str(s); b.guess_segment_properties(); hb.shape(self.font, b, {"liga": False, "kern": False})
        self.width = sum(p.x_advance for p in b.glyph_positions)
        return "".join(self.back.get(i.codepoint, "" if i.codepoint in self.hidden else "<%d>" % i.codepoint) for i in b.glyph_infos)
